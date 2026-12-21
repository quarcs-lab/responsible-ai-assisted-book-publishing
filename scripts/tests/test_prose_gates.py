"""The prose gates on chapter sources (issue #11): the reader, style and references.

Every rule is tested on a small chapter written here, with each planted
violation named by the gate and each allowed form passed. Nothing executes a
notebook.
"""
from __future__ import annotations

import importlib.util
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[2]
CHECKS = ROOT / "scripts" / "checks"
sys.path.insert(0, str(CHECKS))


def load(name):
    spec = importlib.util.spec_from_file_location(name, CHECKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


Q = load("qmd")
S = load("style")
REFS = load("references")


def write(tmp_path, text, name="ch01-test.qmd"):
    path = tmp_path / name
    path.write_text(text)
    return path


def paras(text):
    return Q.scan(text)[1]


# ------------------------------------------------------------------ reader ---
def test_reader_skips_what_is_not_prose():
    text = ("---\ntitle: \"T\"\n---\n\n# Title\n\n```{python}\nx = 1\n```\n\n"
            "$$\nk = 2\n$$\n\n<!-- a comment -->\n\n| a | b |\n|---|---|\n\n"
            "![A chart](fig.png)\n\n[![Badge](b.svg)](https://x.org) [Open](https://y.org)\n\n"
            "{{< book colab_url >}}\n\nOne prose line.\n")
    lines, _ = Q.scan(text)
    assert [(line.kind, line.text) for line in lines] == [("heading", "Title"),
                                                          ("para", "One prose line.")]


def test_reader_reduces_inline_markup():
    assert Q.plain("**Bold** and *it*, `x = 0.4`, $s = 0.4$, a [link](https://a.org/b).") == \
        "Bold and it, CODE , MATH , a link."


def test_citations_and_cross_references_differ():
    text = "As @fig-growth shows, [@solow1956, p. 3] and @romer1990 agree; see [@sec-a; @tbl-b]."
    assert Q.plain(text) == "As REF shows, CITE and CITE agree; see REF ."
    assert Q.citation_keys(text) == ["solow1956", "romer1990"]


def test_an_email_and_a_link_address_are_not_citations():
    assert Q.citation_keys("Write to a@b.org or open [the page](https://x.org/@user).") == []


def test_run_in_head_is_kept_apart():
    line = Q.scan("**The question.** Why do some countries grow?\n")[0][0]
    assert (line.head, line.text, line.full) == (
        "The question.", "Why do some countries grow?", "The question. Why do some countries grow?")


def test_kinds_of_lines():
    text = ("- an item\n  its continuation\n\n::: {.callout-note}\nIn a box.\n:::\n\n"
            "<details>\n<summary>Hint</summary>\n\nA hint.\n\n</details>\n\n> A quotation.\n")
    assert [line.kind for line in Q.scan(text)[0]] == ["list", "list", "callout", "details", "quote"]


def test_display_math_does_not_split_a_paragraph():
    text = "Capital grows as\n\n$$\nk' = sy - dk\n$$\n\nwhere s saves. It is a rule. It holds.\n"
    (par,) = paras(text)
    assert par.text == "Capital grows as where s saves. It is a rule. It holds."


def test_a_blank_line_splits_paragraphs():
    assert len(paras("One. Two. Three.\n\nFour. Five. Six.\n")) == 2


@pytest.mark.parametrize("text,why", [
    ("Run the next cell.\n\n```{python}\nx = 1\n```\n", "a lead-in"),
    ("The list has two items.\n\n- one\n- two\n", "a lead-in"),
    ("Here is the rule:\n\nIt holds. It is old. It is true.\n", "a lead-in"),
    ("**Source:** made up for the test.\n", "a source note"),
    ("**Your turn.** Move the slider.\n", "a Your turn prompt"),
    ("### Your turn\n\nMove the slider.\n", "a Your turn prompt"),
    ("## Practice problems\n\nSolve it.\n", "a practice problem"),
    ("::: {.callout-tip}\nA tip.\n:::\n", "a callout"),
    ("- one item\n", "a list"),
])
def test_book_exemptions_from_the_paragraph_rule(text, why):
    assert paras(text)[0].exempt() == why


def test_an_ordinary_short_paragraph_is_not_exempt():
    (par,) = paras("Only one sentence here.\n\n## Next\n")
    assert par.exempt() == "" and par.followed_by == "heading"


# ------------------------------------------------------------------- style ---
def style(tmp_path, capsys, text):
    hard, warn = S.check_file(write(tmp_path, text))
    return hard, warn, capsys.readouterr().out


def test_clean_prose_passes(tmp_path, capsys):
    text = ("# Title\n\nThe model has one good. Islanders save a share of it. "
            "The rest is eaten.\n")
    text = text.replace(". ", ".\n")
    assert style(tmp_path, capsys, text)[:2] == (0, 0)


@pytest.mark.parametrize("line,rule", [
    ("It grows. It stops.", "H1"),
    ("It grows \u2014 and then it stops.", "H2"),
    ("It grows -- and then it stops.", "H2"),
    ("It doesn't grow.", "H3"),
    ("The economy's capital grows.", "H4"),
    ("**Why doesn't it grow?** The answer is simple.", "H3"),
])
def test_each_line_rule_is_named(tmp_path, capsys, line, rule):
    text = f"<!-- style: allow-short-paragraph one line is the test -->\n{line}\n"
    hard, _, out = style(tmp_path, capsys, text)
    assert hard == 1 and f": {rule} " in out


def test_a_name_may_take_a_possessive(tmp_path, capsys):
    text = "Solow's model is old.\nIt is still taught.\nIt still works.\n"
    assert style(tmp_path, capsys, text)[0] == 0


def test_run_in_head_is_not_a_second_sentence(tmp_path, capsys):
    text = "**The question.** Why do some countries grow?\nWe ask it twice.\nWe answer it once.\n"
    assert style(tmp_path, capsys, text)[0] == 0


def test_an_abbreviation_is_only_a_whole_word(tmp_path, capsys):
    """"p." is the abbreviation of page, but the end of "step." is a full stop (issue #24)."""
    ends = "We take one more step.\nThe chart colors each group.\nNothing else can help.\n"
    assert style(tmp_path, capsys, ends)[0] == 0
    hard, _, out = style(tmp_path, capsys, "We take one more step. Then we stop.\nA second line.\nA third line.\n")
    assert hard == 1 and ": H1 " in out
    real = ("See p. 12 and pp. 3-4, as in Fig. 3, Figs. 4 and 5, the U.S. data and e.g. Japan.\n"
            "A second line.\nA third line.\n")
    assert style(tmp_path, capsys, real)[0] == 0


def test_short_paragraph_is_h5(tmp_path, capsys):
    hard, _, out = style(tmp_path, capsys, "Only one sentence.\n\n## Next\n")
    assert hard == 1 and "H5 paragraph has 1 sentence(s)" in out


def test_waiver_needs_a_reason(tmp_path, capsys):
    hard, _, out = style(tmp_path, capsys, "<!-- style: allow-short-paragraph -->\nOne sentence.\n")
    assert hard == 1 and "waiver without a reason" in out
    text = "<!-- style: allow-short-paragraph the chapter ends here -->\nOne sentence.\n"
    assert style(tmp_path, capsys, text)[0] == 0


def test_long_line_and_placeholder_warn(tmp_path, capsys):
    long = " ".join(["word"] * 31) + "."
    text = f"{long}\nA second line.\nA third line with [PENDING].\n"
    hard, warn, out = style(tmp_path, capsys, text)
    assert hard == 0 and warn == 2 and "W1 line has 31 words" in out and "W3 1 [PENDING]" in out


def test_code_and_math_are_not_read(tmp_path, capsys):
    text = ("Nothing below is prose.\nThe code and the math are skipped.\nSo is the table.\n\n"
            "```{python}\nprint(\"It doesn't. It won't.\")\n```\n\n$$\na -- b\n$$\n\n| it's | x |\n")
    assert style(tmp_path, capsys, text)[0] == 0


def test_style_skips_without_sources(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(S, "ROOT", tmp_path)
    assert S.main([]) == 0
    assert "SKIP style" in capsys.readouterr().out


def test_style_refuses_an_option():
    assert S.main(["--fix"]) == 2


# -------------------------------------------------------------- references ---
BIB = """@book{jones2024,
  author = {Jones, Charles I.},
  title = {Macroeconomics},
  publisher = {W. W. Norton},
  year = {2024}
}
@article{solow1956,
  author = {Solow, Robert M.},
  title = {A Contribution to the Theory of Economic Growth},
  journal = {Quarterly Journal of Economics},
  year = {1956}
}
"""


def refs(tmp_path, capsys, chapter):
    bib = tmp_path / "refs.bib"
    bib.write_text(BIB)
    rc = REFS.main([str(bib), str(write(tmp_path, chapter))])
    return rc, capsys.readouterr().out


def test_every_key_cited_and_defined_passes(tmp_path, capsys):
    rc, out = refs(tmp_path, capsys, "As @solow1956 showed, and [@jones2024, ch. 5] retells.\n")
    assert rc == 0 and "0 errors, 0 warnings" in out


def test_undefined_key_is_r3_and_uncited_entry_is_w1(tmp_path, capsys):
    rc, out = refs(tmp_path, capsys, "As @fig-a shows, [@solow1956] and @romer1990 differ.\n")
    assert rc == 1
    assert "R3 romer1990 is cited but not defined" in out
    assert "W1 jones2024 is defined but never cited" in out
    assert "fig-a" not in out


def test_code_and_comments_cite_nothing(tmp_path, capsys):
    chapter = ("[@solow1956; @jones2024]\n\n```{python}\nx = \"@notakey\"\n```\n\n"
               "<!-- @alsonot -->\n")
    assert refs(tmp_path, capsys, chapter)[0] == 0


def test_nocite_star_counts_every_entry(tmp_path, capsys):
    rc, out = refs(tmp_path, capsys, "---\nnocite: |\n  @*\n---\n\nNo citation here.\n")
    assert rc == 0 and "W1" not in out
