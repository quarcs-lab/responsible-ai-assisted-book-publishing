# Data audit: <the input being audited>

> Blockquoted lines are prompts.
> Delete each one and replace it with prose that obeys `docs/style_guide_carlos.md`.
> That includes at least three sentences in every paragraph of running prose.

**Scope.** <The exact file or directory audited, and the decision the audit is meant to inform.>

**Date.** <The date the measurements were taken, not the date the document was last edited.>

**Issue.** <The GitHub issue this audit answers, as `#N`, or an explicit "none".>

**Status.** <Complete, Partial, or Superseded, and which files in the repository were touched.>

**Method.** <How every count was obtained: which library read which file, at which path and version.>

**Touched.** <Every file this audit modified. An audit that modifies nothing says so.>

---

## Verdict

> One bold sentence a reader can act on, then two or three sentences of support.
> Say whether the input is fit for the purpose named in the Scope.
> Name the single largest problem, if there is one.

---

## 1. What arrived

> The shape of the input as delivered: files, rows, columns, units, time span, key uniqueness.
> Give a table of measured properties, one row per property, with the measured value beside it.

## 2. The column contract

> Which columns the pipeline names, whether each is present, and what each is called upstream.
> Flag any column a later vintage renamed, because that is the failure that changes every number silently.

## 3. Missingness and its shape

> How much is missing, in which columns, and whether the pattern is structural or scattered.
> A leading block per unit is a coverage boundary, while an interior gap is a defect.
> The two demand different responses, so measure which one you have.

## 4. Values that leave the domain

> Every value a downstream transformation cannot accept: non-positive inputs to a logarithm, zero denominators, out-of-range shares.
> Report the count, the share, the ceiling the validation gate applies, and the units and periods involved.

## 5. Flags and exclusions the provider ships

> Any quality flag the provider sets, how many observations it touches, and how the pipeline treats it.
> State whether the flag is applied before or after the sample masks are built.
> The order changes who is in the sample, so it belongs in the report rather than in the code alone.

## 6. What it costs the estimation sample

> Carry the input forward to the sample the paper estimates on, and report the attrition ladder rung by rung.
> Name the units lost at each rung where the loss is concentrated or surprising.

## 7. Findings

> A numbered list of what the audit found, most consequential first.
> Each finding states what is wrong, what it costs, and whether it blocks the use named in the Scope.

## 8. What this audit cannot reach

> The limits of the exercise, stated before anyone else states them.
> An independent reimplementation that shares an author can share a misunderstanding.
> An audit of one input says nothing about the others.

## 9. Reproducing this audit

> The exact command that recovers every number above, and the runtime.
> If the script is embedded here rather than committed, embed all of it, because a partial listing is not a reproduction.
> State whether any stage of the pipeline was run or modified to produce this document.
