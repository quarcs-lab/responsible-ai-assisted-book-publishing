# mergepr: the owner's merge helper for the research projects made from the
# responsible-ai-assisted-research template (zsh).
#
#   mergepr <PR number>         merge a low-risk PR once every check is green
#   mergepr <PR number> desk    first add the desk-reviewed label; say "desk"
#                               only after reading the PR and its PDF at a desk
#
# Install once, on the owner's own computer, from a project folder:
#   cp scripts/admin/mergepr.zsh ~/.mergepr.zsh
#   echo '[ -f ~/.mergepr.zsh ] && source ~/.mergepr.zsh' >> ~/.zshrc
# then open a new terminal. Copy it again after a template upgrade changes it.
#
# Run it inside the project folder (or set MERGEPR_REPO=owner/name). It waits
# until the branch is level with its base, shows the head commit and its size,
# and asks you to type the PR number. Only then does it add the label (with
# "desk"), watch every check, and merge exactly that head commit with a merge
# commit, deleting the branch. If a new commit arrives after you confirm, it
# merges nothing and takes the label off again, because nobody read that
# commit. Ctrl-C stops it safely at any point before the merge.
#
# Deleting the branch closes any pull request stacked on it: move such a pull
# request onto main before merging its base.
#
# Three layers keep it a person's tool (issue #14). It reads the confirmation
# from the terminal, which a command run by an agent does not have; it is not
# defined, and refuses to run, inside Claude Code (CLAUDECODE set); and the
# guard hook (.claude/hooks/guard.py) refuses to call or load it. They stop
# routine and accidental use. They cannot stop an agent determined to misuse
# the owner's GitHub login, which could fake a terminal or add the label with
# gh directly; the helper gives such an agent no power the login does not
# already give, and D-0019 records that limit of the label.
if [[ -z "$CLAUDECODE" ]]; then
mergepr() {
  if [[ -n "$CLAUDECODE" ]]; then
    echo "mergepr: refused inside Claude Code; run it in your own terminal." >&2
    return 1
  fi
  if ! ( true </dev/tty ) 2>/dev/null; then
    echo "mergepr: no terminal to confirm at; run it in your own terminal." >&2
    return 1
  fi
  local n=$1 mode=$2 repo base head title sha now answer waited=0
  # gh pages its output in a terminal, and a pager waiting at (END) would hide
  # the confirmation prompt (issue #56). local -x scopes the export to this
  # function, where typeset -x or export would leave it set in your shell.
  local -x GH_PAGER=cat
  if [[ -z "$n" || ( -n "$mode" && "$mode" != desk ) ]]; then
    echo "usage: mergepr <PR number> [desk]   (inside the project folder)" >&2
    return 2
  fi
  repo=${MERGEPR_REPO:-$(gh repo view --json nameWithOwner -q .nameWithOwner 2>/dev/null)}
  if [[ -z "$repo" ]]; then
    echo "mergepr: run it inside a project folder, or set MERGEPR_REPO=owner/name" >&2
    return 2
  fi
  base=$(gh pr view "$n" --repo "$repo" --json baseRefName -q .baseRefName) || return 1
  head=$(gh pr view "$n" --repo "$repo" --json headRefName -q .headRefName) || return 1
  title=$(gh pr view "$n" --repo "$repo" --json title -q .title) || return 1
  # Whoever opened the pull request wrote these: strip control characters, and
  # print with print -r, because zsh's echo would turn a typed \e into an escape.
  title=${title//[[:cntrl:]]/?} head=${head//[[:cntrl:]]/?} base=${base//[[:cntrl:]]/?}
  print -r -- "mergepr: #$n in $repo ($head into $base): $title"
  until [[ "$(gh api "repos/$repo/compare/$base...$head" -q .behind_by)" == 0 ]]; do
    waited=1
    echo "#$n: waiting for its branch to be updated with $base (Ctrl-C stops it safely)"
    sleep 30
  done
  (( waited )) && sleep 45
  sha=$(gh pr view "$n" --repo "$repo" --json headRefOid -q .headRefOid) || return 1
  if [[ ${#sha} -ne 40 || "$sha" == *[^0-9a-f]* ]]; then
    echo "mergepr: could not read the head commit of #$n" >&2
    return 1
  fi
  gh pr view "$n" --repo "$repo" --json commits,files,additions,deletions \
    -q '"#'"$n"': \(.commits|length) commit(s), \(.files|length) file(s), +\(.additions) -\(.deletions)"'
  if [[ "$mode" == desk ]]; then
    echo "#$n: head ${sha:0:7}. Type $n if you read this head at a desk; desk-reviewed is then added."
  else
    echo "#$n: head ${sha:0:7}. Type $n to merge it once every check is green."
  fi
  echo -n "> "
  read -r answer </dev/tty || return 1
  if [[ "$answer" != "$n" ]]; then
    echo "#$n: not confirmed; nothing labelled or merged."
    return 1
  fi
  if [[ "$mode" == desk ]]; then
    gh pr edit "$n" --repo "$repo" --add-label desk-reviewed || return 1
    sleep 20
  fi
  if [[ "$(gh pr view "$n" --repo "$repo" --json statusCheckRollup -q '.statusCheckRollup|length')" != 0 ]]; then
    gh pr checks "$n" --repo "$repo" --watch --interval 20 || { echo "#$n: a check failed; NOT merged"; return 1; }
  fi
  now=$(gh pr view "$n" --repo "$repo" --json headRefOid -q .headRefOid) || return 1
  if [[ "$now" != "$sha" ]]; then
    echo "#$n: a new commit (${now:0:7}) arrived after you confirmed ${sha:0:7}; NOT merged."
    if [[ "$mode" == desk ]]; then
      gh pr edit "$n" --repo "$repo" --remove-label desk-reviewed \
        && echo "#$n: desk-reviewed taken off, because nobody read the new commit."
    fi
    return 1
  fi
  gh pr merge "$n" --repo "$repo" --merge --delete-branch --match-head-commit "$sha"
}
fi
