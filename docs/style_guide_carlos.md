# The Carlos Style: a writing guide

This guide codifies the voice, the tone, and the hard rules used to write and revise every word of prose that ships from this repository.
It governs the manuscript, the appendix, the table notes, the figure captions, and every document under `docs/`.
It is written the way it asks you to write: short sentences, one per line, no possessive apostrophes on common nouns, and no em dashes.

## Local variances

A project inherits this guide unchanged and records its exceptions here.
Recording a variance rather than editing a rule is what keeps the guide comparable across projects, because a reader can see the standard and the departure in one place.
Every variance names the rule, states what is varied, gives the reason, and cites the decision record that authorized it.

Write one bullet per variance, in the form shown below.
The bold lead-in names the rule and summarises the change, the following lines give the reason, and the last clause cites the decision record.
A variance without a decision record is an unrecorded exception, which is the thing this block exists to prevent.

```
* **Rule N is varied: <one-line summary>.** <What is varied, and what stays.>
  <Why the standard reading makes the prose worse here.>
  Recorded as D-00NN.
```

The bullet below is a worked example of the form, taken from a sibling project that varied rule 4.
It is shown here to fix the shape and the level of detail, and it is not in force in this repository.
Copy the shape, and never copy the exception itself.

* **Rule 4 is varied: it applies to common nouns only.** Write "the errors of the sensor", but keep "Japan's prefectures".
  Expanding a proper noun forty times over makes the prose worse.
  A place name is not a nominalization.
  Recorded as D-00NN.

**This project records no variances.**
Every rule below applies as written.
Add a bullet here, with its decision record, before you rely on an exception.

