# Other AI agents: second reviewers and alternative implementers

This page is for the owner and for anyone who wants a second opinion on a pull request from an AI agent other than Claude.
Every such agent is opt-in, and it runs through its own GitHub app only when a person asks it to, on one pull request or one issue.
None of them merges, none of them is a required check, and no vendor key ever enters a workflow of this repository.

## The rules that apply to every vendor

An agent of another vendor reviews or proposes, and the owner decides, exactly as with Claude.
Automatic review stays off everywhere, because a review that arrives on every pull request becomes noise that nobody reads.
Each agent reads `AGENTS.md`, whose Code Review Rules section tells it what counts as a defect in this repository.

These agents read their instructions from the branch under review, so a pull request can change what its own reviewer is told.
That is why a vendor review is never a gate: the risk gate and the owner decide, and the review only adds evidence.
Text from issues, comments and files can steer any of these agents, which is the same prompt-injection risk that Claude faces.

## OpenAI Codex: a second review on request

Write `@codex review` in a comment on a pull request, and Codex replies with a review that flags only serious problems.
A focus can follow the request, as in `@codex review for issues in the data build`, and `@codex security review` asks for a security pass.
Codex reads the Code Review Rules section of `AGENTS.md`, and it uses the copy nearest to each changed file.

Automatic review is a setting at chatgpt.com/settings/code-review, not a file in the repository, and it stays off for this repository and in your personal preferences.
The documentation does not say which commenters Codex answers, and a community report suggests that each one needs a Codex account linked to GitHub.
Treat any account that can comment as one that can try, and keep the repository private until a project is meant to be public.

Codex is a connection between the repository and your ChatGPT account, so it needs no secret in a workflow.
The separate Codex GitHub Action does need an OpenAI key as a secret, and this template does not use it.
A command injection through a branch name exposed GitHub tokens in Codex in 2026, and OpenAI fixed it after a report by BeyondTrust.

## GitHub Copilot code review: a second review from the sidebar

Open the pull request, find Copilot in the Reviewers list, and choose Request, or run `gh pr edit <number> --add-reviewer @copilot`.
Copilot posts its review as a comment, which by default does not count toward a required approval.
The default is manual, and it stays manual as long as no ruleset requests Copilot automatically and your personal setting for automatic review stays off.

Copilot code review needs a Copilot Business or Enterprise seat, unless an organization owner lets members without a license use it, which is off by default.
It reads `.github/copilot-instructions.md`, `AGENTS.md` and `CLAUDE.md`, so the rules of this repository reach it without a separate file.
It needs no secret, and it uses Actions minutes on hosted runners.

## GitHub Copilot cloud agent: an alternative implementer

Assign an issue to Copilot, or write `@copilot` in a comment on a pull request, and the agent works on a branch of its own.
Only people with write access can start it, and comments by anyone else never reach it.
It pushes only to a new `copilot/` branch, or to the branch of the pull request it was asked on, and it cannot approve or merge.

Workflows on its pull requests wait until a person with write access approves them, and that gate stays on.
Its firewall is on by default, and switching it off would let the agent reach any host on the internet.
Automations, which start the agent on events without a person, are allowed by default in private repositories, so none is configured here.

Researchers at Trail of Bits showed in 2025 that invisible text in an issue led the agent to slip a backdoor into a lock file in its own pull request.
GitHub now filters hidden characters, but the lesson stands: read every line of the diff of an agent, the lock files included.
The risk gate in this repository marks any change to dependencies as high risk, which forces exactly that reading.

## Not set up: Gemini Code Assist and Jules

The free Gemini Code Assist app for GitHub shut down on 17 July 2026, and only an enterprise version remains, through a Google Cloud project with billing.
It answers commands such as `/gemini review` from any contributor to a pull request, and it reviews every new pull request unless `.gemini/config.yaml` turns that off.
This template ships no Gemini configuration, so a project that adopts it adds the file with automatic review off, as the Google documentation shows.

Google Jules started a task when an issue carried the label `jules`, but Google made it read-only in November 2026 and ends it on 31 December 2026.
The template therefore drops it, and the `jules` label is not part of the label set.
Google points former users to its Antigravity product, which this template has not evaluated.

## Why no vendor key enters a workflow

A workflow that hands untrusted issue text to a command-line agent holding secrets is the pattern behind several 2026 attacks.
CVE-2026-85259 is the clearest case: remote code execution and credential theft in the issue-triage workflows of Gemini CLI, rated 10 out of 10.
Researchers at Aikido found the same class of flaw across agents of several vendors, Claude Code among them, and named it PromptPwnd.

Each agent on this page therefore runs as the app of its vendor, which holds its own credentials and never sees a secret of this repository.
The only agent that runs inside a workflow here is Claude, in `.github/workflows/claude.yml`, and only the owner can start it on an issue the owner opened.
That workflow scrubs secrets from every process the agent starts, and its limits are written in its header and in D-0020.

## Sources

Every page was read on 17 December 2026.

- OpenAI Codex and GitHub: https://learn.chatgpt.com/docs/third-party/github
- Code review rules for Codex: https://developers.openai.com/blog/custom-code-review-rules-for-codex
- The Codex token exposure, as reported by SiliconANGLE: https://siliconangle.com/2026/03/30/openai-codex-vulnerability-enabled-github-token-theft-via-command-injection-report-finds/
- Copilot code review: https://docs.github.com/en/copilot/how-tos/use-copilot-agents/request-a-code-review/use-code-review
- Automatic Copilot review: https://docs.github.com/en/copilot/how-tos/use-copilot-agents/request-a-code-review/configure-automatic-review
- Instruction files Copilot reads: https://docs.github.com/en/copilot/reference/custom-instructions-support
- Copilot cloud agent: https://docs.github.com/en/copilot/how-tos/use-copilot-agents/cloud-agent/use-cloud-agent-on-github
- Its risks and mitigations: https://docs.github.com/en/copilot/concepts/agents/cloud-agent/risks-and-mitigations
- Gemini review configuration: https://docs.cloud.google.com/gemini/docs/code-review/customize-repo-review
- End of the free Gemini app: https://developers.google.com/gemini-code-assist/docs/deprecations/consumer-code-review
- End of Jules: https://jules.google/docs/changelog
- CVE-2026-85259: https://cveawg.mitre.org/api/cve/CVE-2026-85259
- Trail of Bits on Copilot: https://blog.trailofbits.com/2025/08/06/prompt-injection-engineering-for-attackers-exploiting-github-copilot/
- Aikido on PromptPwnd: https://aikido.dev/blog/promptpwnd-github-actions-ai-agents
