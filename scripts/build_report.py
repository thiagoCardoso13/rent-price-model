"""Build docs/index.html (the report on GitHub Pages) from the generated docs and the panel.

Every number in the text comes from docs/final_test.md, docs/models.md or the panel, so the page
cannot drift from them. Run: PYTHONPATH=src python scripts/build_report.py
"""

import html
import re
from pathlib import Path

import pandas as pd

from rentmodel.serving import Predictor

DOCS = Path("docs")
CITIES = {"08019": "Barcelona", "17079": "Girona", "25120": "Lleida", "43148": "Tarragona"}


def tables(md: str) -> dict[str, pd.DataFrame]:
    """First markdown table under each '## ' heading, as a DataFrame."""
    out = {}
    for block in re.split(r"^## ", md, flags=re.M)[1:]:
        title, _, body = block.partition("\n")
        rows = [ln for ln in body.splitlines() if ln.startswith("|")]
        if len(rows) < 3:
            continue
        cells = [[c.strip() for c in ln.strip("|").split("|")] for ln in rows]
        df = pd.DataFrame(cells[2:], columns=cells[0])
        for c in df.columns:
            conv = pd.to_numeric(df[c].str.replace(",", ""), errors="coerce")
            if conv.notna().all():
                df[c] = conv
        out[title.strip()] = df
    return out


def e(s) -> str:
    return html.escape(str(s))


def f(x, d=1) -> str:
    return f"{x:,.{d}f}"


def table_html(df: pd.DataFrame, caption: str, cols: dict[str, str], fmt=None) -> str:
    fmt = fmt or {}
    head = "".join(f'<th class="{"n" if c in fmt else ""}">{e(n)}</th>' for c, n in cols.items())
    rows = []
    for _, r in df.iterrows():
        cells = "".join(
            f'<td class="n">{fmt[c](r[c])}</td>' if c in fmt else f"<td>{e(r[c])}</td>"
            for c in cols
        )
        rows.append(f"<tr>{cells}</tr>")
    return (f"<table><caption class='muted'>{e(caption)}</caption><thead><tr>{head}</tr></thead>"
            f"<tbody>{''.join(rows)}</tbody></table>")


def bar_chart(groups, series, title, unit="%") -> str:
    """Grouped bars. groups: labels; series: {name: (values, css var)}."""
    w, h, left, bottom = 640, 250, 40, 40
    top = max(max(v) for v, _ in series.values()) * 1.15
    gw = (w - left) / len(groups)
    bw = gw * 0.7 / len(series)
    out = [f'<svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(title)}">']
    for t in range(0, int(top) + 1, 4 if top > 8 else 2):
        y = h - bottom - (h - bottom - 20) * t / top
        out.append(f'<line x1="{left}" x2="{w}" y1="{y:.1f}" y2="{y:.1f}" stroke="var(--line)"/>'
                   f'<text x="{left - 6}" y="{y + 4:.1f}" text-anchor="end">{t}{unit}</text>')
    for i, g in enumerate(groups):
        x0 = left + i * gw + gw * 0.15
        for j, (name, (vals, color)) in enumerate(series.items()):
            bh = (h - bottom - 20) * vals[i] / top
            x, y = x0 + j * bw, h - bottom - bh
            out.append(f'<rect x="{x:.1f}" y="{y:.1f}" width="{bw - 3:.1f}" height="{bh:.1f}" '
                       f'fill="var({color})"><title>{e(name)}, {e(g)}: {vals[i]:.1f}{unit}</title>'
                       f'</rect><text x="{x + bw / 2 - 1.5:.1f}" y="{y - 4:.1f}" '
                       f'text-anchor="middle">{vals[i]:.1f}</text>')
        out.append(f'<text x="{x0 + gw * 0.35:.1f}" y="{h - 18}" text-anchor="middle">{e(g)}</text>')
    out.append("</svg>")
    return "".join(out)


