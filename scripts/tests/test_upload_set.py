"""The upload set is read from the flattened manuscript, and a gap in it fails.

`scripts/checks/upload_set.py` replaced a list of three figure names in the
`submission-check` job, which held only for the worked example (issue #46).
These tests hold the helper to what that list promised: every figure the
paper includes is copied, and a missing one is an error rather than a silence.
"""
from __future__ import annotations

import importlib.util
import pathlib

import pytest

REPO = pathlib.Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("upload_set", REPO / "scripts" / "checks" / "upload_set.py")
US = importlib.util.module_from_spec(spec)
spec.loader.exec_module(US)

TEX = r"""
\documentclass{elsarticle}
% \includegraphics{commented_out.pdf} is not a figure of the paper
\begin{document}
\widefigure{\includegraphics[width=\widewidth]{fig1_paths.pdf}}
\includegraphics{fig2_bars}
\includegraphics [scale=0.5] {fig3_map.png}
\includegraphics{fig1_paths.pdf}
A literal 50\% stays text.
\end{document}
"""


def submission(tmp_path, tex=TEX, files=("fig1_paths.pdf", "fig2_bars.pdf", "fig3_map.png")):
    folder = tmp_path / "submission"
    folder.mkdir()
    (folder / "manuscript.tex").write_text(tex)
    for name in (*US.SUPPORT, *files):
        (folder / name).write_text("x")
    return folder


def test_every_included_figure_is_listed_once_in_order():
    assert US.figures(TEX) == ["fig1_paths.pdf", "fig2_bars.pdf", "fig3_map.png"]


def test_the_set_is_the_manuscript_its_support_files_and_its_figures(tmp_path):
    files, problems = US.upload_set(submission(tmp_path))
    assert problems == []
    assert [p.name for p in files] == ["manuscript.tex", *US.SUPPORT,
                                       "fig1_paths.pdf", "fig2_bars.pdf", "fig3_map.png"]


def test_a_missing_figure_is_an_error_and_nothing_is_copied(tmp_path):
    folder = submission(tmp_path, files=("fig1_paths.pdf", "fig3_map.png"))
    out = tmp_path / "_upload"
    assert US.main(["--folder", str(folder), "--copy-to", str(out)]) == 1
    assert not out.exists()


def test_a_missing_manuscript_is_an_error(tmp_path):
    (tmp_path / "submission").mkdir()
    assert US.main(["--folder", str(tmp_path / "submission")]) == 1


def test_a_path_with_a_folder_is_refused(tmp_path):
    folder = submission(tmp_path, tex=r"\includegraphics{figures/fig1.pdf}", files=())
    _, problems = US.upload_set(folder)
    assert any("bare file" in p for p in problems)


def test_a_paper_with_no_figure_uploads_the_manuscript_alone(tmp_path):
    folder = submission(tmp_path, tex=r"\begin{document}Text.\end{document}", files=())
    out = tmp_path / "_upload"
    assert US.main(["--folder", str(folder), "--copy-to", str(out)]) == 0
    assert sorted(p.name for p in out.iterdir()) == sorted(["manuscript.tex", *US.SUPPORT])


def test_the_workflow_names_no_figure_and_calls_the_helper():
    workflow = (REPO / ".github" / "workflows" / "build-manuscript.yml").read_text()
    assert "scripts/checks/upload_set.py --copy-to _upload" in workflow
    assert "cp submission/fig" not in workflow


@pytest.mark.parametrize("path", [".claude/hooks/session-start.sh",
                                  ".github/workflows/build-manuscript.yml"])
def test_the_fixture_check_names_no_project_file(path):
    text = (REPO / path).read_text()
    assert "fixtures/generated/planted_truth.json" in text
    assert "pwt_fixture" not in text


def test_the_example_paper_passes_the_helper():
    files, problems = US.upload_set(REPO / "submission")
    if not (REPO / "submission" / "manuscript.tex").exists():
        pytest.skip("this project has not built submission/ yet")
    assert problems == [], problems
