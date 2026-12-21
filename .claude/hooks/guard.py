"""PreToolUse guard: refuse the shell commands that would switch a safeguard off.

Claude Code runs this before every Bash tool call and passes the call as JSON on
stdin. Exit code 2 refuses the call and shows the message on stderr to the
agent; exit code 0 lets the permission rules decide as usual. A refusal here
wins even over an allow rule, which is the point (issue #5).

The deny list in .claude/settings.json matches command TEXT, so it misses a
rule written another way (`git -c core.hooksPath=/dev/null commit`). This guard
splits the command into shell words the way bash would, quotes removed, and
reads the words.

WHAT IT IS NOT. A Python reading of bash will always differ from bash
somewhere, and two security reviews of this file found such differences. So
the guard is a guardrail against the routine mistake, not a boundary against
a determined bypass. A script file, an interpreter (`python -c`), or an alias
written into a config file can still get past it. The boundary is CI, which
repeats every check on a machine no agent controls, and the risk-gate check
(issue #6) classifies any change to this file as high risk.

What it refuses, and why:
  * skipping the git hooks (`--no-verify` and any abbreviation of it, or
    `commit -n`): the pre-commit hook refuses a 50 MB file or a key file;
  * changing git configuration that could hide such a bypass: core.hooksPath,
    aliases, and include files, whether through `git -c`, `git config`, or
    the GIT_CONFIG_* environment variables;
  * piping text into a shell (`... | bash`, `>(sh)`), because the guard cannot
    read what will run, and a command word built from a variable (`$g commit
    -n`) when its arguments look like a bypass;
  * a git argument whose value only bash knows (a variable, a substitution,
    `$'...'` quoting) wherever it could carry a flag; a commit message may
    still use one, since -m and -F values are skipped. Write the value out;
    `git push origin "$(git branch --show-current)"` is refused for this reason;
  * printing the GitHub token (`gh auth token`, `gh auth status -t`);
  * setting or removing the `desk-reviewed` label from a shell: that label is
    how the owner, and only the owner, releases a high-risk pull request;
  * calling or loading the owner's merge helper `mergepr`, which adds that
    label without naming it, also inside `bash -c` or `zsh -c`, and setting
    or clearing `CLAUDECODE`, which the helper reads; the helper's own
    barrier is a confirmation it reads from a terminal, which an agent lacks;
  * posting a GitHub comment that contains the lane-1 trigger phrase
    (`gh issue|pr comment|close|reopen`, `gh api` writes to comments): an agent
    posts through the owner's login, so such a comment could start the issue
    agent (issue #30). Such a call must be one plain gh command that the guard
    reads exactly as the shell and gh do, its body files included; any other
    form is refused, so a bypass needs the guard to misread a plain command.

Where it cannot be sure, it refuses. A flag inside a shell comment counts as a
flag. A heredoc body is skipped only when it plainly feeds a command that treats
it as text (a commit message, a pull request body, a file written with cat or
tee); every other heredoc, here-string, `bash -c` string, `eval` string, process
substitution and backtick is read as commands. If the JSON on stdin is
unreadable the guard lets the call through and says so, because a guard that
blocked every command would stop the session without protecting anything. If
the JSON is readable but the guard itself fails on the command, it refuses.
"""
from __future__ import annotations

import json
import pathlib
import re
import shlex
import sys

PUNCT = ";&|()<>\n`"
PUNCT_SET = set(PUNCT)
REDIRECTIONS = {"<", ">", ">>", "<<", ">&", "<&", "&>", "&>>", ">|", "<>", "<<<"}
SHELLS = {"sh", "bash", "zsh", "dash", "ksh", "fish"}
SETS_ENV = {"export", "env", "declare", "typeset"}
PREFIX_WORDS = {"sudo", "command", "exec", "nohup", "time", "env", "xargs", "nice",
                "noglob", "nocorrect", "builtin"}     # the last three: zsh precommand words (#40)

# git subcommands that run hooks and accept --no-verify.
HOOKED = {"commit", "merge", "push", "am", "rebase", "pull"}
# git global options that take the next word as their value.
GLOBAL_WITH_VALUE = {"-c", "-C", "--git-dir", "--work-tree", "--namespace",
                     "--exec-path", "--config-env", "--super-prefix"}
# `git commit` short options whose value follows (attached or as the next word).
COMMIT_VALUE_SHORT = set("mFCct")
COMMIT_VALUE_LONG = {"--message", "--file", "--reuse-message", "--reedit-message",
                     "--template", "--author", "--date", "--fixup", "--squash",
                     "--trailer", "--cleanup", "--pathspec-from-file"}
