# 28 - Forex, indices and gold: everything tested (not the trader)

*Written 2026-12-19. One map of every forex / NASDAQ / S&P / DAX / gold / silver study in the repo that is NOT about the
NASDAQ trader (his case is doc 23). Each line names the file that produced the number; the full entries are in doc 02
(the graveyard, newest last) and CLAUDE.md s10. Exness/MT5 is the venue; HistData and Databento supply history.*

---

## 1. The answer in one paragraph

Across currency pairs, gold, silver and the US/European indices, **no rule tested here makes money at retail cost**, with
three exceptions that are leads rather than strategies: **NASDAQ intraday "noise area" momentum** (the one candidate, built
as `forex_bot.py`, demo-only, not started), **buying NASDAQ's sharp down days** (in the final machine as the NASDAQ dip-buy),
and **12-month trend on commodities and indices** (only on a swap-free account). Short-horizon direction - seconds to an
hour - is a coin flip on every market tried, by rules, by models and by a neural chart reader (s224, s231). The spread is
small on indices and gold, so cost is not the only reason: the entries choose direction like a coin.

## 2. What stands (leads and candidates)

| idea | result | file | status |
|---|---|---|---|
| NASDAQ noise-area momentum (intraday, flat by the close) | +2.25 bp a day net, Sharpe ~0.74 at 1x; confirmed on CME NQ futures (corr 0.97); VXN-above-median days carry it | `backtest/fx_intraday_pub.py`, `noise_book.py`, `nq_noise.py` | **`forex_bot.py`** built, DEMO only, not started; ~+$20/yr expected on $300 |
| NASDAQ sharp-down-day buy (RSI(2) < 10, out above the 5-day average) | +0.95% a trade, 12/yr, 27 years both halves; weak on other indices | `backtest/ndx_capit.py`, `ndx_capit_check.py` | in the final machine (QQQ perp on paper) |
| 12-month trend, commodities + indices | +5.5%/yr at 10% vol 2004-26 both halves - only swap-free | `backtest/fx_tsmom.py` | not run; needs a swap-free account (doc 18) |
| NASDAQ core long + noise, swap-free | +32%/yr, fall 33% (mostly NASDAQ beta) | `backtest/ndx_swapfree.py` | depends on the real account's swap status (unconfirmed) |
| Gold NFP straddle at release | +11 bp a trade after measured tick slippage, holdout t 1.1 | `backtest/gold_news_ticks.py` | weak lead, forward ledger |
| NASDAQ before the Fed | +0.21% a statement (t 2.7) after the HistData clock fix | `backtest/forward_ledger.py` | forward ledger |
| FX big-figure stop cascade | real (+1 pip an hour, 19 years, ticks confirm), eaten by the Standard spread | `backtest/fx_round_levels.py`, `fx_round_breakout.py` | lead only at < ~0.8 pip all-in |

## 3. What is dead (by family)

- **Currency-pair rules**: 9 calendar/session effects, the Asian-range breakout (`fx_anomalies.py`, `fx_breakout.py`); month-end
  USD on Exness prices (`fx_t8_exness.py`); the dip-buy on FX/gold/silver (`fx_capit.py`); Tokyo gotobi fix flow
  (`fx_gotobi.py`); currency momentum/value, crosses, weekend gaps (`fx_daily_families.py`); ML lead-lag on 10 markets
  (`fx_ml_leadlag.py`).
- **Thirty years of FX drivers** (rates, 2-year yields, risk, commodities, CFTC positioning, data surprises, central-bank
  speeches, news tone): they explain same-period moves, predict none (`fx_drivers.py`, `fx_surprises.py`, `fx_rates2y.py`,
  `fx_tff.py`, `fx_surprises_1m.py`, `fx_speeches.py`, `fx_news_tone.py`).
- **NASDAQ / index scalping**: 1-minute to seconds on Exness ticks (`cfd_scalp.py`, `cfd_bigtarget.py`, `ustec_seconds.py`);
  last-hour momentum (`ndx_close_momo.py`); a 16-year ML scalper on NQ minutes with volume (`nq_scalp_ml.py`: IC 0.003-0.016
  vs 0.054 needed); market profile / auction theory (`nq_profile.py`, 0 of 9); the inside-bar 'mother and baby' rule
  (`inside_bar_break.py`, one NASDAQ lead); small-profit/no-stop scalping (`small_profit_scalp.py`, `know_when_not_to.py`);
  bursts are foreseeable in time, not direction (`ustec_burst_anatomy.py`); big-gap continuation (died after the clock fix).
- **Gold**: fading 2-hour stretches (`gold_fade_stretch.py`); news follow / range break (`gold_news_breakout.py`); leverage
  is a coin flip and the daily trend peaks at 3x (`inside_bar_break.py` notes).
- **Positioning / metals**: CFTC disaggregated on PL/PA/GC/SI/HG, 0 of 15 (`cot_metals.py`); gold roll vs open interest
  (`gold_roll.py`).
- **Cross-market next-swing scan (2026-12-19)**: NASDAQ, S&P, Dow, DAX, dollar index, gold all AUC ~0.50; Euro Stoxx and
  silver leans are quote-grid bounce (move smaller than spread); transfers to NASDAQ ~0.50 once honest
  (`cross_market_reveal.py`). A CNN on raw NASDAQ charts, 298k moments: AUC 0.50 (`chart_net.py`); calm trend
  continuation not readable (`trend_continue.py`).
- **Ideas from outside research (2026-12-19)**: today's-push follow/fade, up-vs-down push asymmetry, all-day 1-minute delta
  divergence, pre-release drift (Kurov et al.) - all ~50% (`scalper_ideas4.py`; report
  [`reports/NQ scalping and trader cloning.md`](../reports/NQ%20scalping%20and%20trader%20cloning.md)).
- **Prop-firm route**: a lottery under a time limit; only no-time-limit firms let an edge matter (`prop_pass.py`).

## 4. Data and traps specific to this area

- Forex daily bars come from **Exness** (`fx_capit.exness_csv`), never Yahoo (its FX bars are internally inconsistent).
- **HistData minute bars**: New York time with daylight saving, and an hour early in the US/EU gap weeks from 2019
  (`histdata_1m.dst_gap`). Check a minute source against a second vendor week by week.
- **Stop fills at news releases** must be priced on ticks (MT5 serves Exness ticks from 2026-01).
- Exness USTECm spread ~2.16 points: a symmetric +-7 race breaks even at ~65%.
- Second-level grids for 2026: `strategy_analysis/data/push_atlas/` (NASDAQ + 6 markets) and `push_atlas_metals/` (gold,
  silver) - git-ignored, rebuild with `backtest/push_atlas_build.py` / `cross_market_reveal.py --build` (MT5 open).

## 5. Where the detail is

Doc 18 (forex again), doc 02 (every entry, newest last), CLAUDE.md s10 session log, the dated logs in `logs/`.
