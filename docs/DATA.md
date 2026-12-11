# Data notes

Phase 0 results, checked on 2026-12-11. Reproduce the counts with
`PYTHONPATH=src python scripts/check_sources.py`.

## Rent: Incasòl rental deposit register

Dataset "Preu mitjà del lloguer d'habitatges per municipi" (Socrata id `qww9-bvhh`), published by
the Departament de Territori, Habitatge i Transició Ecològica of the Generalitat de Catalunya. It
counts every rental contract whose deposit was registered at Incasòl in the period. Last update by
the publisher: 2026-11-02.

| Fact | Observed |
|---|---|
| Rows | 47,541, for 945 municipalities, 2007 to 2026 |
| Columns | `codi_territorial` (5-digit INE code), `nom_territori`, `any`, `periode`, `habitatges` (new contracts), `renda` (mean monthly rent, EUR), `tram_preus` |
| 2007 to 2018 | one row per municipality and year |
| From 2019 | the four quarters plus cumulative periods (Jan-Jun, Jan-Sep, Jan-Dec) that overlap them. 20,324 rows are in disjoint quarters, 30 quarters from 2019Q1 to 2026Q2, no duplicate municipality-quarter. |
| Rows without `renda` | 20,947 of 47,541 (44%) |

### Anonymisation rule

In the disjoint quarters, `renda` is present when the municipality has **10 or more contracts**,
and empty below that, with one exception (next section). So the missing values are not random: they
are the small municipalities.

In 2026Q2, 8 municipalities have 500 or more contracts and 34 have 100 to 499; all have a rent.
Of 413 municipalities with fewer than 10 contracts, only 64 still show one. The contracts in
municipalities without a rent are 781 of 26,449 (3%), so a model that scores only municipalities
with a rent still covers about 97% of the contracts, but only about 47% of the municipalities.

### Publisher gap in 2026Q1, and how it is filled

2026Q1 has a rent for only 36 municipalities. 222 municipalities with 10 or more contracts have
`renda` empty there, while the cumulative Jan-Jun 2026 rows are complete.

A cumulative rent is the contract-weighted mean of its quarters, so a missing quarter follows from
the cumulative rows: Q1 from Jan-Jun and Apr-Jun, Qk from the cumulative up to k and up to k-1.
`scripts/validate_recovery.py` tests this on 2019 to 2025: it hides each published Q1 rent with 10
or more contracts, recovers it, and compares. In every year the maximum relative error is below
0.007% (rounding), for 91 to 98% of the rents (the rest lack a usable cumulative row).

Applied to 2026Q1, it fills 215 of the 222. Of the 253 municipalities with 10 or more contracts, 251 now have
a rent and 2 stay empty (their contract counts do not add up, or a cumulative row is missing). The panel has a
`recovered` flag. Two limits on purpose:

- Only rows with 10 or more contracts are recovered. Rents under that threshold are hidden by the
  publisher, and its licence forbids reversing the anonymisation, so those are never derived.
- A recovery needs the contract counts to add up exactly; otherwise the rent stays missing.

Whether the publisher will later publish the Q1 values itself is unknown. The model code must not
depend on the recovered rows: results are reported with and without them.

### How much rents move

For municipality pairs with a rent in two consecutive quarters (8,201 pairs), the mean
quarter-to-quarter change is +1.7%, the median +1.0% and the standard deviation 13%. The
interquartile range is -4.9% to +7.2%. Most of the spread comes from small municipalities,
where a mean over 10 to 30 contracts is noisy. This is the number any model has to beat: the
last value is right to within a few percent for large municipalities.

### Licence

The dataset page says "See Terms of Use". The Generalitat's open data licence ("Llicència oberta
d'ús d'informació - Catalunya", see its
[licence page](https://administraciodigital.gencat.cat/ca/dades/dades-obertes/informacio-practica/llicencies/))
allows reuse, redistribution and derived works worldwide, with attribution. The repo therefore
downloads the data at run time instead of committing it, and credits the source in the README and
the report. This note is my reading of the licence page, not legal advice.

## Cleaned panel

`python -m rentmodel.ingest` downloads the three files to `data/raw/` (git-ignored, cached).
`python -m rentmodel.clean` writes `data/processed/panel.parquet` (20,324 rows: municipality x
disjoint quarter with contracts, rent, `recovered`, comarca, province, population) and
`annual.parquet` (15,297 yearly rows, 2007 on). After cleaning: rent is missing in about 51% of
panel rows, comarca and province in none, population in none.

## Comarca and province

Dataset "Dades generals dels ens locals de Catalunya" (`6nei-4b44`). Its 10-digit municipality
code starts with the 5-digit INE code, so the join is on `code[:5]`: **945 of 945** municipalities
map to a comarca. The source leaves the province empty on some rows, so the province is read from
the first two digits of the INE code (08 Barcelona, 17 Girona, 25 Lleida, 43 Tarragona).

## Population: INE Padrón

INE Tempus table 29005, total inhabitants per municipality, last 8 years (2019 to 2026):
**945 of 945** municipalities found. The response is large (about 35 MB) and holds all of Spain,
so the ingest stage filters it down. The Generalitat's own population dataset (`b4rr-d25b`) was
rejected: it stops at 2020.

Use of INE data requires citing INE as the source. Population is an optional feature: it is kept
only if it improves the backtest.

## Not found

- Property features (size, rooms, type, age, furnished): not in any open dataset checked.
- Spain-wide rent: SERPAVI has no bulk download that I could find; the INE rent index is too
  aggregated for municipalities. Hence Catalonia only.
