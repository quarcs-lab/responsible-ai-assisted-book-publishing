---
description: Append a DECISIONS.md entry using the repository template, with all eight fields filled, and the matching dated line in LOG.md.
argument-hint: "[the choice being recorded, in one sentence]"
---

Record the methodological choice described in `$ARGUMENTS` as a decision entry, and then as a line in the narrative log.

## Step 0: confirm this is a decision at all

A decision is a choice that had a defensible alternative: a sample rule, a variable construction, an estimator, a set of controls, a cleaning rule.
An event is something that happened: a script was run, a table was regenerated, a bug was found and fixed.
A choice with alternatives belongs in `DECISIONS.md`, an event belongs in `LOG.md` alone, and most substantive steps produce one of each.

If `$ARGUMENTS` describes an event rather than a choice, say so and write only the `LOG.md` line.
Do not manufacture a decision entry for a step that had no fork in the road.
An inflated decision log costs a reader the same attention as a real entry and repays none of it.

## Step 1: read the template and the tail of the file

Read `DECISIONS.md` in full, or at least the template block near the top and the last two entries.
Copy the template from that file rather than from memory, so the entry matches the shape of every entry before it.
Take the next number from the last entry present, and never reuse or renumber an existing one.

## Step 2: fill all eight fields, or refuse

The template carries eight fields, and an entry with a field left blank is not an entry.

1. **Date.** The date the choice was made, in `YYYY-MM-DD`.
2. **Status.** `Proposed`, `Accepted`, or `Superseded by D-000M`.
3. **Decision.** What was chosen, in one sentence.
4. **Context / question.** The fork in the road this resolves.
5. **Alternatives rejected.** At least one, each with the reason it was not taken.
6. **Rationale.** Why this choice, given the question.
7. **Confidence.** `High`, `Medium`, or `Low`, followed by the evidence that would change it.
8. **Trail.** The commit, the issue, the pull request, and the script a human should read.

**Refuse to write an entry whose "Alternatives rejected" field is empty.**
A choice with no rejected alternative is not a decision, it is a description of what the code happens to do.
When the field comes back empty, say that plainly, ask what else was considered and why it was not taken, and write nothing until there is an answer.

Two of the remaining fields have a failure mode worth naming.
A confidence level with no evidence clause is a mood rather than a claim, so require the clause that says what would change it.
A trail that names a commit which does not exist is worse than no trail at all, so cite only artifacts you have confirmed, and write the script path when the commit is not yet made.

## Step 3: append, never rewrite

Append the new entry at the bottom of `DECISIONS.md`, below the last one.
Never edit an existing entry to reflect a change of mind, because the point of the log is that a reader can see what was believed and when.
When a new decision overturns an old one, write the new entry and edit only the **Status** line of the old one to mark it superseded by the new number.

## Step 4: write the matching LOG.md line

Append a dated bullet to `LOG.md` under the correct date heading, adding the heading when the date is new.
Write it as narrative rather than justification: what happened, what it changed, and where the reader should look.
Name the decision number in the line, so the narrative and the decision log point at each other.

## Step 5: report

Print the entry you appended and the log line you appended, and name the two files.
State plainly that both files are a map for a human to verify and never proof that the choice is correct.
Record nothing as done that you did not actually do, because a decision log that overstates is worse than no decision log.