# Configuration keys that can hide a hook bypass.
DANGEROUS_KEYS = ("core.hookspath", "alias.", "include.path", "includeif.")
GIT_ENV = re.compile(r"^(GIT_CONFIG_PARAMETERS|GIT_CONFIG_COUNT|GIT_CONFIG_KEY_\d+"
                     r"|GIT_CONFIG_VALUE_\d+)=", re.I)
ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")

MSG_HOOKS = ("skipping the git hooks is refused: the pre-commit hook refuses huge "
             "files and key files (issue #5). Fix what the hook reported instead.")
MSG_CONFIG = ("changing core.hooksPath, a git alias, or a git include from the "
              "shell is refused: each can hide a hook bypass (issue #5).")
MSG_PIPE = ("piping text into a shell is refused: the guard cannot read what "
            "would run. Run the commands directly, or write a script and show it.")
MSG_EXPANSION = ("a command word built from a variable, with arguments that look "
                 "like a hook bypass, is refused: the guard cannot tell what runs.")
MSG_XARGS = "running git commit, push or merge under xargs is refused: its arguments are unseen."
MSG_TOKEN = "printing the GitHub token is refused: no step of this workflow needs it."
MSG_LABEL = ("the desk-reviewed label is set by the owner by hand, never from a "
             "shell (issue #6).")
MSG_HELPER = ("the owner's merge helper, mergepr, adds the desk-reviewed label and "
              "merges, so it runs only in the owner's own terminal (issue #14).")
MSG_PRESENCE = ("changing or clearing CLAUDECODE is refused: tools such as the owner's "
                "merge helper read it to tell an agent from a person (issue #14).")
MSG_TRIGGER = ("a GitHub comment that contains '@claude' is refused: an agent posts "
               "through the owner's login, so it could start the issue agent (issue "
               "#30). Write it as '@&#8203;claude', which renders the same and starts "
               "nothing, or leave the comment to the owner.")
MSG_PLAIN = ("a command that may post a GitHub comment must be one plain gh command "
             "(issue #30): no variables, globs, braces, pipes, redirections, aliases "
             "or second commands, only the usual flags, and a body given as "
             "--body 'text', --body-file FILE, or --body \"$(cat <<'EOF' ... EOF)\" "
             "with the delimiter quoted. Run anything else in a separate call.")

# A cheap first look for calls that may post a GitHub comment, the event the
# issue agent hears; may_post() then reads the commands themselves.
COMMENT_POST = re.compile(r"\bgh\b|\bapi\b|\b(?:issue|pr)\s+(?:comment|close|reopen)\b", re.I)
TRIGGER_PHRASE = "@claude"

# Heredocs whose body is text, not commands.
DATA_CONSUMER = re.compile(
    r"^\s*(?:cat|tee)\b|^\s*git\s+(?:commit|tag|notes)\b"
    r"|^\s*gh\s+(?:pr|issue)\s+(?:create|comment|edit|review)\b")
HEREDOC = re.compile(r"<<-?\s*(['\"]?)(\w+)\1[^\n]*\n(.*?)^\s*\2\s*$", re.S | re.M)
HIDDEN_COMMAND = re.compile(r"[<>]\(|\$\(|`|\|")


def is_operator(before: str) -> bool:
    """Whether bash would read a `<<` placed right after `before` as the
    heredoc operator: not inside a quote, and not inside a comment. `before`
    has every earlier heredoc body removed, as bash does when it parses."""
    try:
        lx = shlex.shlex(before, posix=True, punctuation_chars=PUNCT)
        lx.whitespace, lx.whitespace_split, lx.commenters = " \t\r", True, ""
        list(lx)
    except ValueError:
        return False                       # an open quote: the << is text
    line = before.rsplit("\n", 1)[-1]
    return not re.search(r"(^|\s)#", line)  # a comment (or a # we cannot place)


