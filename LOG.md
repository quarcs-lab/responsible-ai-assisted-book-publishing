# LOG.md — Working Narrative

A dated, plain-language diary a coauthor can follow **without reading code**. One
bullet per meaningful step; newest date last. Reference commits and issues so a
reader can jump to the detail. This file answers *what happened, in order* (see
`CLAUDE.md` §6).

Template:

```text
## YYYY-MM-DD

- <what I did and what I found, in plain words>. (commit <sha> / issue #N)
```

---

## 2026-12-21

- **The book template begins as a fork of research-102 (D-0001).**
  The owner decided to turn the article template into a template for open, AI-assisted books, modelled on the Macro 102 book.
  This repository was given a fresh history, and its first commit holds the governance core of research-102 at `2efee8b`, byte for byte, and nothing of the Solow study.
  The 103 imported files were compared blob by blob with research-102 at `2efee8b`, and none differs.
  The article files and the 158 earlier commits were moved, not deleted, to two folders beside this one.
  CI is expected to fail on this commit, because the imported gates and workflows still look for `manuscript.tex` and the Solow pipeline.
  The first pull request of the conversion removes that coupling.
