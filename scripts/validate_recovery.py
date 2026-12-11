"""Check the Q1 recovery rule on years where Q1 was published: hide it, recover it, compare."""

import numpy as np

from rentmodel.clean import load_rent, recover_rents

rent = load_rent("data/raw/rent.csv")
for year in range(2019, 2026):
    sub = rent[rent.year == year].copy()
    hide = (sub.period == "gener-març") & sub.rent.notna() & (sub.contracts >= 10)
    truth = sub[hide].set_index("code").rent
    sub.loc[hide, "rent"] = np.nan
    out = recover_rents(sub)
    got = out[(out.period == "gener-març") & out.recovered].set_index("code").rent
    err = (got / truth.reindex(got.index) - 1).abs()
    print(f"{year}: hidden {hide.sum()}, recovered {len(got)}, max relative error {err.max():.2e}")
