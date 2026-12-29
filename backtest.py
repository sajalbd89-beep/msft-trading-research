"""Test simple trend rules on daily Microsoft (MSFT) closing prices.

Usage:
    python backtest.py data/msft.csv

The CSV is the "MAX" download from Nasdaq's MSFT historical quotes page.
Tables and charts are written to results/.
"""
import argparse
from math import sqrt
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

TRADING_DAYS = 252
WARMUP = 200          # days needed before the 200-day average exists
COST = 0.0005         # 0.05% each time the strategy buys or sells
PAYOUTS = (0.76, 0.86)  # payouts seen in the demo app
INK, MUTED, GRID = "#191919", "#666666", "#e6e6e6"
BLUE, ORANGE, AQUA, YELLOW = "#257de0", "#f47230", "#00b894", "#f2a600"


def load_prices(path):
    """Return closing prices, oldest first, indexed by date."""
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip()
    close = pd.to_numeric(df["Close/Last"].astype(str).str.replace(r"[$,]", "", regex=True))
    close.index = pd.to_datetime(df["Date"], format="%m/%d/%Y")
    close = close.sort_index().rename("close")
    if close.isna().any() or close.index.duplicated().any():
        raise ValueError("The CSV has missing prices or repeated dates")
    return close


def signals(close):
    """+1 = expect up, -1 = expect down, 0 = no view. Uses only data up to that day."""
    return {
        "Always up": pd.Series(1.0, index=close.index),
        "Opposite of last day": -np.sign(close.diff()).fillna(0),
        "Follow last day": np.sign(close.diff()).fillna(0),
        "Follow 5-day trend": np.sign(close.diff(5)).fillna(0),
        "Follow 20-day trend": np.sign(close.diff(20)).fillna(0),
        "Above 50-day average": np.sign(close - close.rolling(50).mean()).fillna(0),
        "Above 200-day average": np.sign(close - close.rolling(200).mean()).fillna(0),
    }


def break_even(payout):
    """Win rate at which a fixed-payout bet neither gains nor loses."""
    return 1 / (1 + payout)


def next_day_bets(close, signal):
    """Wins and total bets when the signal is used to guess the next close."""
    outcome = signal * np.sign(close.shift(-1) - close)
    wins, losses = int((outcome > 0).sum()), int((outcome < 0).sum())
    return wins, wins + losses


def wilson(wins, n, z=1.96):
    """95% confidence interval for a win rate."""
    p, d = wins / n, 1 + z * z / n
    mid = (p + z * z / (2 * n)) / d
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return mid - half, mid + half


def strategy_returns(close, signal, cost=COST):
    """Own the share when yesterday's signal was up, otherwise hold cash (0%)."""
    position = (signal > 0).astype(float).shift(1).fillna(0)
    return position * close.pct_change().fillna(0) - position.diff().abs().fillna(0) * cost


def summarise(returns, start=1000):
    equity = start * (1 + returns).cumprod()
    peak = equity.cummax().clip(lower=start)
    return {
        "final_value": round(equity.iloc[-1], 0),
        "yearly_return_%": round(100 * ((equity.iloc[-1] / start) ** (TRADING_DAYS / len(returns)) - 1), 2),
        "largest_fall_%": round(100 * (equity / peak - 1).min(), 1),
    }


def bet_table(close):
    rows = []
    for name, sig in signals(close).items():
        wins, n = next_day_bets(close, sig)
        lo, hi = wilson(wins, n)
        row = {"rule": name, "bets": n, "win_%": 100 * wins / n, "ci_low_%": 100 * lo, "ci_high_%": 100 * hi}
        for p in PAYOUTS:
            row[f"result_per_$10_at_{p:.0%}"] = 10 * (wins / n * p - (1 - wins / n))
        rows.append(row)
    return pd.DataFrame(rows).round(2)


def strategy_table(close):
    buy_hold = close.pct_change().fillna(0)
    runs = {"Buy and hold": buy_hold}
    runs |= {k: strategy_returns(close, s) for k, s in signals(close).items()
             if k.startswith(("Follow", "Above"))}
    runs = {k: r.iloc[WARMUP:] for k, r in runs.items()}
    half = len(close) // 2 - WARMUP
    rows = []
    for name, r in runs.items():
        for period, part in (("all", r), ("first half", r.iloc[:half]), ("second half", r.iloc[half:])):
            rows.append({"strategy": name, "period": period, **summarise(part)})
    return pd.DataFrame(rows), runs


def holding_table(close):
    rows = []
    for label, n in (("1 day", 1), ("1 week", 5), ("1 month", 21), ("3 months", 63), ("6 months", 126), ("1 year", 252)):
        r = (close.shift(-n) / close - 1).dropna()
        rows.append({"held": label, "gained_%": 100 * (r > 0).mean(), "median_%": 100 * r.median(), "worst_%": 100 * r.min()})
    return pd.DataFrame(rows).round(1)


