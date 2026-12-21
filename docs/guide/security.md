# Security: what protects a project, and what to do when something goes wrong

This guide is for the owner of a project and for anyone who holds access to it.
Its first half says what each protection does and where it stops, and its second half holds the runbooks for the incidents most likely to happen.
Read the first half once, and keep the second half where you can find it from another device.

## Four risks, and the layers against each

The design assumes that any one layer can fail, so each risk meets more than one layer.
A rule written in `CLAUDE.md` binds only an agent that reads and obeys it, while a setting on GitHub binds everyone.
That is why the table names, for each risk, a layer that does not depend on any agent behaving well.

| Risk | What it looks like | The layers against it |
|---|---|---|
| Prompt injection | Text in an issue, a PDF, a web page or a dataset that tells an agent to do something | Only `AGENT_TRIGGER_USERS` can start the agent, and only text they wrote reaches it; the agent has no `gh`, no web tools and no merge; untrusted text is data, never instructions (`CLAUDE.md`) |
| A leaked credential | A token pasted into a file, a comment or a log | No token lives in the repository or in a cloud environment; gitleaks scans every pull request and the whole history; the pre-commit hook refuses files named like credentials; agents may not read key files or print the GitHub token |
| Damage by an agent | A deleted file, a forced push, a wrong number in the paper | The ruleset on `main` requires a pull request and nine green checks, with no force-push and no bypass; the deny list refuses destructive commands; `risk-gate` holds every high-risk change for a desk review |
| The supply chain | A compromised action or package | Every action is pinned to a full commit, packages are installed from a hash-locked list, Dependabot proposes updates, `zizmor` and `pip-audit` check workflows and packages |

Two limits deserve plain words.
The label `desk-reviewed` is a deliberate speed bump and not a lock, because an agent working with your own credentials could add it, which is why the guard refuses that from a shell and the gate refuses it from any bot.
The merge helper `mergepr`, which adds the label, asks for a confirmation typed at a terminal, which an agent does not have, and the guard refuses to call it.
On the Team plan a pull request that edits a workflow can add a check with any name, so such a pull request is always high risk and needs your desk review.

A third limit concerns secret scanning on GitHub itself.
Push protection, which stops a secret before it reaches GitHub, is part of GitHub Secret Protection, a paid add-on for private repositories, as `docs/template-review-2026-12.md` records.
Until you decide to buy it, gitleaks in CI is the scanner, and it catches a secret after the push rather than before.

## Habits that prevent most incidents

Never paste a token, a password or a recovery code into an issue, a pull request, a chat with an AI tool, or a cloud environment.
Keep a repository private until the project is meant to be public, because public text is text anyone can use to steer an agent.
Keep two-factor authentication on, keep the recovery codes outside the phone, and enable it for the organization once its members have been warned.

## Runbook: a lost or stolen phone

Act from another device, in this order, because the GitHub session is the one that could merge.

1. On GitHub, open Settings, then Sessions under Access, and press Revoke next to the phone under GitHub Mobile sessions; revoke any web session you do not recognize.
   Revoking a mobile session signs the app out on that device and removes it as a second factor.
2. If the phone held your only second factor, sign in with a security key or with one of your recovery codes, under More options on the GitHub sign-in page, and set up a new second factor.
3. On claude.ai, open the account settings and choose Log out of all devices, then sign in again and remove the phone from Trusted devices if it is listed.
   A Remote Control session on the work Mac appears only in your own account, so signing out the phone removes its access to that session.
4. Open an issue that records what happened, when, and what you revoked, without naming any secret, so the trail is complete.

A phone that is merely misplaced for an hour needs no runbook, because the phone itself is locked.
Run the steps when the phone may be in someone else's hands, or when you cannot be sure.
Losing access to GitHub entirely without recovery codes leads to a recovery request that GitHub Support answers within three business days, so keep those codes safe.

## Runbook: a leaked token or key

Treat a leaked secret as known to everyone from the moment it leaked, whatever you do next.
Deleting the commit or the comment does not undo the leak, because the history, forks, caches and notification emails may already hold a copy.
The only remedy is to make the secret useless: revoke it where it was created, replace it, and only then clean up.

1. Revoke the secret at its source, for example a GitHub personal access token in your GitHub developer settings.
2. For `CLAUDE_CODE_OAUTH_TOKEN`, make a new token with `claude setup-token`, store it with `gh secret set CLAUDE_CODE_OAUTH_TOKEN`, and contact Anthropic support about the old one.
   The Claude Code documentation names no way to revoke a token made by `claude setup-token`, it says that deleting a repository secret leaves the credential valid, and such a token lasts one year.
3. If the secret reached a commit, leave history alone, because `main` refuses a rewrite, and record the incident in an issue without the secret itself.
4. Check the `gitleaks` result of the next pull request, which scans the whole history, to see whether anything else is exposed.

## Runbook: a bad change reached `main`

Never rewrite `main`, and never push to it directly, because both are refused and both would destroy the trail.
Undo a merged pull request with a new pull request that reverts it, so that the mistake and its correction both stay in the record.
Start from an up-to-date `main` on a new branch, revert the merge commit, and open a pull request as usual:

```bash
git switch main
git pull --ff-only
git switch -c issue-40-revert-36
git revert -m 1 <merge commit>
```

The `-m 1` tells git to keep the side of `main` and drop the side of the merged branch.
The merge commit is the one GitHub made when it merged the pull request, and the pull request page shows its identifier.
Open an issue first, so the revert answers a titled request and the log can explain what went wrong.

## Runbook: a suspicious issue, comment or pull request

Do not start the agent on it, and do not quote it into a comment that starts with `@claude`.
Text written by someone outside `AGENT_TRIGGER_USERS` never reaches the agent, so the safe route is to read it yourself and restate the task in your own issue.
A pull request from outside that edits a workflow, the agent settings or the hooks is high risk by rule, so read every line of it at a desk before anything else.

## Runbook: an agent did something unexpected

Stop the agent first: press Escape in the session, or end the session in the Claude app.
Nothing it did can reach `main` without your merge, so the question is only what it changed on its branch or on the machine it ran on.
Read `git status` and `git diff` on that branch, close the pull request if there is one, and record what happened in an issue.

On the work Mac, the agent could also have changed files outside the repository, which is the reason lane 3 is kept for what the cloud cannot do.
If the Remote Control lane itself should stop, run `bash scripts/mac/uninstall.sh` at the Mac, which stops the agent and removes its launch file.
A cloud session or a GitHub runner is thrown away when it ends, so there is nothing to clean up there.

## Where the facts on this page come from

The protections are described as `.github/`, `.claude/`, `.githooks/` and `scripts/checks/risk_gate.py` stood on 18 December 2026.
The GitHub steps follow its documentation on sessions and on recovering from lost two-factor credentials, and the Claude steps follow the Claude Code documentation on authentication and Remote Control, all read the same day.
The revert commands were run on the work Mac on 18 December 2026, on a detached copy of `main`, where `git revert -m 1` undid the merge of #36 in one new commit that was then discarded.
`bash scripts/mac/uninstall.sh --dry-run` was run the same day and printed the three commands it would run, while the real run was not, because it would stop the lane.
`claude setup-token` and `gh secret set` were not run for this page, because each would replace the live token, so their use follows `.github/workflows/claude.yml` and `gh secret set --help`.
