# Robustness: <the question, as a question>

> Blockquoted lines are prompts.
> Delete each one and replace it with prose that obeys `docs/style_guide_carlos.md`.
> That includes at least three sentences in every paragraph of running prose.

**Scope.** <The single choice being varied, and the claim it is meant to test.>

**Date.** <The date the arms were estimated.>

**Issue.** <The GitHub issue this check answers, as `#N`.>

**Status.** <Planned, Running, or Complete. A Planned report carries `[PENDING]` in every result cell.>

**Method.** <Which runner produced every number, which shipped scripts it calls unmodified, and what it asserts about its own faithfulness.>

**Touched.** <Every file this check modified. A check that touches `manuscript.tex`, `tables/` or `figures/` has stopped being a check.>

---

## Verdict

> One bold sentence stating whether the claim survives, then two or three sentences of support.
> Give the largest movement in the grid as the evidence.
> If the check found something the paper should know that is not about the varied choice, say so here and give it its own section below.

---

## 1. What is being tested, and why it is the sharp test

> State the choice, the defensible alternative, and why the alternative is the version a referee would ask for.
> Explain what makes this comparison identify the thing you claim it identifies.
> Say what would confound it, and how the design rules that confound out.

## 2. The acceptance criteria, stated before the numbers

**These criteria were fixed and committed before any arm was estimated.**

> Write the numbered criteria here first, commit them, and only then run the check.
> A criterion names a quantity, a direction, and a threshold, so that it can fail.
> Include at least one criterion the varied choice could plausibly break, or the exercise is theatre.

1. <Criterion, with its threshold.>
2. <Criterion, with its threshold.>
3. <Criterion, with its threshold.>

> State any criterion that is deliberately asymmetric, and say why.
> A two-sided test is the wrong test when theory predicts a direction.

**Outcome.** <Which criteria passed and which failed, with a pointer to the section that resolves each failure.>

## 3. The arms

> A table of the arms: what varies, what is held fixed, and the sample each one runs on.
> State which pair of arms is the clean comparison and which pair differs by composition.
> Readers will otherwise read the grid down instead of across.

## 4. The grid

> The headline coefficients, one row per estimator and one column per arm.
> Tell the reader how to read it in the sentence before the table.
> Interpret it in the paragraph after, never before.

## 5. Inference on the difference

> Two arms estimated on the same rows are not independent samples.
> A difference between them needs paired inference rather than two separate standard errors.
> Report the interval on the change, say how it was computed, and say what it excludes.

## 6. What moved, and what it was

> Separate measurement from composition, and attribute every visible movement to one or the other.
> A movement that is composition is not evidence about the varied choice, however large it is.

## 7. What the paper should do

> Recommendations, most consequential first, each labelled Recommended, Optional, or Not recommended.
> Each names the exact sentence, table, or section it concerns, and states the smallest honest repair.
> Nothing in this section edits the paper: each accepted recommendation becomes a GitHub issue.

## 8. Reproducing this

> The exact command, the runtime, the outputs it writes, and the seed if the check is stochastic.
> List the assertions that make the output trustworthy, all of them enforced in the runner rather than described here.

## 9. What this check cannot reach

> The limits, stated before anyone else states them.
> Name what the arms share and therefore cannot test, and name the population the check does not cover.
> Name any latent inconsistency the exercise revealed but did not resolve.
