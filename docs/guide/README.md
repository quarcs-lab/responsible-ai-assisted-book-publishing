# `docs/guide/`: how to work in a project built from this template

These guides are step-by-step instructions, and each one opens by saying who it is for.
The rest of `docs/` explains why the repository is shaped as it is, while this folder explains what to press and what to type.
Read the one that fits your role, and come back to the others when a task needs them.

## Which guide to read

| Guide | Who it is for | The question it answers |
|---|---|---|
| `issues-and-pull-requests.md` | Anyone new to GitHub: students, research assistants, coauthors | How does a piece of work go from a request to a merged change? |
| `working-from-anywhere.md` | The owner | How do I keep work moving from a phone, in the cloud, or on the work Mac? |
| `phone-cheatsheet.md` | The owner, on a phone | What do I tap, and what may I merge from here? |
| `security.md` | The owner, and anyone who holds access | What protects the project, and what do I do when something goes wrong? |
| `caching-and-data.md` | Anyone who runs the pipeline or adds data | Why does a rerun skip work, and where do large files live? |
| `other-ai-agents.md` | The owner | How do Codex and Copilot give a second opinion without a key in our workflows? |
| `for-coauthors.md` | Coauthors who do not use AI tools | How do I read, comment on and edit the paper? |
| `starting-a-project.md` | The owner, a student starting a thesis | How do I turn this template into a new project? |
| `upgrading-a-project.md` | The owner, at a desk | How do I bring a project up to a newer version of the template, and what will it never touch? |

A public reader who only wants to check the results needs none of these guides.
The file `data/clean/README.md` describes the replication package, and `scripts/replication/` holds the runner a referee uses.
Both work without an account on GitHub and without any AI tool.

## The loop every guide refers to

Every change to a project follows the same loop, whoever or whatever does the work.
A request becomes an issue, the work happens on a branch, and a pull request carries it back to `main` after the checks pass and a named person merges it.
The two logs record what happened and why, so a coauthor can follow the story without reading code.

```
 issue ──► plan (what, how it is checked, which files) ──► "go"
                                                            │
                                                            ▼
 merge by the owner ◄── checks on the pull request ◄── branch with one commit per step
        │               (tests, checks, build, reproduce, risk-gate low or high)
        ▼
 LOG.md (what happened) and DECISIONS.md (why), both updated in the same pull request
```

The loop is slower than editing `main` directly, and that is deliberate.
An AI agent makes the work cheap, but someone still has to verify it, and the loop cuts verification into pieces small enough to check.
`docs/verification-debt.md` gives the full argument, and `CLAUDE.md` gives the rules an agent follows.

## How these guides are kept honest

Every command quoted in a guide was run before the guide was written, and each guide ends by saying where and when.
A step that happens in a web page or an app is described in words, because a button can move when the page changes.
When a guide and the files it describes disagree, the files win, and the guide needs an issue.