def strip_data_heredocs(command: str) -> str:
    """Drop the body of a heredoc only when it plainly feeds a text consumer:
    the << is a real operator, the opening segment starts with a text consumer,
    pipes nothing, hides no command in a substitution, and names no shell, and
    the body cannot run a substitution itself. Every other body stays in the
    text and is read as commands."""
    out, view, pos = [], "", 0
    while True:
        m = HEREDOC.search(command, pos)
        if not m:
            out.append(command[pos:])
            return "".join(out)
        head = command[pos:m.start()]
        if not is_operator(view + head):
            # Not a heredoc at all: keep scanning just past these two characters.
            out.append(head + "<<")
            view += head + "<<"
            pos = m.start() + 2
            continue
        opener = m.group(0).split("\n", 1)[0]
        segment = re.split(r"&&|\|\||;", (view + head).rsplit("\n", 1)[-1])[-1]
        names = {base(w) for w in segment.split()}
        # With an unquoted delimiter (<<EOF) bash still runs $(...) and
        # backticks inside the body, so such a body is only text if it has none.
        body_runs = not m.group(1) and ("$(" in m.group(3) or "`" in m.group(3))
        # A $ on the opening line ($'...', ${...}, $((...))) is quoting or
        # expansion that shlex does not model, so the line cannot be trusted.
        is_text = DATA_CONSUMER.search(segment) and not HIDDEN_COMMAND.search(segment + opener[2:]) \
            and not names & SHELLS and not body_runs and "$" not in segment + opener
        out.append(head + (opener if is_text else m.group(0)))
        view += head + opener + "\n"
        pos = m.end()


def words(command: str) -> list[str]:
    """Shell words with quotes removed; separators and redirections kept as
    their own words. No comment handling: shlex ends a comment where bash
    does not, so a flag after `#` is read as a flag (fail closed)."""
    try:
        lx = shlex.shlex(command, posix=True, punctuation_chars=PUNCT)
        lx.whitespace = " \t\r"
        lx.whitespace_split = True
        lx.commenters = ""
        return list(lx)
    except ValueError:
        # shlex disagrees with bash about the quoting. Split at every space,
        # quote and punctuation character instead: this sees every word bash
        # could see and more, so it can only refuse more, never less.
        return re.findall(r"[;&|()\n`]+|[<>]+&?|[^\s;&|()<>`'\"]+", command)


def split_commands(ws: list[str]) -> list[dict]:
    """Split words into simple commands at ; && || | & ( ) ` and newlines.
    A redirection and its target are dropped, except a here-string, whose
    text is kept for a second reading. Each command records whether a pipe
    feeds it."""
    out: list[dict] = []
    cur = {"words": [], "here": [], "piped": False}
    i = 0
    while i < len(ws):
        w = ws[i]
        if w and set(w) <= PUNCT_SET:
            if w in REDIRECTIONS:
                nxt = ws[i + 1] if i + 1 < len(ws) else ""
                if w == "<<<" and nxt:
                    cur["here"].append(nxt)
                # Skip the target, unless the "target" is itself punctuation,
                # as in `cat > >(bash)`: that starts a new command.
                i += 2 if nxt and not set(nxt) <= PUNCT_SET else 1
                continue
            if cur["words"] or cur["here"]:
                out.append(cur)
            # A pipe or a process substitution feeds the next command text.
            # Words right after `)` or a backtick continue the same bash command,
            # whose command word was the substitution: `$(echo git) commit -n`.
            cur = {"words": [], "here": [],
                   "piped": ("|" in w and "||" not in w) or w.endswith(("<(", ">(")),
                   "after_sub": set(w) <= set(")`")}
            i += 1
            continue
        if w:
            cur["words"].append(w)
        i += 1
    if cur["words"] or cur["here"]:
        out.append(cur)
    return out


def base(w: str) -> str:
    return w.rsplit("/", 1)[-1]


def is_git(w: str) -> bool:
    return base(w) == "git"


def command_word(cmd: list[str]) -> tuple[int, str]:
    """Index and text of the word that runs: after assignments and prefixes."""
    for i, w in enumerate(cmd):
        if ASSIGNMENT.match(w) or base(w) in PREFIX_WORDS or w.startswith("-"):
            continue
        return i, w
    return -1, ""


def looks_like_bypass(args: list[str]) -> bool:
    return any(a.startswith("--no-v") or re.fullmatch(r"-[A-Za-z]*n[A-Za-z]*", a)
               or unresolved(a)     # -$'n' reaches us as -$n; $F may hold --no-verify
               or any(k in a.lower() for k in DANGEROUS_KEYS) for a in args)


