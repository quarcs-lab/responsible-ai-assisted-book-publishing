# How we verify `references.bib`

This document records the procedure that produces `references.bib`.
It exists so that the next person can repeat the procedure rather than trust it.
Every command shown below was first executed on 2026-08-13, on the bibliography of the worked example that ships with the template, and the examples below come from that run.
A project records its own run, with its date and the authority that resolved each identifier, in the header of its `references.bib`.

A bibliography is the easiest part of a paper to get wrong and the hardest part to notice.
A wrong volume number or a transposed pair of authors survives every compile, every proofread, and every referee who does not open the source.
We therefore treat each entry as a claim that has to be resolved against an authority, not as text that has to look right.

## Why a rendered citation proves nothing

The most common mistake is to compile the document, read the bibliography, and conclude that the entries are correct.
That inference does not hold.
The renderer prints whatever it is given, so a fabricated DOI, an invented page range, and a misattributed journal all render exactly as cleanly as correct values.

This is the local form of what this repository calls **verification debt**.
Verification debt is the gap between how cheap it now is to produce work and how expensive it remains to confirm the work.
Producing fifteen plausible bibliography entries takes a language model a few seconds.
Confirming that all fifteen describe real articles takes a human much longer, unless the confirmation is mechanised.

The only thing that closes the gap is resolution of the identifier.
A DOI either returns a record from a registration agency or it does not, and that answer is independent of how the entry looks on the page.
We therefore resolve every identifier and compare the returned record field by field.

Reading the render is still worth doing, for a different reason.
It catches defects that live in the renderer rather than in the data, and our own run found one.
BibTeX printed the compound surname `Sala-i-Martin` as `Sala-i Martin` until we brace-protected it, which no metadata check would ever have flagged.

## The two passes

Both passes are required, because they answer different questions.
Pass one asks whether the work exists and whether it supports the claim attached to it.
Pass two asks whether the metadata in the entry match the metadata of record.

### Pass 1: existence and claim, via Consensus

We search for each work with the Consensus academic search tool and read the returned abstract.
We confirm two things: that the work exists in the form the entry describes, and that what the work actually argues is what our prose cites it for.
An entry can be perfectly formatted and still be wrong, if the sentence it supports is not a sentence the work supports.

Batch at most three searches at a time, because the tool rate-limits parallel calls.
Treat the returned metadata as unreliable, because Consensus indexes preprints, working papers and republished versions under one another.
In our run it dated the Johnson and Papageorgiou article to 2018, which is the year of the working paper.
It also attributed the Nickell article of 1981 to a different author, a different journal and a different year.

Those two errors are exactly why pass one cannot stand alone.
Consensus is an authority on what a paper says, not on where it was published.
We take the claim from pass one and the metadata from pass two, and never the other way round.

### Pass 2: identifier and metadata, via Crossref

We resolve every DOI against the Crossref REST API and compare the returned record with the entry.
We compare the author list and its order, the title, the container title, the volume, the issue, the page range, and the year.
A single field that disagrees is enough to stop and investigate, because one wrong field usually means the entry describes a different object.

```
curl -s -A "yourname (mailto:you@example.org)" https://api.crossref.org/works/<doi>
```

When we do not yet know the DOI we search for it rather than recalling one.
Recall is the failure mode this whole procedure exists to prevent.
The search endpoint takes a url-encoded citation string and returns candidates to compare:

```
curl -s -A "yourname (mailto:you@example.org)" \
  "https://api.crossref.org/works?rows=3&query.bibliographic=<url-encoded citation>"
```

Crossref is authoritative but not complete, and the gaps are systematic.
Deposits made through JSTOR and older university press deposits often record only the first page of an article.
Five of our fifteen entries hit this: Solow, Barro, Quah, Nickell and Sala-i-Martin.

Two further Crossref defects appeared in our run and are worth expecting.
The record for `10.1086/261816`, the 1992 *Journal of Political Economy* article "Convergence", lists Barro as the sole author and omits Sala-i-Martin entirely.
The record for `10.34894/FABVLR`, the Penn World Table release, does not exist in Crossref at all, because that DOI is registered with DataCite.

When Crossref is silent or wrong, we do not fill the gap from memory.
We resolve the missing value against another named source and name that source in the entry comment.
We prefer, in this order, the reference lists that publishers deposit with Crossref, then Semantic Scholar, then OpenAlex.
Data releases go to DataCite and books go to Open Library, because neither is registered with Crossref.

The deposited reference lists deserve special mention, because they solve the truncated page problem from inside Crossref itself.
Springer and Elsevier deposit the full text of the references they cite, so an article that cites Solow will often state `70, 65-94` in its own reference list.
That is how we confirmed the last page of the Barro and Solow entries without leaving the Crossref API.

## The two things we never invent

**We never write a DOI we did not resolve.**
If a DOI does not resolve, the `doi` field is absent from the entry.
An absent field is honest, and a plausible but unresolvable identifier is a fabrication that will be discovered by a reader rather than by us.

