# Verification debt: why this repository is shaped the way it is

## The idea, stated plainly

Artificial intelligence has collapsed the cost of doing empirical research work.
Writing a cleaning script, merging two panels, fitting four estimators, and drawing a figure now take minutes rather than days.
The cost of checking that the work is correct has not fallen at all, because checking still requires a human who understands the question to read the trail and agree.

We call the gap between those two costs verification debt.
It is debt in the ordinary sense: work that has been produced but not yet certified, carried on the books until someone pays it down by verifying it.
The debt compounds, because an unverified result becomes the input to the next unverified result, and by the time an error surfaces it has been built upon.

This repository exists to keep verification cheaper than the work.
Every rule in `CLAUDE.md` serves that single end, whether it looks like a coding convention, a commit convention, or a writing rule.
The test of any proposed practice here is simple: does it leave a trail that a human can check in small, bounded pieces?

Three properties make a trail cheap to check.
It is small, so a reviewer reads a diff rather than a codebase.
It is regenerable, so a claim can be re-run rather than believed, and it is honest, so a document that says a check was run means that the check was actually run and observed.

## The tiers

Verification in this repository happens at three tiers, and they differ in when they run and in who is accountable for them.
The first two run automatically and block a merge, which makes them cheap and narrow.
The third runs only when a human asks for it, which makes it expensive and broad, and it is where the interesting failures are found.

No tier subsumes another.
A green pipeline says nothing about whether the estimator is the right one, and a careful robustness report says nothing about whether the committed tables match the code that emitted them.
The tiers are cumulative, and a result is trustworthy only to the depth that has actually been paid.

### Tier 1: the pipeline

The pipeline is `code/run_all.py`, which runs the numbered stages in order from the immutable input to the committed exhibits.
Stage `02_validate.py` is the load-bearing part, because it holds gates A through D that assert the shape of the raw file, the shape of the constructed panel, the composition of every sample mask, and the identification of every estimation frame.
The pipeline is the only thing in the repository that writes `tables/` and `figures/`, so those directories are outputs and never sources.

What this tier catches is drift and breakage.
It catches a stage that crashes, a raw file that changed vintage, a column that was renamed upstream, a sample mask that is no longer balanced, a design matrix that lost rank, and a committed table that no longer matches the code that emits it.
It catches these on every run, in seconds, and it catches them before a human has spent attention on the result.

What this tier cannot catch is whether the analysis answers the question.
A pipeline that runs green will happily estimate the wrong specification on the wrong sample and write the answer into a table with clean provenance.
Gates assert that numbers are internally consistent, not that they are meaningful, and no gate in `02_validate.py` has an opinion about whether a five-year interval is the right horizon.

Who signs it off is the continuous integration job and then a named human.
The job proves that the pipeline runs from a clean checkout, and the human runs the checklist in `CLAUDE.md` section 9 and confirms that `git status` is clean after the run.
A clean `git status` after a full run is the single cheapest verification in the repository, because it proves that every committed output is reproducible from the committed code.

### Tier 2: the merge gate

The merge gate is `scripts/tests` and `scripts/checks`, and both must be green before a merge.
The test suite runs the pipeline end to end on synthetic fixtures, so it exercises every stage without touching the committed outputs or requiring the real data.
The prose checks run the style rules of `docs/style_guide_carlos.md` and the tripwires that look for placeholder markers and for numbers typed into the manuscript by hand.

What this tier catches is a class of error that a single pipeline run cannot see.
It catches a stage that works on the real data by accident, a helper whose contract changed, a table whose column structure drifted away from the shared definition, a macro name that grew a digit, and a paragraph that violates a hard writing rule.
It also catches the specific failure this whole repository is built against, which is a number that appears in the prose without a machine-readable path back to the code that produced it.

What this tier cannot catch is whether the fixtures resemble the data.
A synthetic panel of twenty countries proves that the code paths execute and that the contracts hold, and it proves nothing about the empirical content of the real panel.
The prose checks are heuristic in the same way, so they confirm that a sentence obeys the mechanical rules while remaining unable to tell whether the sentence is true.

Who signs it off is the human who reviews the pull request.
The gate is a precondition for that review rather than a substitute for it, and a green gate on a bad diff is still a bad diff.
The reviewer reads the diff, checks that the commits match what `DECISIONS.md` and `LOG.md` claim was done, and merges under their own name.

### Tier 3: the out-of-band tiers

