# 29 - Crypto: the bots, the books and the research, in one map

*Written 2026-12-19. A map, not a replacement: what runs is in [STATUS](STATUS.md) (verified there), every kill is in
doc 02, the rules are in CLAUDE.md. Venue Bitget (paper / demo), data Binance (all 864 USDT perps incl. 339 dead).*

---

## 1. The answer in one paragraph

The crypto work produced one real machine on paper - a trend book plus market-neutral, a bear sleeve, crash bids, carry,
capitulation buys, news shorts and a NASDAQ dip-buy - whose backtest is a **bull-market amplifier** (the return is a few
explosive alt months). Its live paper record from 2026-10-09 fell below every matched backtest window and hit the
**day-45 KILL line on 2026-11-23** (doc 22 s3b): no real money for it. The code reproduces the backtest's rules
(`live_check.py`); the backtest's *promise* was the problem (convexity, mined holdout, hindsight coin list). Several
smaller books are being judged forward: the **event account**, the **crowd book**, **RSI-80 momentum**, the crash bids.

## 2. What runs (paper only; ALLOW_REAL = False everywhere)

See [STATUS](STATUS.md) for code identity and the latest numbers. In short (VM, 2026-12-19 reading):

| book | started | reading | line |
|---|---|---|---|
| final machine, main account | 2026-10-09 | $229.67 | day-45 KILL read 2026-11-23 |
| final machine, fresh account | 2026-10-17 | $259.56 | - |
| crowd book (`news/crowd_paper.py`) | 2026-10-23 | $367.84 (+22.6%) | kill check 2027-01-25, verdict 2027-04-09 |
| RSI-80 momentum (`rsi80_paper.py`) | 2026-11-08 | $307.26, 27 trades, +0.107R | kill check 2027-01-31, verdict 2027-04-09 |
| event account (`event_bot.py`) | 2026-11-26 | $279.24 | kill 2027-02-24 under $276.6, verdict 2027-05-25 |
| Analyst desk (`analyst.py`) | 2026-10-26 | $305.44 | review at 100 calls; its replay says it loses |
| crash bids (`wick_paper.py`) | 2026-09 | +0.2..+0.4% a fill (claim +0.8) | 60+ Bitget fills |

## 3. The research, by family (docs)

| family | doc | one line |
|---|---|---|
| the strategy and the machine | 01, 14, 17, 20, 26 | trend book (Bollinger break, 12 coins, 3 sleeves), the tight exit and 7 units, the mix, the product |
| market-neutral | 10 | cross-sectional momentum; the rebalance-day wipe-out and its +50% short exit |
| bear markets | 13 | breadth in bears - the bear sleeve (replicated on 2018) |
| crash bids | 15, 16 | buy 10% under in crashes, capped at 10 fills an hour, no bids on bear days |
| BTC timing | 12 | 14 signals; the bot's 1000h gate is the best |
| money-machine search | 11 | funding, delistings, grids, HLP, CME gaps - none is a machine |
| sentiment | 25 | crowd positioning is a lead (the crowd book); chatter dead |
| graveyard + audit | 02, 21 | every kill, its backing rated, thin ones re-tested |
| decision rule | 22 | when real money may go in; code freeze to 2027-04-09; research stop 2026-12-31 |
| order flow / DOGE book | 27 | the order-book study (parked); one-tick signal, maker fills lose |
| small accounts / lotteries | 07 | go-for-broke odds; decided by the start year |
| Polymarket | 08 | four artifacts; weather and favourites killed |

## 4. What the crash post-mortems taught (Nov 2026)

- The account was **not a market bet** (net short crypto, beta ~0); it lost on coin selection in MN and the daily book
  (`crash_lessons.py`).
- The carry book switches itself off below ~$240 (Bitget's $5 minimum) - capital floors per book (the
  2026-11-19 audit in CLAUDE.md s10; `carry_names.py`, `book_drop_check.py`).
- The dashboard numbers were audited to the cent; no display or code fault (2026-11-19, 2026-11-26).

## 5. Traps that cost real time here

CLAUDE.md s3 is the full table: `~` on object booleans, intrabar look-ahead, selecting on the future, compounding in entry
order, bar labels read as entry times, unfunded backtests, equity-scaled sizing, slots freed at the label, weekly books on
one weekday, archive holes read as halts, day-vote means read as money.