**We never guess a volume, an issue or a page range the source does not state.**
If no source states the last page, we do not supply one from what the number ought to be.
Where we did supply one, a named source stated it, and the comment above the entry says which source that was.

These two rules apply to every value, including values that were already in the file when we arrived.
An inherited number is not verified merely because someone else typed it first.
We confirmed each inherited page range against a source before keeping it.

## The dated provenance comment

Every entry we corrected carries a comment immediately above it.
The comment is the trail that lets a reader audit one entry without auditing the file.
It takes this form:

```bibtex
% 2026-08-13: no doi field. Added doi = {10.2307/2118477} after
% resolving it against Crossref, which returned the full page range
% 407--437 directly.
@article{mrw1992,
  ...
}
```

The comment states three things and nothing else: the date, what was wrong or missing, and where the correct value came from.
It names the source explicitly, so a reader can repeat the same lookup and reach the same answer.
It sits immediately above the entry it describes, because a provenance note that drifts away from its entry is worse than no note at all.

We also comment entries we did not correct, whenever a verification subtlety would otherwise be invisible.
The Sala-i-Martin entry carries a comment because the same author published a second convergence article in the same year.
That other article appeared in the *European Economic Review*, and the two are easy to confuse.
The Quah, Nickell and Sala-i-Martin entries also record that Crossref confirmed only the first page, and that the last page came from elsewhere.

## Field conventions

These conventions are enforced throughout the file.
Each one exists because breaking it either loses information or produces a wrong render.
None of them is a matter of taste.

1. **Aligned equals signs.**
   Field names are padded with spaces so that the `=` signs line up within each entry.
   Alignment is per entry and not across the file, because entries carry fields of different lengths.
2. **Bare DOIs.**
   A DOI is written as `10.1257/aer.20130954`, with no `https://`, no `doi.org/` and no `doi:` prefix.
   The style file adds whatever prefix the venue wants.
3. **No `url` field anywhere.**
   A web resource records its address as `howpublished = {\url{...}}`.
   That keeps the address in the rendered entry, rather than in a field that many styles silently drop.
4. **No invented access dates.**
   None of the web resources cited here recorded when it was consulted, so none carries a `urldate`.
   An access date is a claim about our own behaviour, and inventing one is a fabrication like any other.
5. **Brace-protected acronyms and proper nouns.**
   The `apalike` style folds titles to sentence case, so `{Penn World Table}`, `{Python}`, `{Statsmodels}` and `{Galton}` are braced.
   Compound surnames are braced too, as `{Sala-i-Martin}`, which is what fixed the hyphen defect described above.
6. **TeX accents, never raw Unicode.**
   An accented name is written as `Mart\'{\i}n` and not as a literal accented character.
   The file then survives any encoding, any editor and any old toolchain.
7. **En dashes in page ranges.**
   A range is written `407--443`, using two hyphens, which LaTeX renders as an en dash.
   A single hyphen renders as a hyphen and reads as a typographic error.
8. **No trailing comma after the last field.**
   Some parsers accept a trailing comma and some do not.
   We do not write one, so the file parses everywhere.
9. **Absent, never blank.**
   A field the source does not state is omitted from the entry.
   An empty `number = {}` claims that we looked and found nothing, which is a different and usually false claim.

## Repeating the whole check

Two checks reproduce the verification from scratch.
The first resolves every identifier in the file against a live registry.
The second proves that the file parses, that every citation key resolves, and that the render is what we intended.

Check one walks the `doi` fields and reports the status code from each registry.
Every line should read `crossref 200`, except the Penn World Table release, which is a DataCite identifier.
Any other result is a defect, and the correct response is to remove the field rather than to repair it by guessing.

```bash
grep -E '^ +doi +=' references.bib | grep -oE '10\.[^}]+' | while read -r doi; do
  code=$(curl -s -o /dev/null -w '%{http_code}' \
           -A "yourname (mailto:you@example.org)" \
           "https://api.crossref.org/works/$doi")
  if [ "$code" != 200 ]; then
    dc=$(curl -s -o /dev/null -w '%{http_code}' "https://api.datacite.org/dois/$doi")
    code="crossref $code / datacite $dc"
  else
    code="crossref 200"
  fi
  printf '%-34s %s\n' "$doi" "$code"
done
```

Check two compiles a throwaway document that cites every key in the file and then reads the result.
Write a short `probe.tex` that loads `natbib`, cites all fifteen keys in one `\citep`, and sets `\bibliographystyle{apalike}`.
Then run the toolchain and read the text of the output:

```bash
pdflatex probe && bibtex probe && pdflatex probe && pdflatex probe
grep -ci undefined probe.log     # must print 0
pdftotext probe.pdf -            # now read the bibliography
```

The last line is the one people skip, and it is the one that found our only rendering defect.
Run it, then read the output rather than glancing at it.
A bibliography that compiles without a single error can still print a name wrongly.