def git_problem(cmd: list[str]) -> str | None:
    for i, w in enumerate(cmd):
        if not is_git(w):
            continue
        j = i + 1
        while j < len(cmd) and cmd[j].startswith("-"):
            opt = cmd[j]
            if opt in GLOBAL_WITH_VALUE and j + 1 < len(cmd):
                if opt in ("-c", "--config-env") and cmd[j + 1].lower().startswith(DANGEROUS_KEYS):
                    return MSG_CONFIG
                if opt in ("-c", "--config-env") and unresolved(cmd[j + 1]):
                    return MSG_EXPANSION
                j += 2
            else:
                low = opt.lower()
                if low.startswith("--config-env=") and low[13:].startswith(DANGEROUS_KEYS):
                    return MSG_CONFIG
                if low.startswith("-c") and low[2:].startswith(DANGEROUS_KEYS):
                    return MSG_CONFIG
                j += 1
        if j >= len(cmd):
            continue
        sub, args = cmd[j], cmd[j + 1:]
        if unresolved(sub):
            return MSG_EXPANSION          # git $'commit' -n, git $SUB -n
        if sub == "config" and any(a.lower().startswith(DANGEROUS_KEYS) for a in args):
            return MSG_CONFIG
        if sub not in HOOKED:
            continue
        if any(base(x) == "xargs" for x in cmd[:i]):
            return MSG_XARGS
        message = commit_args(args) if sub == "commit" else other_args(args)
        if message:
            return message
    return None


def unresolved(w: str) -> bool:
    """A word whose value only bash knows: a variable, a substitution, or
    ANSI-C quoting (-$'n' reaches shlex as -$n)."""
    return "$" in w or "`" in w


def other_args(args: list[str]) -> str | None:
    """push, merge, pull, am, rebase: --no-verify is the only bypass, and any
    unresolved word could expand to it."""
    for a in args:
        if a == "--":
            break
        if a.startswith("--no-v"):
            return MSG_HOOKS
        if unresolved(a):
            return MSG_EXPANSION
    return None


def commit_args(args: list[str]) -> str | None:
    """git commit: -n and --no-verify, with the values of -m, -F and friends
    skipped, since a commit message may say anything."""
    k = 0
    while k < len(args):
        a = args[k]
        if a == "--":
            break
        if a.startswith("--"):
            name = a.split("=", 1)[0]
            if name.startswith("--no-v"):
                return MSG_HOOKS
            if name in COMMIT_VALUE_LONG:
                k += 1 if "=" in a else 2
                continue
            if unresolved(a):
                return MSG_EXPANSION
        elif a.startswith("-") and len(a) > 1:
            for pos, ch in enumerate(a[1:]):
                if ch == "n":
                    return MSG_HOOKS
                if ch in COMMIT_VALUE_SHORT:
                    if pos == len(a) - 2:
                        k += 1           # the value is the next word
                    break                # otherwise the rest is the value
                if ch in "Su":
                    break                # optional attached value
                if not ch.isalpha():
                    return MSG_EXPANSION  # -$n and the like
        elif unresolved(a):
            return MSG_EXPANSION
        k += 1
    return None


def env_problem(cmd: list[str]) -> str | None:
    """GIT_CONFIG_* variables set anywhere, and core.hooksPath set through a
    command that runs git or sets the environment. The same words inside
    Python code or prose are not a git setting."""
    if any(GIT_ENV.match(w) for w in cmd):
        return MSG_CONFIG
    if not any("core.hookspath" in w.lower() for w in cmd):
        return None
    if any(is_git(w) for w in cmd) or base(cmd[0]) in SETS_ENV or ASSIGNMENT.match(cmd[0]):
        return MSG_CONFIG
    return None


def gh_problem(cmd: list[str]) -> str | None:
    for i, w in enumerate(cmd):
        rest = cmd[i + 1:]
        if base(w) == "gh":
            if rest[:2] == ["auth", "token"]:
                return MSG_TOKEN
            if rest[:2] == ["auth", "status"] and any(a in ("-t", "--show-token") for a in rest):
                return MSG_TOKEN
            # gh api and gh label: the structure is opaque, so any mention counts.
            if rest[:1] in (["api"], ["label"]) and any("desk-reviewed" in a.lower() for a in rest):
                return MSG_LABEL
            # gh pr|issue create|edit: only a label flag can set a label, so read
            # those values and let a body or a title mention the label freely.
            if rest[:1] in (["pr"], ["issue"]) and rest[1:2] in (["edit"], ["create"]):
                if any("desk-reviewed" in v.lower() for v in label_values(rest)) \
                        or label_unresolved(rest):
                    return MSG_LABEL
            if rest[:1] == ["api"] and label_unresolved(rest):
                return MSG_LABEL
        if base(w) in ("curl", "wget", "http", "https"):
            if any("desk-reviewed" in a.lower() for a in rest):
                return MSG_LABEL
    return None


def helper_problem(cmd: list[str]) -> str | None:
    """The owner's merge helper, called or loaded. It adds the desk-reviewed
    label without naming it, so the label checks cannot see it in the command
    text. Reading the helper file, or a word that mentions it, stays allowed."""
    idx, word = command_word(cmd)
    if base(word) == "mergepr":
        return MSG_HELPER
    if base(word) in ("source", ".") and any("mergepr" in w.lower() for w in cmd[idx + 1:]):
        return MSG_HELPER
    return None


