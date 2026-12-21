# data/: the data of the book

Each chapter reads its data from one folder, named by the number of the chapter: `ch01/` for Chapter 1, `appA/` for Appendix A.
A notebook reads a file from that folder when it runs in a copy of the book.
In Google Colab it reads the same folder of the site repository instead.
Stage 06 copies every chapter folder into the site, so the two always hold the same files.

Every folder has a README that names each of its files, with the source, the columns and how the file was made.
`scripts/checks/data_notes.py` refuses a folder without a README, and a file its README does not name.
A file is changed only together with its notes, in the same pull request.

| Folder | Read by | What it holds |
|---|---|---|
| `ch01/` | Chapter 1 | Long-run GDP per person, employment, inflation, unemployment, deficits and recessions, copied from the macro102 site. |
| `ch05/` | Chapter 5 | Penn World Table investment and income data, OECD membership and World Bank regions, copied from the macro102 site. |

Two other entries live here.
`STORE.lock` lists the large files kept out of git as release assets (`code/tools/datastore.py`).
`derived/` holds what the pipeline builds, such as the notebooks before execution, and is never committed.
