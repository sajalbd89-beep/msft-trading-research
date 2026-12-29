# Can simple trend rules beat the market?

I tested simple trend rules on Microsoft (MSFT) in two ways: 80 short trades followed live on a demo trading app, and a backtest on 10 years of daily prices.

**Result: no rule reached break-even on short-term up/down bets, and buying and holding the share beat every trend rule.**

![Win rates](results/next_day_bets.png)

## 1. Guessing tomorrow's direction

A fixed-payout bet pays less than it risks. If a $10 bet pays $7.60 when it wins and loses $10 when it doesn't, you need to win `1 / (1 + 0.76)` = **56.8%** of the time to break even.

| Rule | Win rate | Average result per $10 at 76% payout |
|---|---|---|
| Always up | 53.6% | -$0.56 |
| Above 200-day average | 53.3% | -$0.61 |
| Opposite of last day | 51.9% | -$0.87 |
| Above 50-day average | 50.3% | -$1.15 |
| Follow 5-day trend | 49.8% | -$1.23 |
| Follow 20-day trend | 49.8% | -$1.23 |
| Follow last day | 48.1% | -$1.53 |

At an 86% payout, break-even falls to 53.8%. "Always up" gets close, but still loses slightly on average.

## 2. Owning the share

![Growth of $1,000](results/growth.png)

Value of $1,000 from October 2017 to December 2026:

| Strategy | Final value | Largest fall |
|---|---|---|
| Buy and hold | $5,984 | -38% |
| Above 200-day average | $2,896 | -41% |
| Above 50-day average | $1,578 | -35% |
| Follow 20-day trend | $1,493 | -33% |
| Follow 5-day trend | $1,378 | -34% |
| Follow last day | $516 | -63% |

Most of the gain came early. In the second half (December 2021 to December 2026), holding turned $1,000 into only $1,386.

![Holding periods](results/holding_periods.png)

## 3. Live demo test

On 29 December 2026 I followed 80 trades of 30 seconds or 1 minute with virtual money. The first 7 were placed on a demo account and the other 73 were tracked on paper from on-screen prices.

**38 wins, 42 losses, -$140.70 on $10 trades.** On EUR/USD, a trend rule and its exact opposite both won 5 of 10 trades, and both lost $7. The payout caused the loss, not the direction.

The results of each batch are in [`data/live_test_summary.csv`](data/live_test_summary.csv).

## Run it yourself

1. Open [Nasdaq's MSFT historical quotes](https://www.nasdaq.com/market-activity/stocks/msft/historical), choose **MAX** and download the CSV.
2. Save it as `data/msft.csv`. The price data is not included in this repository.
3. Run:

```bash
pip install -r requirements.txt
python backtest.py data/msft.csv
python -m pytest
```

Newer data will give slightly different numbers.

## Method

- A signal uses only prices known at that day's close. The position starts the next day.
- Trend strategies hold the share or cash. They never bet on a fall, and cash earns nothing.
- Each buy or sell costs 0.05%.
- Days when the price didn't change are left out of the win rate.

## Limits

- MSFT is one stock, and one of the big winners of this period. Other stocks may give very different results.
- Dividends and taxes are not included, so buy and hold is slightly understated before tax.
- The holding periods overlap, so they are not independent tests.
- 80 live trades are too few to prove or rule out a small edge.
- The daily backtest does not test 1-minute rules. The live test used the app's own prices.

This is a study project, not financial advice. The code and analysis were made with help from Claude.