ENV_EDITORS = SETS_ENV | {"unset", "readonly", "local"}


def presence_problem(cmd: list[str]) -> str | None:
    """Setting, unsetting or un-exporting CLAUDECODE: `CLAUDECODE= zsh ...`,
    `unset CLAUDECODE`, `env -u CLAUDECODE`, `export -n CLAUDECODE`. Reading
    it (`echo $CLAUDECODE`) stays allowed. A script file or `env -i` can still
    clear it, which is why the helper also asks for a terminal."""
    for i, w in enumerate(cmd):
        if w.startswith("CLAUDECODE="):
            return MSG_PRESENCE
        if base(w) in ENV_EDITORS and any("CLAUDECODE" in a for a in cmd[i + 1:]):
            return MSG_PRESENCE
    return None


LABEL_FLAGS = ("--add-label", "--remove-label", "--label", "-l")


def label_values(rest: list[str]) -> list[str]:
    """The values given to --add-label, --remove-label, --label and -l."""
    vals = []
    for k, a in enumerate(rest):
        if a in LABEL_FLAGS and k + 1 < len(rest):
            vals.append(rest[k + 1])
        for f in LABEL_FLAGS[:3]:
            if a.startswith(f + "="):
                vals.append(a[len(f) + 1:])
        # A cluster of short flags with l in it (-dl NAME, -dlNAME): what
        # follows the l is the label, attached or as the next word.
        m = re.fullmatch(r"-[A-Za-z]*l(.*)", a, re.S)
        if m:
            vals.append(m.group(1) if m.group(1) else (rest[k + 1] if k + 1 < len(rest) else ""))
    return vals


def label_unresolved(rest: list[str]) -> bool:
    """A label name the guard cannot read: `--add-label "desk-$x"`, `-dl"$x"`.
    The values come from label_values, the one parser of label flags, so the
    check for a named label and the check for an unreadable one never differ."""
    if any(unresolved(v) for v in label_values(rest)):
        return True
    return any("label" in a.lower() and unresolved(a) for a in rest)   # gh api fields


# --- The comment rule (issue #30) --------------------------------------------
# Patching one bypass at a time did not converge, so a call that may post a
# comment is read against an allowlist: it must be ONE plain gh command whose
# every word the guard reads exactly as the shell and gh will, and none of
# whose words, heredoc bodies or body files holds the phrase.

# gh's own top-level commands. Any other word after gh is an alias or an
# extension, which can post a comment the guard cannot see.
GH_COMMANDS = {
    "agent-task", "alias", "api", "attestation", "auth", "browse", "cache",
    "codespace", "completion", "config", "copilot", "discussion", "event",
    "extension", "gist", "gpg-key", "help", "issue", "label", "licenses", "org",
    "pr", "preview", "project", "release", "repo", "ruleset", "run", "search",
    "secret", "skill", "ssh-key", "status", "variable", "version", "workflow",
}
COMMENTING = {"comment", "close", "reopen"}     # gh issue|pr X can add a comment
API_WRITES = ("-f", "-F", "--field", "--raw-field", "--input")

# The flags a comment post may use, read the way gh's flag parser (pflag) reads
# them; None marks a flag that takes no value. Any other flag is refused.
COMMENT_FLAGS = {"--body": "text", "-b": "text", "--body-file": "file", "-F": "file",
                 "--repo": "text", "-R": "text", "--edit-last": None,
                 "--create-if-none": None, "--yes": None}
CLOSE_FLAGS = {"--comment": "text", "-c": "text", "--reason": "text", "-r": "text",
               "--repo": "text", "-R": "text", "--duplicate-of": "text",
               "--delete-branch": None, "-d": None}
API_FLAGS = {"-X": "text", "--method": "text", "-H": "text", "--header": "text",
             "-f": "text", "--raw-field": "text", "-F": "field", "--field": "field",
             "--input": "file", "-q": "text", "--jq": "text", "-t": "text",
             "--template": "text", "--hostname": "text", "--cache": "text",
             "-p": "text", "--preview": "text", "--silent": None, "--include": None,
             "-i": None, "--paginate": None, "--slurp": None, "--verbose": None}
FIELD = re.compile(r"[A-Za-z_][\w\[\]]*=(.*)", re.S)