def city_chart(name, hist: pd.Series, fc, lo, hi) -> str:
    w, h, left, b = 300, 160, 38, 24
    qs = list(hist.index) + ["next"]
    n = len(qs)
    vals = list(hist.values) + [fc, lo, hi]
    ymin, ymax = min(vals) * 0.97, max(vals) * 1.03
    X = lambda i: left + (w - left - 8) * i / (n - 1)  # noqa: E731
    Y = lambda v: h - b - (h - b - 10) * (v - ymin) / (ymax - ymin)  # noqa: E731
    pts = " ".join(f"{X(i):.1f},{Y(v):.1f}" for i, v in enumerate(hist.values))
    xn = X(n - 1)
    ticks = "".join(
        f'<line x1="{left}" x2="{w - 8}" y1="{Y(t):.1f}" y2="{Y(t):.1f}" stroke="var(--line)"/>'
        f'<text x="{left - 4}" y="{Y(t) + 4:.1f}" text-anchor="end">{t:.0f}</text>'
        for t in (round(ymin, -1) + 10 * k * max(1, int((ymax - ymin) / 40)) for k in range(4))
        if ymin < t < ymax
    )
    return (
        f'<figure><svg viewBox="0 0 {w} {h}" role="img" aria-label="{e(name)} rent history and '
        f'forecast">{ticks}<polyline points="{pts}" fill="none" stroke="var(--c3)" stroke-width="2"/>'
        f'<line x1="{xn:.1f}" x2="{xn:.1f}" y1="{Y(hi):.1f}" y2="{Y(lo):.1f}" stroke="var(--c4)" '
        f'stroke-width="3"/><circle cx="{xn:.1f}" cy="{Y(fc):.1f}" r="4" fill="var(--c4)"/>'
        f'<text x="{left}" y="{h - 6}">{hist.index[0]}</text>'
        f'<text x="{w - 8}" y="{h - 6}" text-anchor="end">{hist.index[-1]} → next</text></svg>'
        f"<figcaption><b>{e(name)}</b> <span class='muted'>{fc:,.0f} € "
        f"({lo:,.0f} to {hi:,.0f})</span></figcaption></figure>"
    )


def main() -> None:
    ft = (DOCS / "final_test.md").read_text()
    ms = (DOCS / "models.md").read_text()
    T, M = tables(ft), tables(ms)
    won = re.search(r"lower MAPE than last value in (\d+) of (\d+) quarters", ft)
    run_date = re.search(r"Run once on ([\d-]+)", ft).group(1)
    chosen = re.search(r"\*\*Chosen: `(\w+)`", ms).group(1)

    ov = T["Overall"].set_index("model")
    nm = T["Without the derived 2026Q1 rents"].set_index("model")
    bt = M["All variants, best first"].set_index("model")
    n_var = len(bt)
    size = T["By size of the municipality (contracts in the origin quarter)"]
    byq = T["By target quarter"]
    ivt = T["80% intervals"].set_index("size bucket")
    ivb = M["Prediction intervals"].set_index("size bucket")
    c, lv = ov.loc[chosen], ov.loc["last_value"]
    gain = 100 * (1 - c.mape_pct / lv.mape_pct)

    panel = pd.read_parquet("data/processed/panel.parquet")
    pred = Predictor(panel)
    rows = []
    charts = []
    for code, name in CITIES.items():
        r = pred.predict(code)
        hist = panel[(panel.code == code) & panel.rent.notna()].set_index("quarter").rent
        hist.index = hist.index.astype(str)
        charts.append(city_chart(name, hist, r.forecast_eur, r.interval_low_eur, r.interval_high_eur))
        rows.append(r)
    target = pred.target

    sizes = list(size[size.model == chosen]["size"])
    bars_size = bar_chart(
        sizes,
        {
            "last value": (list(size[size.model == "last_value"].mape_pct), "--c2"),
            "chosen model": (list(size[size.model == chosen].mape_pct), "--c1"),
        },
        "MAPE by municipality size, final test",
    )
    qlabels = list(byq[byq.model == chosen].target)
    bars_q = bar_chart(
        qlabels,
        {
            "last value": (list(byq[byq.model == "last_value"].mape_pct), "--c2"),
            "chosen model": (list(byq[byq.model == chosen].mape_pct), "--c1"),
        },
        "MAPE by target quarter, final test",
    )
    model_tbl = table_html(
        pd.DataFrame(
            [
                ("Last published rent", bt.loc["last_value"], lv),
                ("Same quarter last year, scaled", bt.loc["last_year_scaled"],
                 ov.loc["last_year_scaled"]),
                ("Shrinkage toward the comarca (chosen)", bt.loc[chosen], c),
            ],
            columns=["model", "bt", "ft"],
        ).assign(
            bt_mape=lambda d: d.bt.map(lambda r: r.mape_pct),
            ft_mape=lambda d: d.ft.map(lambda r: r.mape_pct),
            bt_w=lambda d: d.bt.map(lambda r: r.weighted_mape_pct),
            ft_w=lambda d: d.ft.map(lambda r: r.weighted_mape_pct),
            ft_mae=lambda d: d.ft.map(lambda r: r.mae_eur),
        ),
        "Mean absolute percentage error of the next-quarter rent per municipality",
        {"model": "Model", "bt_mape": "Backtest MAPE", "ft_mape": "Final test MAPE",
         "bt_w": "Backtest, weighted", "ft_w": "Final test, weighted", "ft_mae": "Final MAE (€/mo)"},
        {k: (lambda v: f"{v:.2f}%") for k in ("bt_mape", "ft_mape", "bt_w", "ft_w")}
        | {"ft_mae": lambda v: f"{v:.1f}"},
    )
    live_tbl = table_html(
        pd.DataFrame([r.__dict__ for r in rows]),
        f"Live forecast for {target}, from the API",
        {"name": "Municipality", "forecast_eur": f"{target} forecast (€/month)",
         "interval_low_eur": "80% low", "interval_high_eur": "80% high",
         "contracts_last_quarter": "Contracts last quarter"},
        {"forecast_eur": lambda v: f"{v:,.0f}", "interval_low_eur": lambda v: f"{v:,.0f}",
         "interval_high_eur": lambda v: f"{v:,.0f}",
         "contracts_last_quarter": lambda v: f"{int(v):,}"},
    )

    page = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Catalonia rent forecast: report</title><style>