<!-- TEMPLATE-CORE:BEGIN. The template owns this file from here to the closing marker; record variances above this line (issue #15). -->
## Scope

Use this guide for any prose that ships: the abstract, the body sections, the appendices, the table notes, and the figure captions authored in `manuscript.tex` and `appendix.tex`.
It applies equally to the Markdown documents under `docs/`, to `DECISIONS.md`, to `LOG.md`, and to the docstrings and comments in `code/`, even though the checker reads only the two LaTeX documents.
It does not govern the mechanics of tables and figures, which belong to `code/latexout.py` and `code/figstyle.py`, nor the commit and issue conventions, which belong to `CLAUDE.md`.

## Voice

The reader is a working empirical economist, not a specialist in your particular data source.
Write plain, declarative prose that a careful non-specialist can follow on one pass.
Prefer the concrete to the abstract, the short word to the long one, and the verb to the nominalization.

State the point first, then support it.
Let the numbers carry the argument, and match the strength of the language to the strength of the number.
Be honest before being impressive: report the caveat, distinguish a point estimate from a significant difference, and never claim more than the result shows.

## Hard rules

These are mechanical, and the checker gates five of them.
Run `scripts/checks/style.py` on the file you changed, or run the whole prose suite with `scripts/checks/run_all.py`, before you call a section finished.
A hard failure exits non-zero and blocks the merge, while the remaining rules are reported as warnings that a human reads and resolves.

```
.venv/bin/python scripts/checks/style.py manuscript.tex appendix.tex
.venv/bin/python scripts/checks/run_all.py
```

The checker uses its own identifiers rather than the rule numbers of this guide.
The table below is the mapping, so that a finding can be read back to the rule that explains it.
A hard identifier stops the run, and a warning identifier is a candidate for a human to confirm.

| checker | rule below | effect |
|---|---|---|
| H1 | 2. one sentence per line | hard failure |
| H2 | 5. no em dashes | hard failure |
| H3 | 6. no contractions | hard failure |
| H4 | 4. no possessive apostrophes on common nouns | hard failure |
| H5 | 3. three sentences per paragraph | hard failure |
| W1 | 1. short sentences, at the 30-word threshold | warning |
| W2 | 17. a decimal typed into prose | warning |
| W3 | placeholder markers still present | warning until submission |

**1. Short sentences.**
Keep most sentences under about 25 words, and few over 30.
Split a long sentence at an "and", "but", "so", "which" or "though" hinge whenever the hinge joins two independent ideas.
The checker warns on any one-sentence line over 30 words, so review each warning and split it, unless the line is a legitimate enumeration (see rule 15).

**2. One sentence per line.**
Write each sentence on its own line in the source, which is the semantic line break convention.
Break only at sentence-final punctuation, never mid-sentence.
The rendered PDF is unaffected, and the diffs stay small enough for a human to review.
A line that packs two or more sentences is a hard violation.

**3. Every paragraph carries at least three sentences.**
A paragraph opens with a topic sentence that states its claim, adds supporting sentences that give the evidence, and closes with a sentence that lands the point.
A one-sentence paragraph is a fragment that makes the reader assemble the argument, and a two-sentence paragraph usually states a claim and then stops before the payoff.
The checker reports this rule as H5, counting sentences per paragraph and skipping headings, tables, math environments, and the other structural lines it recognizes.

What the checker cannot see is whether the three sentences do the three jobs.
It cannot tell a topic sentence from a second supporting sentence, and it cannot tell whether the closing sentence concludes or merely repeats.
Three sentences that say the same thing three times pass H5 and fail this rule, so a human reads every paragraph the checker passes.

There is one escape hatch, and it is deliberately visible.
A line carrying the comment `% style: allow-short-paragraph` waives H5 for that paragraph, and the comment should carry the reason immediately after it.
Use it for a genuine structural exception such as a one-line lead-in, never to retire a paragraph you did not finish.

The rule applies to running prose and not to form fields.
A header field in a report, a `Remedy:` line in a referee report, a table cell, a caption, and a heading are all fields rather than paragraphs, and none of them owes three sentences.
Everything that a reader would call a paragraph does owe three, without exception.

**4. No possessive apostrophes on common nouns.**
Turn the possessive into an "of the" phrase, which costs one word and reads as cleanly.
Keep the fixed statistical terms: Moran's I, Spearman's rho, Student's t, Pearson's r, Kendall's tau, and Jensen's inequality.
Possessive pronouns are fine, because they carry no apostrophe: its, their, whose.

```
bad   the model's output          good   the output of the model
bad   the estimator's bias        good   the bias of the estimator
```

**5. No em dashes.**
Replace an em dash with a colon, a pair of parentheses, or a new sentence.
For an appositive list use parentheses, for a lead-in use a colon, and for a trailing aside start a new sentence.
En dashes are allowed, but only for numeric ranges (1959–2019, 0–100) and two-name compounds (Newey–West, Driscoll–Kraay).

```
bad   the Solow determinants — investment, population growth, human capital — enter jointly
good  the Solow determinants (investment, population growth, human capital) enter jointly
```

**6. No contractions.**
Write the expanded form everywhere, in headings and captions as well as in body prose.
The register is formal and the exceptions are none.
An expanded form never costs the reader anything, and it is one fewer thing for a coauthor to normalize.

```
bad   doesn't   can't   it's   we've
good  does not  cannot  it is  we have
```

**7. Keep all LaTeX machinery exactly as it is.**
Preserve every `$...$` math span, every `\ref{}` and `\citep{}`, every `\input{}` of a generated table, and every `\includegraphics{}` of a generated figure.
Never hard-code a number that LaTeX resolves, such as a table or figure number, and reference it with `\ref{}` instead.
Never hard-code a number that the pipeline computes, because those arrive as macros from `tables/estimates.tex` (see `CLAUDE.md` section 8).

**8. No inline bold in running prose.**
Do not bold words for emphasis inside a sentence, because emphasis that is everywhere is emphasis nowhere.
Keep bold only where it is structural: a run-in lead-in whose bold phrase ends in a period, a header field label, a table header, and a figure or table caption label.
If a sentence needs bold to land, the sentence is in the wrong place or is carrying too much.

**9. Decimals, units, and symbols.**
Report a coefficient of determination as a decimal and not a percentage (0.41, not 41 percent), unless the quantity is itself a share.
Report a rate as a percentage per year when that is how the literature reads it, and say the units in the same clause.
Write the minus sign as a minus sign in any table header that ships to LaTeX, and prefer `$\rho$` in math mode over a raw Greek glyph in a LaTeX-bound header.

## Craft rules

These are judgement calls, and the checker reports them as warnings at most.
A human resolves each one, and the resolution is a reading rather than a count.
Nothing here can be gated, which is exactly why the list exists in writing.

**10. Simple to complex.**
Open a section with the plainest version of the result, then add the complication.
The results section of this template gives the pooled estimate first, then the between estimate, then the two estimators that read variation inside a country.
Follow that shape, and let each complication answer a question the previous sentence raised.

**11. State findings as structure.**
Announce the shape, then deliver it, as in "The main findings are twofold", followed by "The first ..." and "The second ...".
An enumerated finding is easier to hold in mind than a paragraph of equal-weight sentences.
Numbering also makes the abstract, the introduction, and the conclusions easy to hold to the same list.

**12. Match the language to the number.**
Distinguish an ordering of point estimates from a statistically separated one.
When the between estimate exceeds the pooled estimate but the standard errors overlap, say that the gap is inside sampling noise.
Foreground the headline claim, and keep the honest nuance secondary rather than buried or dropped.

**13. Cross-section consistency.**
Every section must support the abstract, the introduction, and the conclusions, and must not contradict them.
Echo the canonical phrases verbatim so that the reader hears one argument rather than three paraphrases of it.
When you revise a section, re-read those three anchors and confirm that the section still supports each claim.

**14. One concept, one name.**
Use a fixed vocabulary and never a synonym for variety: the fixed-composition sample, the long-difference estimator, the capital-accumulation term.
Never introduce an acronym for a concept a human reads, because an acronym costs the reader a lookup and saves the writer four characters.
The canonical labels live in `code/config.py`, in `ESTIMATOR_LABELS` and `SAMPLE_LABELS`, so import them in code and never retype a label into a table.

**15. Preserve enumerations.**
A citation list or a colon-list reads correctly as one sentence, as in "extending to X (cite), to Y (cite), and to Z (cite)".
Do not split it into "It extended to X. It extended to Y.", which is a stutter.
The checker warns on such lines because they are long, so confirm that the line is an enumeration and keep it.

**16. Trim to flat or shorter.**
Removing possessives and splitting sentences adds words, so pay the cost back by cutting redundancy elsewhere.
Aim for a net flat-or-shorter section, and respect the journal ceiling that `scripts/checks/run_all.py --submission` enforces.
The ceiling is paid out of the methods and the results, never out of the introduction and the conclusions, because readers weight the beginning and the end most.

**17. Provenance and honesty.**
Name the producer of a data product rather than its namespace, and cite the version you actually read.
Keep the cautions that qualify a result, and never overclaim what a bound, a fit statistic, or a figure delivers.
A constant quoted from the literature may be typed with its citation, while anything this repository computes arrives as a macro or an `\input{}`.

**18. Present every exhibit as a sandwich.**
Introduce each figure and table before it appears, then interpret it after.
The paragraph before states what the reader is about to see: the axes and their units, what each row and column holds, what the markers mean, and how to read the exhibit.
Give the exhibit a title that says what it shows, findings-oriented for a results plot and plainly descriptive for a reference table.

The paragraph after states the result, with a clear topic sentence and the numbers that support it.
Put the results after the exhibit and never before it, and keep the honest nuance secondary as rule 12 requires.
Keep the methodology and the definitions in the caption or the table notes, so that the exhibit stays self-contained when a reader meets it out of order.

When several exhibits share a format, describe the format once and refer back to it.
Where a subsection builds to a point, keep one short synthesis after the last exhibit rather than repeating each result in turn.
That synthesis is the sentence a reader quotes, so it is worth writing last and writing twice.

## Phrase bank

These openers and pivots are safe to reuse, and reusing them is how a document sounds like one voice.
Each earns its place by announcing the shape of what follows.
Vary the content and not the connective tissue.

"The main findings are twofold."
"The first is methodological, and the second is substantive."
"Nevertheless, ..." for the honest counterweight.
"On balance, ..." for the summary judgment.
"Read this way, ..." to reframe before the payoff.
"Two mechanisms are visible."
A run-in lead-in that ends in a period, to mark a paragraph turn.

## Before and after

Each pair below is drawn from the worked example that ships with the template, a study of Solow convergence on the Penn World Table.
The bad version is inside a code fence so that the checker does not flag this file for the violations it teaches.
Read the pair, not the rule number, when you are unsure what a rule asks for.

### Possessive on a common noun (rule 4)

```
before  the within estimator's downward bias
after   the downward bias of the within estimator
```

### Em-dash appositive (rule 5)

```
before  the steady-state determinants — investment, population growth, human capital — enter jointly
after   the steady-state determinants (investment, population growth, human capital) enter jointly
```

### Long sentence with an "and" hinge (rules 1 and 2)

```
before  The Penn World Table reports 185 economies from 1950 to 2023, and the estimation
        sample keeps the 62 that carry a complete record in both blocks.
after   The Penn World Table reports 185 economies from 1950 to 2023.
        The estimation sample keeps the 62 that carry a complete record in both blocks.
```

### One-sentence paragraph (rule 3)

```
before  Absolute convergence is rejected.

after   The data do not support absolute convergence.
        The pooled coefficient on initial income is small and its standard error is larger
        still, so the point estimate is indistinguishable from no relation at all.
        Poorer economies did not, on average, grow faster over the full span.
```

### Honest nuance kept secondary (rule 12)

* Foreground the headline: the elasticity of income with respect to the capital-accumulation term is close to one across countries in every column.
* Then the nuance: the same elasticity inside a country is an order of magnitude smaller, and the two are not estimated on comparable variation.

### Exhibit sandwich (rule 18)

* Before, the result sits ahead of the table, so the reader meets a number with nothing to attach it to.
* After, the structure leads, the exhibit appears, and the result follows it, so the reader reads the table once and the prose confirms what they saw.

## Anti-patterns

These are the failures that recur, and each has a rule above that repairs it.
Reading this list before a revision pass is cheaper than finding them one at a time.
None of them is a style preference, because each one costs the reader something specific.

Do not chain clauses with em dashes, "which", and "and" into a paragraph wearing the clothes of one sentence.
Do not bold a phrase for emphasis in running prose.
Do not write a possessive noun where "of the ..." reads as cleanly.
Do not split a citation enumeration into a stutter of short sentences.
Do not introduce an acronym for a named concept.
Do not overstate an ordering of point estimates as if it cleared statistical noise.
Do not let a section drift from the abstract, the introduction, and the conclusions.
Do not state the result of an exhibit before the exhibit appears.
Do not leave a paragraph at one or two sentences.

## The checklist and the checker

The condensed pass-and-fail rubric is `docs/writing-checklist.md`, and it is run per section rather than per document.
The mechanical linter is `scripts/checks/style.py`, which `scripts/checks/run_all.py` invokes along with the other prose gates.
The linter is heuristic, so it flags candidates and this guide lists the allowed exceptions, which means a human confirms every finding.

A clean hard count is necessary and not sufficient.
The craft rules still need a reading, and rule 3 in particular passes on a paragraph that no human would call finished.
The checker protects the floor, and this guide describes the ceiling.
<!-- TEMPLATE-CORE:END -->