# Outside quotes, a character bash or zsh may expand or read as syntax; inside
# double quotes, the ones still live there. Inside single quotes nothing is.
UNQUOTED_SPECIAL = set("$`\\{}*?[]~!;&|()<>\n#^")
DOUBLE_SPECIAL = set("$`\\!")
# The two heredocs a post may use, both with a QUOTED delimiter so the shell
# expands nothing in the body: a `--body "$(cat <<'EOF' ...)"` value, and the
# stdin of `--body-file -`. Each body is cut out before the rest is read.
CAT_BODY = re.compile(r"\"\$\(cat <<(['\"])(\w+)\1\n(.*?)\n\2\n\)\"", re.S)
STDIN_BODY = re.compile(r" <<(['\"])(\w+)\1\n(.*?)\n\2\n?\Z", re.S)


def api_may_post(args: list[str]) -> bool:
    """`gh api` that may create a comment: any GraphQL call, any request that
    is not a GET (gh sends POST once a field or an input is given), or a word
    only bash knows. The endpoint is not trusted to say what it writes."""
    if any(unresolved(a) for a in args):
        return True
    if any("graphql" in a.lower() for a in args if not a.startswith("-")):
        return True
    method = None
    for k, a in enumerate(args):
        if a in ("-X", "--method") and k + 1 < len(args):
            method = args[k + 1]
        elif a.startswith(("--method=", "-X")) and a not in ("-X", "--method"):
            method = a.split("=", 1)[1] if a.startswith("--") else a[2:].lstrip("=")
    writes = any(a in API_WRITES or a.startswith(("--field=", "--raw-field=", "--input="))
                 or re.match(r"-[fF].", a) for a in args)
    return (method or ("POST" if writes else "GET")).upper() != "GET"


# Commands that run another command with arguments the guard does not see.
ARG_FEEDERS = {"xargs", "parallel", "find", "fd"}
FEEDER_FLAGS = {"-exec", "-execdir", "-ok", "-okdir", "-x", "-X", "--exec", "--exec-batch"}
# Words after which the next word is again a command word.
SHELL_KEYWORDS = {"{", "if", "then", "else", "elif", "do", "while", "until", "!", "time"}
# Commands that only read or print their arguments, so a gh among them is text.
INERT = {"grep", "egrep", "fgrep", "rg", "echo", "printf", "ls", "cat", "head",
         "tail", "wc", "which", "type", "file", "stat", "man"}


def gh_may_post(rest: list[str]) -> bool:
    """Whether gh with these arguments may post: issue|pr comment, close or
    reopen; an api call that may write; extension exec; an alias or an
    extension in place of a command; or a subcommand only bash knows."""
    while rest and rest[0].startswith("-"):
        rest = rest[2:] if rest[0] in ("-R", "--repo") else rest[1:]
    if not rest:
        return False                            # gh alone prints its help
    sub, verb = rest[0], rest[1] if len(rest) > 1 else ""
    if unresolved(sub) or sub not in GH_COMMANDS:
        return True
    if sub in ("issue", "pr") and (verb in COMMENTING or unresolved(verb)):
        return True
    return (sub == "api" and api_may_post(rest[1:])) or (sub == "extension" and verb == "exec")


def is_comment_post(cmd: list[str]) -> bool:
    """Whether a simple command may post a GitHub comment. The guard has to
    show that it does not: a gh at the start of a command (after prefixes and
    keywords) with a known command that cannot post, or a gh that is plain
    text to grep, echo and the like. Anything else counts as a post: gh fed
    by xargs or find, gh inside a function or after another command, a
    command word only bash knows, `alias` or `hash` (which can rename gh),
    and `issue|pr comment|close|reopen` after any command word, which is what
    a renamed or linked gh looks like."""
    idx, word = command_word(cmd)
    if idx >= 0 and (unresolved(word) or base(word) in ("alias", "hash", "function")):
        return True
    for i, w in enumerate(cmd):
        # A renamed, linked or upper-case gh (the Mac file system ignores
        # case), and flags gh accepts between issue|pr and the verb.
        if w in ("issue", "pr") and any(x in COMMENTING for x in cmd[i + 1:]):
            return True
        if w == "api" and 0 <= idx < i and all(x.startswith("-") for x in cmd[idx + 1:i]) \
                and api_may_post(cmd[i + 1:]):
            return True
        if base(w).lower() != "gh":
            continue
        before = cmd[:i]
        if any(base(x) in ARG_FEEDERS or x in FEEDER_FLAGS for x in before):
            return True                         # arguments the guard cannot see
        if all(ASSIGNMENT.match(x) or base(x) in PREFIX_WORDS or x in SHELL_KEYWORDS
               or x.startswith("-") for x in before):
            if gh_may_post(cmd[i + 1:]):
                return True
        elif base(word) not in INERT or any(unresolved(x) for x in cmd[i + 1:]):
            return True                         # gh as an argument that may run
    return False