def _axes(title, subtitle, height=4.4):
    fig, ax = plt.subplots(figsize=(8.6, height), dpi=160)
    fig.text(0.02, 0.96, title, fontsize=13, weight="bold", color=INK, va="top")
    fig.text(0.02, 0.895, subtitle, fontsize=9.5, color=MUTED, va="top")
    ax.spines[["top", "right", "left"]].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=MUTED, length=0, labelsize=9)
    ax.set_axisbelow(True)
    return fig, ax


def chart_bets(table, out):
    t = table.sort_values("win_%").reset_index(drop=True)
    fig, ax = _axes("No rule reached the break-even win rate",
                    "Win rate when guessing MSFT's next close, with 95% confidence interval", 4.8)
    ax.hlines(t.index, t["ci_low_%"], t["ci_high_%"], color=BLUE, lw=2)
    ax.plot(t["win_%"], t.index, "o", color=BLUE, ms=9, mec="white", mew=2)
    for i, v in enumerate(t["win_%"]):
        ax.text(v, i + 0.2, f"{v:.1f}%", ha="center", va="bottom", fontsize=9, color=INK,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 1})
    for x, text in ((50, "Coin toss\n50%"), (100 * break_even(.86), "Break-even at\n86% payout"),
                    (100 * break_even(.76), "Break-even at\n76% payout")):
        ax.axvline(x, color=MUTED, lw=1, ls=(0, (4, 3)), zorder=0)
        ax.text(x, len(t) - 0.25, text, ha="center", va="bottom", fontsize=8.5, color=MUTED)
    ax.set_yticks(t.index, t["rule"], color=INK)
    ax.set_xlim(45.5, 58.5)
    ax.set_ylim(-0.5, len(t) - 0.3)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    fig.subplots_adjust(left=0.23, right=0.97, top=0.76, bottom=0.08)
    fig.savefig(out)
    plt.close(fig)


def chart_growth(runs, out):
    fig, ax = _axes("Holding the share beat every trend rule",
                    "Value of $1,000, log scale. Prices only, no dividends; 0.05% cost per trade", 4.8)
    for name, color in (("Buy and hold", BLUE), ("Above 200-day average", ORANGE),
                        ("Follow 20-day trend", AQUA), ("Follow last day", YELLOW)):
        eq = 1000 * (1 + runs[name]).cumprod()
        ax.plot(eq.index, eq, color=color, lw=2, solid_capstyle="round")
        ax.plot(eq.index[-1], eq.iloc[-1], "o", color=color, ms=7, mec="white", mew=1.5)
        ax.annotate(f"{name}\n${eq.iloc[-1]:,.0f}", (eq.index[-1], eq.iloc[-1]), xytext=(9, 0),
                    textcoords="offset points", va="center", fontsize=9, color=INK)
    ax.set_yscale("log")
    ax.set_yticks([500, 1000, 2000, 4000, 8000], ["$500", "$1,000", "$2,000", "$4,000", "$8,000"])
    ax.minorticks_off()
    ax.grid(axis="y", color=GRID, lw=0.8)
    fig.subplots_adjust(left=0.08, right=0.79, top=0.82, bottom=0.08)
    fig.savefig(out)
    plt.close(fig)


def chart_holding(table, out):
    fig, ax = _axes("The longer MSFT was held, the more often it gained",
                    "Share of all start dates with a gain. Overlapping periods, one winning stock")
    bars = ax.bar(table["held"], table["gained_%"], width=0.5, color=BLUE)
    ax.bar_label(bars, [f"{v:.0f}%" for v in table["gained_%"]], padding=4, fontsize=10, color=INK)
    ax.set_ylim(0, 100)
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.grid(axis="y", color=GRID, lw=0.8)
    fig.subplots_adjust(left=0.08, right=0.97, top=0.82, bottom=0.09)
    fig.savefig(out)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("csv")
    ap.add_argument("--out", default="results")
    args = ap.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    close = load_prices(args.csv)
    print(f"{len(close)} trading days, {close.index[0].date()} to {close.index[-1].date()}, "
          f"${close.iloc[0]:.2f} to ${close.iloc[-1]:.2f}\n")
    bets, held = bet_table(close), holding_table(close)
    strategies, runs = strategy_table(close)
    for name, table in (("next_day_bets", bets), ("strategies", strategies), ("holding_periods", held)):
        table.to_csv(out / f"{name}.csv", index=False)
        print(table.to_string(index=False), "\n")
    chart_bets(bets, out / "next_day_bets.png")
    chart_growth(runs, out / "growth.png")
    chart_holding(held, out / "holding_periods.png")


if __name__ == "__main__":
    main()
