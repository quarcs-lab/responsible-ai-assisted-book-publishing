# Data for Chapter 5: The Solow Growth Model

Read by the notebook of Chapter 5 of the Sample Book.
In a copy of the book it reads this folder, and in Google Colab it reads the same folder of the
site repository, where stage 06 copies it.

## Where these files come from

The files and the notes below come from the data of *Data Science and Macroeconomic Models*, by
Carlos Mendez (CC BY-NC 4.0): the folder `data/ch05/` of
<https://github.com/quarcs-lab/macro102-site> at commit `a67bb82` (2026-12-10).
Every file is a byte-for-byte copy.
The notes are kept word for word, except this opening, the files left out, and links made absolute.
A path they name, such as `build_data.py`, `merges/` or `../macro102/.work/`, belongs to the
macro102 repositories, and so does a file named here that is not in this folder.
The script that built the wider files is <https://github.com/quarcs-lab/macro102-site/blob/a67bb8232689308d63d492901128810b3495f85c/data/ch05/build_data.py>.

## File copied from the macro102 collect-data output

It comes from the Penn World Table 11.0 (Feenstra, Inklaar & Timmer; GGDC, <https://doi.org/10.34894/FABVLR>).

- `fig5-3.csv`: `iso3, country, inv_rate_avg_1990_2023, ky_2023`. Investment rate (csh_i, percent) averaged 1990–2023, and the capital-output ratio in 2023. Capital is built by perpetual inventory from csh_i × rgdpo with a 5% depreciation rate. 110 countries.

## Wider file built for the notebook widgets

- `pwt_panel.csv`: `iso3, country, year, gdp_pc, inv_rate, oecd`. One row per country and year, 1950–2023, for 185 countries.
  - `gdp_pc` is rgdpo/pop in 2021 US$.
  - `inv_rate` is csh_i × 100.
  - `oecd` flags the 24 OECD countries of the textbook figure.

  It is built by `build_data.py` from the PWT 11.0 subset saved by macro102's `/collect-data`. It reproduces `fig5-8.csv` to within 0.0002 percentage points.
  - Known quirk: Venezuela's 2023 GDP per person (about $160) is implausible, an effect of hyperinflation on the PWT price data. The notebook uses this as a data-cleaning example.

## Multi-country files (conventions §6b)

Made by `build_data.py`.

- `oecd_members.csv`: `iso3, country, joined, in_textbook`. The 38 OECD members in 2026 with the year each joined (OECD, "Members and partners", <https://www.oecd.org/en/about/members-partners.html>; 20 founding members in 1961, then Italy 1962 … Costa Rica 2021), and whether the country is one of the textbook's 24 in Figure 5.8. Used by Figure 8 to add the 14 later members (6 of them have PWT data in 1960).
- `regions.csv`: `iso3, country, region, income_group`. Same as `../ch04/regions.csv`: the World Bank region and income group of the 185 PWT countries (World Bank country API, cached in `../macro102/.work/ch05/notebook-raw/`; Taiwan, Anguilla and Montserrat added by hand). Used for the website region menu of Figure 10.

## Bolivia

No rows added. Bolivia (`BOL`, "Bolivia (Plurinational State of)") is already in `pwt_panel.csv` (1950–2023,
`oecd` = False), `fig5-3.csv`, `fig5-9.csv` and `regions.csv`; its rows stay as they are, because they feed the
default views. The website charts add tagged, legend-only Bolivia traces drawn from them, including Figure 8 (OECD
members), where Bolivia's growth comes from `pwt_panel.csv` and stays out of the OECD groups and their lines
(macro102 `/write-bolivia-data`, `merges/ch05.py`).