def may_post(command: str, depth: int = 0) -> bool:
    """Whether any command in `command`, after text heredocs are set aside,
    may post a comment; `bash -c`, `eval` and heredocs read as commands are
    looked into. Text the guard cannot parse counts as a post."""
    if depth > 4:
        return True
    try:
        commands = split_commands(words(strip_data_heredocs(command)))
    except ValueError:
        return True
    # Words right after `)` or a backtick continue a command whose command
    # word came from a substitution, as in `$(echo gh) issue comment`. A
    # `bash -c "$CMD"` runs a string only bash knows, so it may post too.
    return any(is_comment_post((["$(...)"] if c.get("after_sub") else []) + c["words"])
               or any(unresolved(inner) or may_post(inner, depth + 1)
                      for inner in nested(c["words"]) + c["here"])
               for c in commands)


def read_plain(command: str) -> tuple[list[str], bool] | None:
    """The words the shell passes on for `command`, and whether its stdin is a
    quoted heredoc; None unless every character is plain where it stands, so
    that shlex reads the words as bash and zsh do. A quoted heredoc body is
    recognized only where the shell is outside quotes, and its literal text
    takes the place of the `"$(cat ...)"` that holds it."""
    if re.search(r"[\x00-\x08\x0b-\x1f\x7f]", command):
        return None
    out: list[str] = []
    bodies: list[str] = []
    stdin, quote, k = False, "", 0
    while k < len(command):
        ch = command[k]
        if quote == "'":
            if ch == "'":
                if command.startswith("''", k):
                    return None                 # zsh RC_QUOTES reads '' as '
                quote = ""
        elif quote == '"':
            if ch == '"':
                quote = ""
            elif ch in DOUBLE_SPECIAL:
                return None
        else:
            m = CAT_BODY.match(command, k) if ch == '"' else \
                STDIN_BODY.match(command, k) if ch == " " else None
            if m:
                if any(line.strip() == m.group(2) for line in m.group(3).split("\n")):
                    return None                 # the body would end early
                if m.re is STDIN_BODY:
                    stdin = True
                    break
                bodies.append(m.group(3).rstrip("\n"))   # $(...) drops them
                out.append(f"\x01{len(bodies) - 1}\x01")
                k = m.end()
                continue
            if ch in "'\"":
                quote = ch
            elif ch in UNQUOTED_SPECIAL or (ch == "=" and (k == 0 or command[k - 1] in " \t")):
                return None                     # `=cmd` expands in zsh
        out.append(ch)
        k += 1
    if quote:
        return None
    try:
        lx = shlex.shlex("".join(out), posix=True)
        lx.whitespace, lx.whitespace_split, lx.commenters = " \t", True, ""
        found = list(lx)
    except ValueError:
        return None
    return [re.sub(r"\x01(\d+)\x01", lambda m: bodies[int(m.group(1))], w) for w in found], stdin


def flag_values(args: list[str], table: dict) -> list[tuple[str, str]] | None:
    """(kind, value) for each flag and ("arg", word) for each other word, with
    the attached forms pflag accepts (`--flag=v`, `-bV`, `-b=V`); None when a
    flag is not in `table`, or a short flag is a cluster such as `-wb`."""
    out, i = [], 0
    while i < len(args):
        a = args[i]
        if a == "--":                           # pflag: the rest are arguments
            out.extend(("arg", rest) for rest in args[i + 1:])
            break
        if a.startswith("--"):
            name, eq, value = a.partition("=")
        elif a.startswith("-") and len(a) > 1:
            name, value = a[:2], a[2:]
            eq = "=" if value else ""
            value = value[1:] if value.startswith("=") else value
        else:
            out.append(("arg", a))
            i += 1
            continue
        if name not in table:
            return None
        if table[name] is None:
            if eq:
                return None
        else:
            if not eq:
                if i + 1 >= len(args):
                    return None
                i += 1
                value = args[i]
            out.append((table[name], value))
        i += 1
    return out


def body_file_problem(path: str, cwd: str | None) -> str | None:
    """A body file must be a regular file of at most 1 MB without the phrase.
    The path is read as gh reads it: literal, relative to the working folder."""
    if not path:
        return MSG_PLAIN
    p = pathlib.Path(path)
    if cwd and not p.is_absolute():
        p = pathlib.Path(cwd) / p
    try:
        if not p.is_file() or p.stat().st_size > 1_000_000:
            return MSG_PLAIN
        text = p.read_bytes().decode("utf-8", "replace")
    except OSError:
        return MSG_PLAIN
    return MSG_TRIGGER if TRIGGER_PHRASE in text.lower() else None


