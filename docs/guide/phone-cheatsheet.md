# The phone cheat sheet

This page is for the owner, on a phone, and it fits on one screen on purpose.
Each row names a situation and what to tap, and the guide beside it has the details.
When a row says to leave something for the desk, leave it, because that rule is what makes merging from a phone safe.

| You want to | Tap | Details |
|---|---|---|
| Start a task | GitHub app, the repository, Issues, New, Task from a phone. Fill in what, why and done when, submit, then comment `@claude` | `issues-and-pull-requests.md` |
| Approve the plan | Reply `@claude go`, or reply with what to change | `working-from-anywhere.md` |
| Open the pull request | Tap the link in the agent's last comment, then Create pull request | `working-from-anywhere.md` |
| See why a check failed | The pull request, the red cross, Details | `issues-and-pull-requests.md` |
| Merge | Only when every check is green, `risk-gate` included: Merge pull request | `issues-and-pull-requests.md` |
| Handle a high-risk pull request | Nothing. `risk-gate` is red until you read it at a desk and add `desk-reviewed` there | `issues-and-pull-requests.md` |
| Talk a task through | Claude app, Code tab, the repository | `working-from-anywhere.md` |
| Reach the work Mac | Claude app, the session named after the project folder; answer prompts from the notifications | `working-from-anywhere.md` |
| Read the compiled paper | The pull request, the `build` check, the run summary, `paper-pdfs` | `issues-and-pull-requests.md` |
| React to a lost phone or a leaked token | Follow the runbook from another device | `security.md` |

Three rules keep this page short and the project safe.
Never add the label `desk-reviewed` from the phone, because it stands for having read the diff and the PDF on a large screen.
Never paste a token into an issue, a comment or a chat, and never write `@claude` at the start of a comment unless you mean to start the agent.

This page quotes no command, because everything on it is a tap in the GitHub app or the Claude app.
The labels of the buttons were current on 18 December 2026, and an app update can move them.
When a button has moved, the guide in the last column describes what the step does, which is enough to find it again.