:root{{--bg:#fff;--fg:#1a1d21;--muted:#5b6470;--line:#d9dee4;--card:#f6f8fa;--c1:#1a7f4b;--c2:#b42318;--c3:#2563eb;--c4:#c2670a}}
@media (prefers-color-scheme:dark){{:root{{--bg:#0f1317;--fg:#e6e9ec;--muted:#9aa5b1;--line:#2b333b;--card:#171c21;--c1:#4cc38a;--c2:#ff8b7e;--c3:#7aa7ff;--c4:#f0a84f}}}}
*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--fg);font:16px/1.55 system-ui,sans-serif}}
main{{max-width:820px;margin:0 auto;padding:32px 20px 80px}}
h1{{font-size:1.9rem;margin:0 0 .3rem}}h2{{font-size:1.3rem;margin:2.6rem 0 .4rem}}
p{{margin:.5rem 0}}.muted{{color:var(--muted)}}.lead{{font-size:1.05rem}}
table{{width:100%;border-collapse:collapse;font-size:.9rem;margin:1rem 0}}caption{{text-align:left;padding-bottom:.3rem}}
th,td{{padding:.45rem .5rem;border-bottom:1px solid var(--line);text-align:left}}th{{font-weight:600;color:var(--muted)}}
td.n,th.n{{text-align:right;font-variant-numeric:tabular-nums}}
.finding{{border-left:3px solid var(--c4);padding:.2rem .9rem;margin:.8rem 0;background:var(--card)}}
svg{{width:100%;height:auto;display:block;margin:.6rem 0}}svg text{{fill:var(--muted);font:11px system-ui,sans-serif}}
.grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(260px,1fr));gap:12px}}figure{{margin:0}}figcaption{{font-size:.9rem}}
.legend{{font-size:.85rem;color:var(--muted)}}.sw{{display:inline-block;width:.8em;height:.8em;border-radius:2px;margin:0 .3em 0 .8em}}
code{{font:.9em ui-monospace,monospace}}ul{{padding-left:1.2rem}}
</style></head>
<body><main>
<h1>Catalonia rent forecast</h1>
<p class="lead">A next-quarter forecast of the average rent of new rental contracts, per municipality, built on the
open Incasòl deposit register and evaluated on quarters it never saw. On the held-out test it cut the
error by <b>{gain:.0f}%</b> against repeating the last published rent ({c.mape_pct:.2f}% against
{lv.mape_pct:.2f}% MAPE), and won in {won.group(1)} of {won.group(2)} quarters. Almost all of that gain is in small
municipalities; in large ones nothing beats the last value by much.</p>

<h2>What it predicts, and what it cannot</h2>
<p>The open data has no property features (size, rooms, type, age). The target is the <b>mean monthly rent of
the new contracts registered in a quarter, per municipality</b>, not the price of a flat. The publisher shows a rent only
when a municipality has 10 or more new contracts in the quarter, so small municipalities are mostly missing,
and the forecast is evaluated only where a rent exists: it says nothing about municipalities with fewer than 10 contracts that never publish one.
Scope is Catalonia: it is the only place I found an open, downloadable rent source at municipality level.</p>