def plain_post_problem(command: str, cwd: str | None) -> str | None:
    """Check a call that may post a comment against the allowlist."""
    read = read_plain(command)
    if not read or not read[0]:
        return MSG_PLAIN
    ws, stdin = read
    if any(TRIGGER_PHRASE in w.lower() for w in ws):
        return MSG_TRIGGER                      # quotes joined it: '@cl''aude'
    if base(ws[0]) != "gh" or len(ws) < 2:
        return MSG_PLAIN
    if ws[1] in ("issue", "pr") and len(ws) > 2 and ws[2] in COMMENTING:
        table, args = (COMMENT_FLAGS if ws[2] == "comment" else CLOSE_FLAGS), ws[3:]
    elif ws[1] == "api":
        table, args = API_FLAGS, ws[2:]
    else:
        return MSG_PLAIN                        # an alias, an extension, or other
    flags = flag_values(args, table)
    if flags is None or sum(kind == "arg" for kind, _ in flags) > 1:
        return MSG_PLAIN
    for kind, value in flags:
        path = value if kind == "file" else None
        if kind == "field":
            field = FIELD.fullmatch(value)
            if not field:
                return MSG_PLAIN
            path = field.group(1)[1:] if field.group(1).startswith("@") else None
        if path == "-":
            if not stdin:
                return MSG_PLAIN                # stdin that is not a heredoc
        elif path is not None:
            message = body_file_problem(path, cwd)
            if message:
                return message
    return None


def trigger_problem(command: str, cwd: str | None = None) -> str | None:
    """A call that may post a GitHub comment passes only as one plain gh
    command whose every word, heredoc body and body file the guard has read,
    with no '@claude' in any of them (issue #30). Text that merely names a
    comment command, such as a commit message, posts nothing and passes. A
    program that posts by itself (a Python script) is beyond any command guard;
    the workflow then still needs a comment that starts with the phrase, on an
    issue of the owner."""
    joined = command.replace("\\\n", "")        # bash joins continued lines
    if not COMMENT_POST.search(joined) or not may_post(joined):
        return None
    if TRIGGER_PHRASE in joined.lower():
        return MSG_TRIGGER
    return plain_post_problem(command, cwd)


def nested(cmd: list[str]) -> list[str]:
    """Command strings run by `bash -c '...'` or `eval '...'`, read again."""
    found = []
    for i, w in enumerate(cmd):
        if base(w) == "eval":
            found.append(" ".join(cmd[i + 1:]))
        if base(w) in SHELLS:
            for j in range(i + 1, len(cmd) - 1):
                if re.fullmatch(r"-[a-z]*c[a-z]*", cmd[j]):
                    found.append(cmd[j + 1])
                    break
    return found


def verdict(command: str, depth: int = 0, cwd: str | None = None) -> str | None:
    """Return the refusal message for a command, or None to let it through."""
    if depth > 4:
        return MSG_EXPANSION
    if depth == 0:
        message = trigger_problem(command, cwd)
        if message:
            return message
    text = strip_data_heredocs(command)
    for c in split_commands(words(text)):
        cmd = c["words"]
        if cmd:
            idx, word = command_word(cmd)
            if c["piped"] and any(base(w) in SHELLS for w in cmd):
                return MSG_PIPE
            if ("$" in word or "`" in word) and looks_like_bypass(cmd[idx + 1:]):
                return MSG_EXPANSION
            if c.get("after_sub") and looks_like_bypass(cmd):
                return MSG_EXPANSION
            message = (git_problem(cmd) or env_problem(cmd) or gh_problem(cmd)
                       or helper_problem(cmd) or presence_problem(cmd))
            if message:
                return message
        for inner in nested(cmd) + c["here"]:
            message = verdict(inner, depth + 1)
            if message:
                return message
    return None


def main() -> int:
    try:
        call = json.load(sys.stdin)
        command = call.get("tool_input", {}).get("command", "")
        cwd = call.get("cwd")
    except Exception as exc:  # noqa: BLE001
        print(f"guard: could not read the tool call ({exc}); letting it through", file=sys.stderr)
        return 0
    try:
        message = verdict(command, cwd=cwd)
    except Exception as exc:  # noqa: BLE001
        # The call was readable but the guard failed on it: refuse it, since a
        # crash exits 1, which Claude Code treats as a warning and runs anyway.
        message = f"the guard failed on this command ({type(exc).__name__}); write it more plainly"
    if message:
        print(f"guard: {message}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
