# `scripts/admin/`: the GitHub settings of a project

The folder `admin/` checks nothing, and it is not a tier.
It holds one script, `github_settings.sh`, that applies the GitHub settings this template expects, one approved step at a time (issue #16, D-0024).
The owner runs it, because it needs admin rights on the repository, and nothing in a workflow or a hook runs it.

## What it sets, and why

The settings close the doors that the files of the repository cannot close by themselves.
A rule written in `CLAUDE.md` binds an agent that reads it, while a setting on GitHub binds everyone, including an agent that did not read it.
Each step below names what it changes and the risk it removes.

| Step | What it changes | Why |
|---|---|---|
| `labels` | Creates every label in `.github/labels.yml`, or updates it to match | The risk gate and the issue forms use these labels |
| `variables` | Sets `DESK_REVIEWERS` and `AGENT_TRIGGER_USERS` to your login | Only you release a high-risk pull request, and only you start the issue agent |
| `merge` | Merge commits only, merged branches deleted, the "Update branch" button on, auto-merge off | One merge method keeps the history readable, and nothing merges without you |
| `actions` | Every action pinned to a full commit SHA; the workflow token read-only by default and unable to approve pull requests | A moved tag cannot change what runs, and a workflow that forgets its `permissions:` gets read access only |
| `dependabot` | Vulnerability alerts and automated security updates on | A known flaw in a pinned package becomes a pull request instead of a silent risk |
| `ruleset` | `.github/rulesets/main.json` on the default branch | A pull request and nine green checks before any merge, with no force-push, no deletion and no bypass |

## How to run it

Run it from the project folder, in a terminal where `gh` is signed in as the owner.
Every mode prints what it does, and only `apply` changes anything.
Read the plan first, approve the steps you want, and name exactly those steps.

```
bash scripts/admin/github_settings.sh plan            # print every command, change nothing
bash scripts/admin/github_settings.sh apply merge     # run one approved step
bash scripts/admin/github_settings.sh apply actions dependabot
bash scripts/admin/github_settings.sh check           # ok or DRIFT for each setting
bash scripts/admin/github_settings.sh report          # two-factor status and apps, read-only
```

There is no `apply all`, because each step is a decision that deserves its own approval.
`--repo OWNER/NAME` points the script at another repository, and `--login LOGIN` sets the variables to another account.
Run `check` again after any change on the web page, because it compares every setting with what this folder expects and exits 1 on drift.

## The ruleset, and the checks it requires

The ruleset requires the nine checks that run on every pull request: `tests`, `checks`, `build`, `submission-check`, `reproduce`, `gitleaks`, `hygiene`, `zizmor` and `risk-gate`.
A test in `scripts/tests/test_github_settings.py` fails when a required check is not a job that runs on every pull request, because such a check would keep every pull request waiting forever.
The same test fails when a new job runs on every pull request but is neither required nor excused in the test with a reason.

One job is excused on purpose.
`pip-audit` reports a new advisory against a pinned package on each pull request and every week, and requiring it would block every unrelated pull request until the package is updated.
The advisory still reaches you, and Dependabot opens the pull request that fixes it.

The ruleset requires no approving review, because GitHub does not let the author of a pull request approve it, and this template has one owner.
The risk gate takes the place of that review: a high-risk pull request stays red until you add the `desk-reviewed` label by hand.
The ruleset also asks for every review thread to be resolved, so a comment from Codex or Copilot cannot be merged past unread.

## What only the web page changes

Three settings have no API, or should not be changed by a script.
The `report` mode lists what they depend on, and you change them by hand.

1. Two-factor authentication for the organization, under Settings, then Authentication security.
   GitHub removes every member and outside collaborator without it at the moment you turn it on.
   Run `report` for the list, write to those people, and give them a date before you switch it on.
2. Apps installed on every repository of the organization.
   Under Settings, then GitHub Apps, choose Configure and "Only select repositories" for each app that does not need them all.
   An app with access to every repository is a key to every repository.
3. Secret scanning and push protection.
   On a private repository they need GitHub Secret Protection, a paid add-on, while a public repository has them free.
   Until then, the `gitleaks` job and the pre-commit hook are the line of defense.

## The merge helper

`mergepr.zsh` defines `mergepr`, a zsh function that merges a pull request the way the ruleset expects, for the owner and in the owner's own terminal.
`mergepr 37` waits until the branch is level with `main`, shows the head commit and its size, and asks you to type the number of the pull request.
It then watches every check and merges exactly that head commit with a merge commit, deleting the branch.
`mergepr 37 desk` adds the `desk-reviewed` label after that confirmation, so type `desk` only after reading the pull request and its PDF at a desk.
If a new commit arrives after you confirm, it merges nothing, and with `desk` it takes the label off again, because nobody read that commit.

Install it once on your own computer, from a project folder, and open a new terminal:

```
cp scripts/admin/mergepr.zsh ~/.mergepr.zsh
echo '[ -f ~/.mergepr.zsh ] && source ~/.mergepr.zsh' >> ~/.zshrc
```

The helper reads your confirmation from the terminal, and a command run by an agent has no terminal, so this is the layer that does not depend on any setting.
It is also not defined inside Claude Code, it refuses to run there, and the guard hook refuses a command that calls or loads it or clears `CLAUDECODE`.
These layers exist because the helper adds the label without naming it in the command, so the rule of the guard on the label alone would not see it.
They stop routine and accidental use, and they cannot stop an agent determined to misuse your GitHub login, which could fake a terminal or add the label with `gh` directly.
The helper gives such an agent no power that the login does not already give, which is the limit of the label that D-0019 records.
Deleting the branch closes any pull request stacked on it, so move such a pull request onto `main` before you merge its base.
