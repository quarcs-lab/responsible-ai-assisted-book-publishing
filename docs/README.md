# `docs/`: the writing guides, the method notes, and the report archetypes

This folder holds everything that governs how work in this repository is written down.
It does not hold analysis, it does not hold results, and nothing in it is read by `code/run_all.py`.
What it holds is the standard that shipped prose is held to, the reasoning behind the shape of the repository, and the archetypes that out-of-band checks are written into.

## The index

| File | The question it answers | When you write or read one |
|---|---|---|
| `style_guide_carlos.md` | What voice, and what rules, govern every word that ships? | Read before writing any prose. Edit it only to record a local variance. |
| `writing-checklist.md` | Is this section finished? | Run it per section, before every commit that touches prose. |
| `verification-debt.md` | Why is the repository shaped this way, and what does each tier of checking actually prove? | Read once at the start of a project, and again whenever a tier is added or changed. |
| `submission-playbook.md` | How does a clean working tree become a journal upload? | Follow it in order, at submission time. |
| `reference-verification.md` | Is every entry in `references.bib` a real article with the fields it claims? | After adding or editing any bibliography entry. |
| `template-review-2026-12.md` | Where does the template stand on flexibility, efficiency and security, and what changes next? | Before changing the workflow, and before upgrading a project built from the template. |
| `templates/data-audit.md` | Is this input what it claims to be, and what does it cost the sample? | Before trusting a new or changed raw input. |
| `templates/robustness-report.md` | Does a headline result survive a defensible alternative choice? | When a choice with an alternative is carrying a number in the paper. |
| `templates/self-referee.md` | What will a referee find, and what is the remedy for each thing? | Before every submission, on the compiled PDFs. |
| `guide/README.md` | Which step-by-step guide fits my role, and what loop does every change follow? | First, to choose the guide to read. |
| `guide/issues-and-pull-requests.md` | How does a piece of work go from a request to a merged change? | Before the first issue or pull request of anyone new to GitHub. |
| `guide/working-from-anywhere.md` | How does the owner keep work moving from a phone, in the cloud, or on the work Mac? | Before working away from the desk. |
| `guide/phone-cheatsheet.md` | What do I tap on the phone, and what may I merge from there? | On the phone. |
| `guide/security.md` | What protects a project, and what do I do after a lost phone, a leaked token or a bad merge? | Once in advance, and at once when something goes wrong. |
| `guide/caching-and-data.md` | Why does a rerun skip work, which system writes the committed outputs, and where do large files live? | Before running the pipeline on a new machine or adding a large file. |
| `guide/other-ai-agents.md` | How do Codex and Copilot give a second opinion, opt-in, without a key in our workflows? | Before asking another vendor to review or implement. |
| `guide/for-coauthors.md` | How does a coauthor read, comment on and edit the paper, with or without AI tools? | When a coauthor joins. |
| `guide/starting-a-project.md` | How does this template become a new project? | When a project starts. |
| `guide/upgrading-a-project.md` | How does a project take a newer version of the template without losing its own changes? | When a new template version is tagged. |
| `examples/pwt110-data-audit.md` | A filled data audit, on the raw input of this template. | Read before writing your first audit. |
| `examples/robustness-income-measure.md` | A filled robustness report at Planned status, before any arm has been run. | Read to see what criteria-before-numbers looks like in practice. |
| `examples/self-referee-solow.md` | A filled referee report on the worked example of this template. | Read to calibrate how harsh a useful self-review is. |

## The rule that governs this folder

**A document here describes work that was actually run.**
No count in any document under `docs/` is asserted from reading code, from reading a provider description, or from remembering a previous run.
Every number is measured, the document says which command measured it, and a reader can repeat that command and get the same answer.

That rule has a consequence worth stating separately.
A report that could not be run, because the script does not exist yet or the data has not arrived, is written at Planned status with every result cell reading `[PENDING]`.
A placeholder is honest and a plausible invented number is not, and `docs/examples/robustness-income-measure.md` is the worked example of that distinction.

**A report never edits the paper.**
Nothing under `docs/` may touch `manuscript.tex`, `appendix.tex`, `tables/`, `figures/`, or `data/clean/`, and each report says so explicitly in its Touched field.
What a report recommends becomes a GitHub issue, and the issue is resolved on a branch through a pull request that a named human merges.

That separation is the point rather than a formality.
A check that can silently rewrite the thing it is checking is not a check, and a recommendation that reaches the paper without passing through review has skipped the only step that carries accountability.
The report is evidence, the issue is the decision, and the merge is the signature.

## The fixed header

Every report under `docs/` opens with the same six fields, in the same order.
A reader can then tell in ten seconds whether the document is worth reading, and what it would take to check it.
The fields are deliberately boring, because a header that varies between reports is a header nobody reads.

| Field | What it holds |
|---|---|
| Scope | The exact object under examination, and the claim it is meant to inform. |
| Date | The date the measurements were taken, not the date the file was last edited. |
| Issue | The GitHub issue this document answers, or an explicit statement that there is none. |
| Status | Planned, Running, Complete, Partial, or Superseded. |
| Method | How every number was obtained, and whether anything was asserted from reading code alone. |
| Touched | Every file the work modified. For a report, the answer is almost always nothing. |

These header fields are form fields rather than paragraphs, and so are the `Remedy:` lines in a referee report.
The three-sentence rule of `docs/style_guide_carlos.md` does not apply to them, exactly as it does not apply to a table cell or a heading.
It applies to every paragraph of running prose in the body of the document, without exception.

A document is never rewritten to reflect a later finding.
When a report is overtaken by events, a dated status block is added at the top saying which sections are stale and what supersedes them, and the original text stays where it is.
Rewriting history in a verification record destroys the only thing the record was for.

## Style

Every file in this folder obeys `docs/style_guide_carlos.md`, including the rule that each paragraph carries at least three sentences.
The prose checker in `scripts/checks/style.py` reads the two LaTeX documents rather than these Markdown files, so compliance here is a matter of discipline rather than of gating.
Write them the way the guide asks anyway, because a folder that documents a standard and does not meet it teaches the wrong lesson.
