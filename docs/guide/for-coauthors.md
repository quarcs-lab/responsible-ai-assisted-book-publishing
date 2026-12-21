# For coauthors: reading, commenting on and editing the paper

This guide is for a coauthor who wants to read the paper, comment on it, or edit its prose, with or without AI tools.
You need a GitHub account that the owner has invited to the repository, and nothing else.
Nothing you do here can change the accepted version of the paper by accident, because every change to `main` goes through a pull request that the owner merges.

## Reading the current paper

The paper is compiled on GitHub every time a change is merged, and the PDFs are kept with that run.
Open the repository, choose the Actions tab, open the newest run of the workflow named build-manuscript on `main`, and download `paper-pdfs` under Artifacts.
GitHub keeps these files for a limited time, so download a fresh copy rather than keeping an old one as a reference.

Every pull request also builds its own PDFs, in the same way, from its own check named `build`.
That is the copy to read when the owner asks you to look at a proposed change, because it shows the paper as it would be after the merge.
The source of the paper is `manuscript.tex`, and `appendix.tex` holds the online appendix.

## Commenting

The way to make a request or raise a question is an issue, because an issue has a title, stays findable, and is closed by the change that answers it.
Open the Issues tab, press New issue, choose Research task, and name the page, section, table or figure you mean.
Write what you would change and why, and leave the how to whoever does the work.

To comment on a proposed change, open the pull request, choose Files changed, and press the plus sign beside a line to leave a comment on it.
The owner cannot merge until every such conversation is marked resolved, so a line comment is a reliable way to stop a change you disagree with.
A short reply that explains how the point was handled is enough to resolve it.

If you prefer to work on paper, annotate the PDF and send it to the owner.
The owner then turns each point into an issue, which keeps your comments in the same record as everyone else's.
This is the right route from Word as well, because the paper is not kept in Word and changes made there cannot flow back.

## Editing the prose yourself

Open `manuscript.tex` on GitHub, press the pencil icon to edit it, make the change, and choose to create a new branch and start a pull request rather than to commit to `main`.
A commit to `main` is refused for everyone, so the pull request route is the only one that works.
Describe the change in the pull request and link the issue it answers, as `issues-and-pull-requests.md` explains.

Three rules apply to every edit of the prose.
Write one sentence per line, because a reviewer reads changes line by line, and a moved sentence then shows as a moved line.
Follow `docs/style_guide_carlos.md`, whose checker runs on every pull request and names any line that breaks a rule.

Never type or change a number in the paper, because every number is written by the code.
A line that ends with a comment starting `% src:` carries numbers from the pipeline, and the comment names where each one came from.
Edit the words around such a number freely, but leave the number itself, and ask in an issue if you think it is wrong.

An edit that adds or removes no digit counts as low risk, so the owner can merge it from a phone once the checks pass.
An edit that touches a number, a table, a figure or the bibliography is high risk, and it waits until the owner reads it at a desk.
That difference is the reason to keep prose edits and other changes in separate pull requests.

## About Overleaf

Overleaf can read the paper from GitHub, and its GitHub synchronization is a premium feature of Overleaf.
Its documentation says that its Git system does not support branching, and it describes a sync as merging into the main branch, which this repository refuses for everyone.
So expect a push from Overleaf to fail, untested here, and use Overleaf to read and compile while edits go through a pull request as described above.

## Where the facts on this page come from

The workflow and check names were read from `.github/workflows/build-manuscript.yml`, and the counts of `% src:` lines, 17 in `manuscript.tex` and 9 in `appendix.tex`, were measured with `grep -c` on the work Mac on 18 December 2026.
The statements about Overleaf come from its documentation on Git integration and GitHub synchronization, read the same day.
The pull request route and the refusal of a commit to `main` follow the ruleset that `scripts/admin/github_settings.sh` applied to this repository on 18 December 2026.
