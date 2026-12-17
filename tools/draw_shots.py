"""Draws shots/*.png (1280x800) with matplotlib from the tables in site/data.

These are pictures of the same numbers the app shows, not browser screenshots (the build machine
had no browser). Each picture says so in its bottom line. tools/take_shots.py makes real browser
screenshots on a computer with Playwright.
"""
import json
import pathlib

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "site" / "data"
OUT = ROOT / "shots"
NOTE = "Drawn with matplotlib from site/data (the tables the app reads). Not a browser screenshot."
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
COLORS = {"New York": "#2a6fdb", "Seattle": "#2fa37c"}


def fig():
    f = plt.figure(figsize=(12.8, 8.0), dpi=100)
    f.text(0.01, 0.01, NOTE, fontsize=10, color="#666666")
    return f


def winters():
    w = pd.read_csv(DATA / "winter_summary.csv")
    w = w[w.FULL_WINTER == 1]
    s = json.loads((DATA / "summary.json").read_text(encoding="utf-8"))
    f = fig()
    f.suptitle("Snow Day: snow days per winter (December to February)", fontsize=20, x=0.03, ha="left")
    ax = f.add_axes([0.07, 0.12, 0.6, 0.72])
    labels = [f"{y}-{str(y + 1)[-2:]}" for y in sorted(w.WINTER_START.unique())]
    for i, city in enumerate(["New York", "Seattle"]):
        vals = w[w.LOCATION == city].sort_values("WINTER_START").SNOW_DAYS.tolist()
        xs = [x + (i - 0.5) * 0.38 for x in range(len(vals))]
        ax.bar(xs, vals, width=0.36, label=city, color=COLORS[city])
        for x, v in zip(xs, vals):
            ax.text(x, v + 0.3, str(v), ha="center", fontsize=12)
    ax.set_xticks(range(len(labels)), labels, fontsize=13)
    ax.set_ylabel("snow days", fontsize=13)
    ax.legend(fontsize=13)
    ax.spines[["top", "right"]].set_visible(False)
    y = 0.80
    for city in ["New York", "Seattle"]:
        lf = s["longest_freeze"][city]
        f.text(0.71, y, city, fontsize=16, weight="bold", color=COLORS[city])
        f.text(0.71, y - 0.045, f"{s['snow_days'][city]} snow days, {s['frost_days'][city]} frost days", fontsize=13)
        f.text(0.71, y - 0.085, f"longest frost run {lf['days']} days", fontsize=13)
        f.text(0.71, y - 0.12, f"{lf['start']} to {lf['end']}", fontsize=12, color="#555555")
        y -= 0.25
    f.savefig(OUT / "1-winters.png")


def months():
    m = pd.read_csv(DATA / "monthly_summary.csv")
    f = fig()
    f.suptitle("Snow Day: snow days by month", fontsize=20, x=0.03, ha="left")
    for i, city in enumerate(["New York", "Seattle"]):
        g = m[m.LOCATION == city].pivot(index="YEAR", columns="MONTH", values="SNOW_DAYS").fillna(0).astype(int)
        ax = f.add_axes([0.07, 0.52 - i * 0.40, 0.88, 0.32])
        ax.imshow(g.values, cmap="Blues", aspect="auto", vmin=0, vmax=12)
        for (r, c), v in pd.DataFrame(g.values).stack().items():
            ax.text(c, r, str(v), ha="center", va="center", fontsize=12, color="white" if v > 6 else "black")
        ax.set_xticks(range(12), MONTHS)
        ax.set_yticks(range(len(g.index)), g.index)
        ax.set_title(city, loc="left", fontsize=15, color=COLORS[city])
    f.savefig(OUT / "2-months.png")


def rule():
    ev = pd.read_csv(DATA / "snow_rule_eval.csv")
    s = json.loads((DATA / "summary.json").read_text(encoding="utf-8"))["snow_rule"]
    tr = ev[ev.split.str.startswith("train")]
    f = fig()
    f.suptitle("Snow Day: one-line snow rule, picked on 2012-2014, scored on 2015", fontsize=20, x=0.03, ha="left")
    ax = f.add_axes([0.07, 0.14, 0.55, 0.7])
    for col, c in [("precision", "#2a6fdb"), ("recall", "#2fa37c"), ("f1", "#d9822b")]:
        ax.plot(tr.threshold_c, tr[col], marker="o", label=col, color=c, linewidth=2)
    ax.axvline(s["picked_threshold_c"], color="#999999", linestyle="--")
    ax.set_xlabel("rule: snow if something falls and the daily high is at or below T (C)", fontsize=12)
    ax.set_ylim(0, 1.05)
    ax.legend(fontsize=13)
    ax.spines[["top", "right"]].set_visible(False)
    f.text(0.66, 0.74, f"T picked on 2012-2014: {s['picked_threshold_c']:g} C", fontsize=15, weight="bold")
    f.text(0.66, 0.66, f"On {s['test_year']}, a year it never saw:", fontsize=14)
    f.text(0.66, 0.60, f"found {s['test_tp']} of {s['test_tp'] + s['test_fn']} snow days", fontsize=14)
    f.text(0.66, 0.55, f"{s['test_fp']} false alarms", fontsize=14)
    f.text(0.66, 0.50, f"precision {s['test_precision']:.2f}, recall {s['test_recall']:.2f}", fontsize=14)
    f.savefig(OUT / "3-snow-rule.png")


def chance():
    sc = pd.read_csv(DATA / "snow_chance.csv")
    f = fig()
    f.suptitle("Snow Day: share of days that were snow days (2012-2014, both cities)", fontsize=20, x=0.03, ha="left")
    ax = f.add_axes([0.07, 0.16, 0.88, 0.68])
    bands = sorted(sc.TMAX_BAND.unique())
    for i, wet in enumerate([1, 0]):
        part = sc[sc.IS_WET == wet].set_index("TMAX_BAND").reindex(bands)
        xs = [x + (i - 0.5) * 0.38 for x in range(len(bands))]
        ax.bar(xs, part.SNOW_SHARE * 100, width=0.36, label="something falls" if wet else "dry day",
               color="#2a6fdb" if wet else "#b8c4d6")
        for x, (share, n) in zip(xs, zip(part.SNOW_SHARE, part.DAYS)):
            ax.text(x, share * 100 + 1.5, f"{share * 100:.0f}%\n({int(n)} d)", ha="center", fontsize=10)
    ax.set_xticks(range(len(bands)), [b[3:] + " C" for b in bands], fontsize=12)
    ax.set_xlabel("daily high", fontsize=13)
    ax.set_ylabel("snow days, %", fontsize=13)
    ax.set_ylim(0, 115)
    ax.legend(fontsize=13)
    ax.spines[["top", "right"]].set_visible(False)
    f.savefig(OUT / "4-snow-chance.png")


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    for fn in [winters, months, rule, chance]:
        fn()
    print("wrote", sorted(p.name for p in OUT.glob("*.png")))
