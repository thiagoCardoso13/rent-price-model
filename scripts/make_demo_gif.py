"""Render docs/demo.gif from docs/final_test.md and the panel. Needs Pillow (not a runtime dep)."""

import sys
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).parent))
from build_report import CITIES, tables  # noqa: E402
from rentmodel.serving import Predictor  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
W, H = 1200, 675
MONO = "/System/Library/Fonts/Menlo.ttc"
BG, WHITE, GREY = "#0d1117", "#e6edf3", "#8b949e"
GREEN, RED, BLUE, ORANGE = "#3fb950", "#ff7b72", "#58a6ff", "#d29922"


def font(size):
    return ImageFont.truetype(MONO, size)


def canvas(title, subtitle=""):
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((56, 36), title, fill=WHITE, font=font(32))
    if subtitle:
        d.text((56, 88), subtitle, fill=GREY, font=font(20))
    return img, d


def hbars(d, items, top, scale_max, colors):
    for i, (label, value) in enumerate(items):
        y = top + i * 90
        d.text((56, y + 8), label, fill=WHITE, font=font(22))
        x0, width = 520, 560
        w = width * value / scale_max
        d.rectangle([x0, y, x0 + w, y + 48], fill=colors[i])
        d.text((x0 + w + 14, y + 8), f"{value:.2f}%", fill=WHITE, font=font(24))


def main() -> None:
    ft = (ROOT / "docs/final_test.md").read_text()
    T = tables(ft)
    ov = T["Overall"].set_index("model")
    chosen = "shrinkage_k10_trend"
    lv, c, ls = ov.loc["last_value"], ov.loc[chosen], ov.loc["last_year_scaled"]
    gain = 100 * (1 - c.mape_pct / lv.mape_pct)
    size = T["By size of the municipality (contracts in the origin quarter)"]
    cover = T["80% intervals"].set_index("size bucket").loc["all"].coverage_pct
    frames = []

    img, d = canvas("Catalonia rent forecast", "Next-quarter average rent per municipality")
    for i, (t, col) in enumerate([
        ("Open data: Incasòl register of rental deposits", WHITE),
        ("Target: mean rent of new contracts, per municipality", WHITE),
        ("", WHITE),
        ("Final test: 4 quarters, run once,", GREEN),
        ("never used to choose anything", GREEN),
    ]):
        d.text((56, 200 + i * 52), t, fill=col, font=font(26))
    frames.append((img, 2600))

    img, d = canvas("Held-out test: error of the next-quarter rent", "MAPE per municipality, lower is better")
    hbars(d, [("Last published rent", lv.mape_pct), ("Same quarter last year", ls.mape_pct),
              ("Shrinkage toward comarca", c.mape_pct)], 190, 10, [RED, RED, GREEN])
    d.text((56, 500), f"{gain:.0f}% lower error than last value, ahead in every quarter",
           fill=GREEN, font=font(28))
    d.text((56, 550), f"80% intervals covered {cover:.0f}% of outcomes", fill=GREY, font=font(22))
    frames.append((img, 3200))

    img, d = canvas("Where the gain is", "MAPE by contracts in the quarter the forecast starts from")
    labels = list(size[size.model == chosen]["size"])
    a, b = size[size.model == "last_value"].mape_pct.tolist(), size[size.model == chosen].mape_pct.tolist()
    base, ph = 560, 360
    for i, lab in enumerate(labels):
        x = 140 + i * 250
        for j, (v, col) in enumerate([(a[i], RED), (b[i], GREEN)]):
            h = ph * v / 16
            d.rectangle([x + j * 90, base - h, x + j * 90 + 76, base], fill=col)
            d.text((x + j * 90 + 4, base - h - 28), f"{v:.1f}", fill=WHITE, font=font(20))
        d.text((x + 30, base + 14), lab, fill=WHITE, font=font(22))
    d.text((820, 150), "red: last value", fill=RED, font=font(18))
    d.text((820, 178), "green: chosen model", fill=GREEN, font=font(18))
    frames.append((img, 3200))

    panel = pd.read_parquet(ROOT / "data/processed/panel.parquet")
    pred = Predictor(panel)
    code, name = "17079", CITIES["17079"]
    r = pred.predict(code)
    hist = panel[(panel.code == code) & panel.rent.notna()].set_index("quarter").rent
    img, d = canvas(f"Live forecast: {name}", f"POST /predict  {{\"code\": \"{code}\"}}  ->  {pred.target}")
    vals = list(hist.values) + [r.forecast_eur, r.interval_low_eur, r.interval_high_eur]
    lo, hi = min(vals) * 0.96, max(vals) * 1.03
    left, right, top, bot = 110, W - 90, 170, 540
    n = len(hist) + 1
    X = lambda i: left + (right - left) * i / (n - 1)  # noqa: E731
    Y = lambda v: bot - (bot - top) * (v - lo) / (hi - lo)  # noqa: E731
    d.line([(X(i), Y(v)) for i, v in enumerate(hist.values)], fill=BLUE, width=4)
    d.line([(X(n - 1), Y(r.interval_high_eur)), (X(n - 1), Y(r.interval_low_eur))], fill=ORANGE, width=8)
    d.ellipse([X(n - 1) - 9, Y(r.forecast_eur) - 9, X(n - 1) + 9, Y(r.forecast_eur) + 9], fill=ORANGE)
    d.text((left, bot + 18), str(hist.index[0]), fill=GREY, font=font(18))
    d.text((right - 150, bot + 18), f"{hist.index[-1]} -> {pred.target}", fill=GREY, font=font(18))
    d.text((56, 600), f"{r.forecast_eur:,.0f} EUR/month   80% interval {r.interval_low_eur:,.0f} to "
           f"{r.interval_high_eur:,.0f}   ({r.contracts_last_quarter} contracts last quarter)",
           fill=WHITE, font=font(22))
    frames.append((img, 3600))

    img, d = canvas("What it cannot do")
    for i, t in enumerate([
        "No property features: a municipality average, not a flat's price",
        "A rent is published only with 10+ contracts: small towns are missing",
        "Gain is in small municipalities; large ones barely move",
        "Gradient boosting tied it; the simpler model won",
        "Selection rule tightened after the first run (documented)",
    ]):
        d.text((56, 150 + i * 78), "- " + t, fill=WHITE, font=font(24))
    d.text((56, 580), "Python, scikit-learn, DVC, MLflow, FastAPI, Docker", fill=GREY, font=font(20))
    frames.append((img, 3600))

    out = ROOT / "docs/demo.gif"
    frames[0][0].save(out, save_all=True, append_images=[f for f, _ in frames[1:]],
                      duration=[ms for _, ms in frames], loop=0, optimize=True)
    print(f"wrote {out} ({out.stat().st_size / 1000:.0f} kB)")


if __name__ == "__main__":
    main()