Four directories hold work that deliberately does not run as part of the pipeline.
They are `scripts/audit`, `scripts/robustness`, `scripts/replication`, and `scripts/submission`, and none of them is invoked by `code/run_all.py` or by the merge gate.
Keeping them out of band is a choice rather than an oversight, because each is slow, each answers a question that only a human thinks to ask, and each must be free to reach conclusions that contradict the shipped result.

**`scripts/audit` re-derives a result by a route that shares no code with the pipeline.**
One script refits the published estimates with a different library or a different construction, and another traces each macro the paper reads back to the code that wrote it.
The same tier covers auditing a raw input directly, by rebuilding the estimation sample from the raw file without importing anything from `code/`, and `docs/templates/data-audit.md` gives the form.
`scripts/audit/README.md` lists the scripts a project keeps in this tier.

What the audit tier catches is an error inside an implementation that a test written against that implementation cannot see.
What it cannot catch is an error the two routes share, because two implementations written by the same author can rest on one misunderstanding.
It is signed off by the author of the audit, who states in the report what the independence of the two routes actually amounts to.

**`scripts/robustness` varies a choice and reports what moves.**
Each script re-runs the analysis under choices in `code/config.py` that had defensible alternatives, as separate arms beside a control arm rather than as the headline result, and `scripts/robustness/README.md` lists them.
It catches a headline that is a property of a decision made before any number was seen, and it cannot catch a bias that every arm shares, since varying one choice leaves every other choice fixed.

**`scripts/replication` runs the check a referee would run.**
`run_replication.py` takes `data/clean/`, which is the package the paper ships, re-runs the analysis on it in a git-ignored sandbox, and compares every regenerated exhibit against the committed one.
It catches a package that does not rebuild the paper, a hidden dependency on a file that was never shipped, and a manual step the author performs from memory, and it cannot catch an error that both the original run and the replication reproduce faithfully.

**`scripts/submission` assembles what the journal receives.**
`build_submission.py` assembles the `submission/` directory from artifacts the pipeline already produced, proves by hash that every paper file is a byte-identical copy of its source, and offers a read-only check mode that continuous integration can run without a LaTeX installation.
It catches a package that does not compile in isolation and a desk-return risk such as an over-length body, and it cannot catch anything about the content of the paper, because it reads structure rather than argument.

What no out-of-band tier catches is the question nobody asked.
Each one is a targeted probe, aimed by a human who suspected something, and the space of choices in an empirical paper is far larger than the set of probes anyone will run.
That is the residual verification debt, and the honest response is to name it in the report rather than to imply that the check was exhaustive.

Who signs off an out-of-band check is the person whose name is on the report.
The report itself changes nothing, because a document under `docs/` never edits the paper.
What it recommends becomes a GitHub issue, and the issue is resolved on a branch through a pull request that a human merges.
That separation is deliberate, since a check that can silently rewrite the thing it is checking is not a check.

## Where each tier is recorded

| Tier | Run with | What it writes | Blocks a merge |
|---|---|---|---|
| 1. Pipeline | `python code/run_all.py` | `tables/`, `figures/`, `data/clean/`, `data/derived/validation_report.txt` | Yes |
| 2. Tests | `pytest` | Test output only | Yes |
| 2. Prose checks | `python scripts/checks/run_all.py` | Check output only | Yes |
| 3. Audit | `python scripts/audit/<script>.py` | A git-ignored diagnostic, and a report under `docs/` | No |
| 3. Robustness | `python scripts/robustness/<script>.py` | A git-ignored arm tree, and a report under `docs/` | No |
| 3. Replication | `python scripts/replication/run_replication.py` | A git-ignored sandbox and a comparison report | No |
| 3. Submission | `python scripts/submission/build_submission.py` | The `submission/` package | No |

The methodological choices behind the analysis live in `DECISIONS.md`, and the narrative of what happened lives in `LOG.md`.
Neither file is evidence that the work is correct, and both are maps that tell a human where to look and what to re-run.
Reading them is the first step of any verification, and believing them is never the last.

## The point of all of it

A computer can never be held accountable, so a computer can never own a research claim.
Every gate described above is a device for making a human decision cheap enough to be made carefully, and none of them makes the decision.
The pipeline reproduces, the tests execute, the checks lint, and the reports measure, and then a named human reads the diff and merges it.

That signature is the only thing in this repository that carries responsibility.
It is why the commits are small, why the reports are written down, and why nothing here records work as done that was not actually run and observed.
A named human signs every merge.