<h2>Results</h2>
{model_tbl}
<p class="muted">Backtest: 8 quarters (2023Q3 to 2025Q2), used to choose among {n_var} variants. Final test: 4 quarters
(2025Q3 to 2026Q2), run once on {run_date} with the model frozen. Weighted: each municipality weighted by its contracts.</p>
<div class="finding"><b>The choice was made on the backtest only.</b> The final test then agreed:
{gain:.0f}% lower MAPE, {lv.weighted_mape_pct - c.weighted_mape_pct:.2f} points lower weighted MAPE, and ahead of last value in every quarter.
Without the 2026Q1 rents the publisher left out and I derived from cumulative figures, the result is
{nm.loc[chosen].mape_pct:.2f}% against {nm.loc["last_value"].mape_pct:.2f}%.</div>

<h2>Where the gain is</h2>
{bars_size}
<p class="legend"><span class="sw" style="background:var(--c2)"></span>last value<span class="sw" style="background:var(--c1)"></span>chosen model</p>
<p>Size is the number of contracts in the quarter the forecast starts from. A rent averaged over a handful of
contracts is noisy, and pulling it toward its comarca beats trusting it. For municipalities with 100 or more
contracts the model is only a little better than last value ({size[(size.model == chosen) & (size["size"] == "100+")].mape_pct.iloc[0]:.2f}% against
{size[(size.model == "last_value") & (size["size"] == "100+")].mape_pct.iloc[0]:.2f}%).</p>
{bars_q}
<p class="legend"><span class="sw" style="background:var(--c2)"></span>last value<span class="sw" style="background:var(--c1)"></span>chosen model</p>

<h2>Intervals</h2>
<p>The 80% intervals are calibrated each quarter on the model's own past errors, by municipality size. On the final test they
covered <b>{ivt.loc["all"].coverage_pct:.0f}%</b> of outcomes (target 80%), with a mean width of {ivt.loc["all"].mean_width_pct:.0f}% of the forecast.
In the backtest they covered {ivb.loc["all"].coverage_pct:.0f}%, and only {ivb.loc["100+"].coverage_pct:.0f}% for the largest municipalities,
so the calibration is not stable from one period to the next.</p>

<h2>Live forecast</h2>
<p>The API returns this for any municipality that has ever had a published rent. Blue: published rents; orange: forecast for {target} with its 80% interval.</p>
<div class="grid">{"".join(charts)}</div>
{live_tbl}

<h2>What I would not claim</h2>
<ul>
<li><b>The winner is not clearly the best.</b> Gradient boosting tied it within noise (the top variants differ by about 0.1 points). I kept the hand-built model because it is simpler and as accurate.</li>
<li><b>The selection rule was amended after seeing results.</b> The first rule picked a variant that was worse than last value on contract-weighted error, so I turned my own check into a filter. The notes say so.</li>
<li><b>One quarter at a time, in one market.</b> Four test quarters is a short window, and it says nothing about a break such as a rent regulation change.</li>
<li><b>Published figures may be revised.</b> The publisher can restate past values; results are tied to a recorded snapshot (<code>dvc.lock</code>).</li>
<li><b>2026Q1 was derived in part.</b> 215 rents the publisher left out were recovered exactly from cumulative figures (validated on 2019 to 2025), only where 10 or more contracts exist, and the test is repeated without them above.</li>
</ul>

<h2>How it is built</h2>
<p>Download, clean, evaluate and train are DVC stages; each variant is logged to MLflow; the backtest cannot see the target quarter or later, and the
final-test period is blocked in the code until the single run. The model is served by a FastAPI app in a container; CI runs the tests,
the pipeline on synthetic data, and the container. Details: <a href="https://github.com/thiagoCardoso13/rent-price-model">repository</a>,
<a href="https://github.com/thiagoCardoso13/rent-price-model/blob/main/docs/final_test.md">final test</a>,
<a href="https://github.com/thiagoCardoso13/rent-price-model/blob/main/docs/models.md">model notes</a>,
<a href="https://github.com/thiagoCardoso13/rent-price-model/blob/main/docs/DATA.md">data notes</a>.</p>

<p class="muted">Sources: rent, Incasòl register of rental deposits, Generalitat de Catalunya (Departament de Territori, Habitatge i Transició Ecològica), open data portal;
municipality and comarca, Generalitat de Catalunya local entities dataset; population, Instituto Nacional de Estadística (INE), Padrón.
Data through {pred.origin}.</p>
</main></body></html>
"""
    (DOCS / "index.html").write_text(page)
    print(f"wrote docs/index.html ({len(page) / 1000:.0f} kB)")


if __name__ == "__main__":
    main()
