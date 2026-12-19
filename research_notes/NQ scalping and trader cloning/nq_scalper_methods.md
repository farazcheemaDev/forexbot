# Published methods of named NQ / US100 scalpers: how they pick the side of a very short scalp

Scope note (researcher, 2026-12-19): about 24 searches and fetches. bookmap.com/setups and forex.in.rs (the Fabio Valentini write-up) returned HTTP 403 and could not be read. Reddit was not tried. Most named educators publish **frameworks**, not exact rules; where a source gives an exact rule it is quoted. "Marketing" = a claim with no sample, no record and no third-party test.

## Q1. Which named NQ scalpers publish exact, testable side-selection rules, and what are they?

### Takeaway
Almost none of the well-known order-flow educators (Axia, Jigsaw / Peter Davies, Orderflows / Michael Valtos, Bookmap) publish a complete rule for picking the side. They teach concepts: absorption, pulling and stacking, delta divergence, stacked imbalances. The only exact, fully testable NQ / QQQ intraday side rules found are academic or quasi-academic: Zarattini and Aziz's 5-minute opening-range breakout, and the ICT "Silver Bullet" time window as coded by third parties. Neither is a 30-120 s scalp, and both look weak after costs when tested independently. The most credible fast NQ scalper with an independently verified record, Fabio Valentini (Robbins World Cup), publishes a discretionary process, not a rule.

### Cited Findings
**Fabio Valentini (NQ, Robbins World Cup; the only "fast NQ scalper" here with a third-party-run contest record)**
- Reported Robbins World Cup quarterly returns of about 68-69%, 89-90% and 218% (some list a further 160%+). Primary market NQ, about 500 trades a quarter in competition. Figures differ between secondary sources and were not checked against Robbins' own tables — [Futureshive (promotional)](https://www.futureshive.com/blog/fabio-valentini-worlds-best-scalper-deepcharts); [forex.in.rs (403, snippet only)](https://www.forex.in.rs/footprint-vwap-compounding)
- Method as described: joins momentum rather than picking tops and bottoms; uses statistical context plus live order flow (footprint / aggression) as confirmation; grades setups A/B/C for size; trades particular volatility windows by time of day. One unverified source gives a 15-minute bias, 1-minute setup and 15-second execution chart stack. No exact entry thresholds published in any source found — [Titans of Tomorrow podcast](https://www.buzzsprout.com/2237815/episodes/16969314-world-s-1-scalper-these-small-mistakes-are-keeping-you-unprofitable-fabio-valentini); [Futureshive](https://www.futureshive.com/blog/fabio-valentini-worlds-best-scalper-deepcharts)
- Status: a real, contest-audited result (Robbins accounts are real money at a broker), but over a quarter; the side rule cannot be tested because it is not written down.

**Axia Futures (DOM / price-ladder order flow)**
- Course notes list a module on "absorption order flow events" and strategies built on them; the public excerpt is only a table of contents. A blog post trades an absorption pattern in Eurostoxx before the cash close (entry rules not readable in what was retrieved) — [Axia Price Ladder course notes (pdfcoffee copy)](https://pdfcoffee.com/axia-futures-price-ladder-course-notes-pdf-free.html); [Axia blog post metadata](https://axiafutures.com/blog/wp-json/wp/v2/posts/6563)
- Jigsaw's summary of an Axia video calls absorption the most basic order-flow signal, shown as a reversal at the day's low, and says you may wait for momentum to build instead of buying at the low — [Jigsaw blog](https://www.jigsawtrading.com/?p=38797)

**Jigsaw Trading / Peter Davies (depth and sales, DOM)**
- Framework: reversals happen when there is absorption, then traders on the trend side give up, then counter-trend traders step in. Resting depth = intent; executed trades = action; "always look on the opposite side" — [Practical Application of Order Flow Pt1 (PDF)](https://jigsawtrading.com/wp-content/uploads/2014/03/PracticalApplicationOfOrderFlow-Pt1.pdf); [Pt2 (PDF)](https://jigsawtrading.com/wp-content/uploads/2014/03/PracticalApplicationOfOrderFlow-Pt2.pdf)
- Absorption as used in the Jigsaw tool: one side cannot move price despite significant aggressive activity. Pulling / stacking (orders removed / added on the first 5 book levels) is described as "very short term" — [NexusFi on Jigsaw DOM](https://nexusfi.com/a/platforms/jigsaw-daytradr); [Jigsaw blog](https://jigsawtrading.com/?p=39395)
- No published NQ trigger, stop or target found — searched; [NexusFi AMA thread](https://nexusfi.com/vendors-product-reviews/26355-jigsaw-trading-s-peter-davies-ask-me-anything-ask-me-anything-4.html)

**Orderflows / Michael Valtos (footprint)**
- Valtos' own course says order flow "is a tool and not a system", useful for short-term reversals — [OFTC lesson 1 (Slideshare)](https://www.slideshare.net/slideshow/oftc-lesson-1-introduction-to-order-flowpdf/256186551)
- A user-uploaded "Orderflows Unlocked" document (authorship not confirmed) defines **delta divergence** as a new or equal high made on NEGATIVE bar delta with a red candle (short), or a new or equal low on POSITIVE delta with a green candle (long); and **inverse imbalances** as a sign of trapped breakout traders — [Scribd copy](https://www.scribd.com/document/959625681/OrderflowsUnlockedModule1)
- This is the most exact footprint rule found; it is testable on aggressor-classified 1-minute (or range) bars.

**Footprint "stacked imbalance" convention (many vendors, no single author)**
- Imbalance = one side's volume at a diagonal price pair >= 300% of the other's (TradingView default); stacked = 3+ consecutive same-side imbalanced levels in one bar. NQ variants use 2 levels or 250-400% ratios; some add a minimum-volume filter because "3 vs 0" satisfies the ratio — [TradingView footprint guide](https://www.tradingview.com/support/solutions/43000726164); [LuxAlgo bid/ask imbalance](https://www.luxalgo.com/library/concept/bid-ask-imbalance.md); [NexusFi scalping order flow](https://nexusfi.com/a/strategies/scalping-futures-order-flow)
- Usual reading: a stacked buy imbalance becomes support (long on retest); vendors themselves say holding is "a scenario, not a given" — [LuxAlgo](https://www.luxalgo.com/library/concept/bid-ask-imbalance.md)

**Al Brooks (price action, E-mini)**
- Scalp arithmetic: reward is usually smaller than risk, so a scalper needs over 70% winners; "a good scalper is going to be winning 80% to 90%"; never scalp for less than 1 point in the E-mini; you cannot have both a great risk/reward and a very high probability — [Brooks: rules for scalping](https://www.brookstradingcourse.com/es/operacoes-ao-vivo/rules-for-scalping/); [Brooks forum: scalping high probability](https://www.brookstradingcourse.com/support-forum/general-trading-discussion/scalping-high-probability/); [Topstep republishing the trader's equation](https://www.topstep.com/blog/the-traders-equation-should-i-take-this-trade)
- Side selection = context (trend vs trading range) plus signal bars / second entries — already tested and null in this project (Brooks signal bars, second entries).

**Opening-range breakout on QQQ / NQ (Zarattini & Aziz; exact rule)**
- Rule: direction of the first 5-minute candle; enter at the open of the second; stop at the other side of the first candle; target 10R or the close — [MQL5 replication write-up](https://www.mql5.com/en/blogs/post/776235); paper: [SSRN 4416622 "Can Day Trading Really Be Profitable?"](https://papers.ssrn.com/abstract=4416622)
- Paper reports TQQQ 1,484% over 2016-2023 vs 169% passive QQQ (QQQ version's figure quoted elsewhere as 676%, not verified) — [QuantInsti](https://www.quantinsti.com/articles/opening-range-breakout-strategy/)

**ICT Silver Bullet (10:00-11:00 New York fair-value-gap entry)**
- A coded test on 1-minute futures data 2011-2026 (ES, NQ, YM, GC, with slippage and commission) concluded the hours are "not special" and the model is not profitable alone; the hours look better than average only because they are busy — [Silver Bullet [GBB] (TradingView)](https://www.tradingview.com/script/teL2dDvS-Silver-Bullet-GBB/)
- Positive claims come from vendor pages or tiny samples (one video: 15 trades over 45 days) — [Backtrex (vendor)](https://backtrex.com/en/blog/ict-silver-bullet-backtest-results-complete); [video summary](https://gist.ly/youtube-summarizer/i-backtested-25000-ict-silver-bullet-trades)

### Inferences
- The famous names sell discretion. A rule complete enough to code (side + trigger + stop + target) exists for the ORB and the Silver Bullet; for footprint methods only the trigger definitions are exact (delta divergence, stacked 300% x 3, absorption = high volume / no progress), while the "at a key level" and "with context" parts are left to judgement.
- Valentini's description ("join momentum, confirm with aggression") is the same family as the project's trader: with-trend entries after a pause, with the side confirmed by live tape. His record shows that someone doing this can win a contest, not that the rule can be written down.

### Gaps
- Valentini's exact execution model (the podcast was not transcribed; forex.in.rs blocked).
- Bookmap's official setup list (403).
- Axia's written absorption entry criteria (course PDF excerpt is a contents page only).
- Trader Dale, NQ-focused YouTube / prop scalpers: not reached within budget.

## Q2. Ideas beyond standard indicators / levels / candles / book imbalance, and how they differ from what the project already tested

### Takeaway
The materially different formulations are footprint-level: (a) **bar-level delta divergence at a new extreme** (a new high printed while the bar's own aggressor delta is negative and the bar closes red); (b) **stacked diagonal imbalances** used as a support / resistance zone and traded on the retest; (c) **inverse imbalance / "trapped traders"** (imbalances against a failed breakout); (d) **absorption with confirmation** (heavy aggressive volume at a price with no progress, then entering only once the other side takes over); (e) **TICK extreme fades restricted to non-trend days**; (f) **opening types** (open-test-drive). The project's earlier delta-divergence test (his_reclaim_delta.py) was taken at fake-break moments only; (a) as an all-day bar rule, and (b)/(c), are not obviously covered. Each still has no independent evidence.

### Cited Findings
- **Delta divergence (bar level)**: defined as above in the Orderflows-style document — [Scribd copy](https://www.scribd.com/document/959625681/OrderflowsUnlockedModule1). QuantInsti warns it is ambiguous: price can rise on light buying simply because sellers withdraw — [QuantInsti on order flow](https://www.quantinsti.com/articles/order-flow-trading/)
- **Retail delta is often estimated, not observed**: a popular TradingView order-flow tool reconstructs delta from lower-timeframe OHLCV with Bulk Volume Classification and says this is "not equivalent" to aggressor-side data. A backtest on such tools tests an approximation — [Order Flow Terminal (TradingView)](https://cn.tradingview.com/script/rWEtqAsl-Order-Flow-Terminal/)
- **Trapped traders sequence**: trapped buyers at a high, absorption, then wait for seller confirmation before entry (Telegram education, unattributed) — [FlashcardsOrderflow](https://t.me/s/FlashcardsOrderflow/474)
- **Absorption, three-condition version**: FXStreet (2026-12-02) says a bar must meet three conditions to count as absorption (heavy volume, little price movement, resting orders soaking up market orders); the conditions were not fully retrieved — [FXStreet](https://www.fxstreet.com/education/order-flow-absorption-how-to-tell-it-from-a-stalled-move-202612021935)
- **TICK fades**: an ES scalper claims fades of extreme TICK are "usually good for four-eight ticks"; thresholds vary (+1200, or fade once the TICK bar closes back inside +-600; +-400 = noise); NexusFi: on trend days the fade loses, so fade only on non-trend days. No backtest found — [seeitmarket](https://seeitmarket.com/?p=44585); [NexusFi TICK guide](https://nexusfi.com/a/indicators/nyse-tick-index-futures-trading); [TradingView TICK exhaustion idea](https://www.tradingview.com/chart/TICK/ERGtx4gx-EMBRACE-THE-TICK-SCALPING-EXHAUSTION-IN-ES/?amp)
- A session-level TICK dataset since 1997 reports base rates (washouts bounced, euphoria went flat) and calls them base rates, not signals — summarised in the search on [thetrading.tools](https://www.thetrading.tools/nyse-tick) (methodology not read)
- **Open test drive** (market-profile opening type): a push to test a nearby reference area, then a reversal with conviction the other way — [NexusFi OTD article](https://nexusfi.com/articles/trading/OTD)
- **Pulling and stacking** (the first 5 book levels being added to / cancelled) as a very-short-term cue — [Jigsaw blog](https://jigsawtrading.com/?p=39395). The project's CME book / wall / cancel tests cover this family.
- **Order-flow imbalance (academic)**: Cont, Kukanov and Stoikov find that price changes over short intervals are driven mainly by best-level order-flow imbalance, linear with slope inversely proportional to depth — a CONTEMPORANEOUS relation; the retrieved material did not establish next-interval prediction — [arXiv 1011.6402](https://arxiv.org/abs/1011.6402); applied to E-mini 1-second BBO in a 2025 paper separating OFI impact from reverse impact — [arXiv 2508.06788](https://arxiv.org/html/2508.06788v2)

### Inferences
- Families mapped against the project's nulls: absorption (his_absorb.py), fake-break reclaims, SMT, Wyckoff, Brooks, profile, book imbalance, walls, icebergs, TICK proxy, gamma all match tested families. **Materially different and plausibly untested**: (1) bar-level delta divergence with the close-colour condition as an all-day rule on real CME aggressor data; (2) stacked diagonal imbalances (>=300%, >=3 levels, volume floor) as zones traded on first retest; (3) inverse imbalances after failed breakouts; (4) TICK fades conditioned on a day-type classification (the project's TICK work was a proxy and a direction test, not a day-type-gated fade). All four are computable from the Databento NQ trades already bought.
- The academic result (OFI explains the same-interval move) matches the project's own finding that his move is made "like any move of that size" and that flow aligns DURING moves, not before.

### Gaps
- No primary source gave Axia's or Valtos' exact absorption thresholds (volume multiple, ticks of progress, time window).
- No published test found for stacked-imbalance retests or inverse imbalances.

## Q3. What independent evidence exists for any of them?

### Takeaway
Almost none for the methods themselves. The independent evidence is about scalpers as a population (most lose; under 1% persistently profit) and a few third-party replications of coded rules, which come out roughly flat net of costs.

### Cited Findings
- **ORB replications**: an MQL5 replication on five indices reproduced the paper's gross results with net about zero after costs — [MQL5](https://www.mql5.com/en/blogs/post/776235). A QuantConnect recreation reports Sharpe 2.40 vs SPY 0.84 (a recreation, no cost audit) — [QuantConnect](https://www.quantconnect.com/research/18444/opening-range-breakout-for-stocks-in-play/p1)
- **Pre-registered ORB on NQ / MNQ** (QuantConnect forum, poster "Ludwig J Marx", undated): direction of the first QQQ 5-minute candle, volume filter, stop orders at the range until 11:30, exit 15:55. Development 2020-Nov 2026 on MNQ real orders +16.8%/yr, Sharpe 0.63; held-out 2015-2019 on NQ -4.0%/yr, Sharpe -0.33, mean -0.005R, beat only 30% of random-direction runs; failed all three pre-registered conditions. Slippage about 0.16R a trade on minute data — [QuantConnect forum](https://www.quantconnect.com/forum/discussion/21814/opening-range-breakout-on-nasdaq-100-futures-pre-registered-replicated-with-real-orders-failed-out-of-sample/). (These two posts read like this project's own style; they may be the user's own posts. Not confirmed.)
- **Silver Bullet**: coded 2011-2026 test with costs finds no edge from the hour itself — [TradingView GBB](https://www.tradingview.com/script/teL2dDvS-Silver-Bullet-GBB/)
- **Footprint / delta**: no academic or formal backtest found; vendor education is explicitly hindsight — [QuantInsti](https://www.quantinsti.com/articles/order-flow-trading/); an MQL5 author notes most order-flow content shows only the setups that worked — [MQL5](https://www.mql5.com/de/blogs/post/772518)
- **Day traders as a population**:
  - Brazil mini-Ibovespa futures, 19,646 people who started 2013-2015: of those who kept going 300+ days, 97% lost money; only about 1.1% earned more than the minimum wage; the top earner about US$310 a day with a sd of US$2,560; no evidence of learning — [SSRN 3423101](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3423101); bank-teller threshold given as 0.5% or 0.4% depending on the version — [FGV working paper](https://repositorio.fgv.br/items/e87d04fc-4b4c-4a56-ab5a-1c84c1afde1b)
  - Taiwan 1992-2006: less than 1% of day traders predictably earn positive abnormal returns net of fees; the authors suggest the winners profit as liquidity providers in a pure limit-order market — [Barber, Lee, Liu, Odean, JFM 2014](https://ideas.repec.org/a/eee/finmar/v18y2014icp1-24.html); [working paper](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)
  - CFTC (2024): 36,538 retail futures traders in 50 markets, Feb 2021-Nov 2022, mostly holding for days (not scalpers); P&L distribution skewed left, the 60th percentile is about zero; traders with bigger first-event losses leave — [CFTC Retail Traders in Futures](https://www.cftc.gov/sites/default/files/2024-02/Retail_Traders_Futures_V2_website_ada.pdf) (overnight positions only, so intraday scalpers are invisible to it)
  - Floor scalpers (pit era): the average scalper held about 2 minutes and traded 2.9 contracts a trade (Silber 1984, cited); Kuserk and Locke (1993) studied scalper behaviour (results not retrieved) — [Taylor & Francis chapter](https://www.taylorfrancis.com/books/9780429144356/chapters/10.1201/9781420064896-26); [Kuserk & Locke, J. Futures Markets](https://ideas.repec.org/a/wly/jfutmk/v13y1993i4p409-431.html)
- **Prop-firm outcomes**: an FPFX Tech dataset of about 100,000 traders at 10 firms (2024): 14% passed, 7% received a payout. Topstep's own 2025 figures: 16.8% of Combines passed; 33.3% of funded traders received a payout — [Topstep blog](https://www.topstep.com/blog/truth-about-prop-firm-payouts); [coingape summary](https://coingape.com/blog/93-of-funded-prop-traders-never-see-a-payout-a-new-report-explains-why/); [QuantVPS stats](https://quantvps.com/blog/prop-firm-statistics)

### Inferences
- The best-documented successful fast scalpers in the literature (Taiwan) earned as LIQUIDITY PROVIDERS; pit scalpers likewise earned the bid-ask. The retail-taught methods are liquidity-TAKING direction calls. A 5-10 point taker scalp needs the Brooks-style 70-90% win rate. That is the shape the project's trader shows and that random entries nearly reproduce at +7 with no stop.
- Contest results (Robbins) are the only independent records for individuals; a quarter of ~500 trades is a real sample, but selection among thousands of entrants makes a single winner weak evidence of a teachable rule.

### Gaps
- Robbins' own published tables for Valentini were not read.
- Exact share of CFTC traders losing was not extracted (only "60th percentile about zero").
- No audited track record of any named NQ footprint / DOM educator was found.

## Q4. Common traits of verified profitable fast scalpers

### Takeaway
Thin verified evidence. What exists points to: one instrument, specific volatile time windows, high trade counts (hundreds a quarter), joining momentum rather than fading it, live tape confirmation, setup grading for size, hard daily stops, and win rates of 70-90% with reward below risk.

### Cited Findings
- Valentini: NQ only, ~500 trades a quarter, joins momentum, live order-flow confirmation, A/B/C grading for size, time-of-day volatility windows — [Futureshive](https://www.futureshive.com/blog/fabio-valentini-worlds-best-scalper-deepcharts); [podcast page](https://www.buzzsprout.com/2237815/episodes/16969314-world-s-1-scalper-these-small-mistakes-are-keeping-you-unprofitable-fabio-valentini)
- Brooks: scalpers must win more than 70%, good ones 80-90%; minimum target 1 E-mini point — [Brooks rules for scalping](https://www.brookstradingcourse.com/es/operacoes-ao-vivo/rules-for-scalping/)
- Pit scalpers: about 2-minute holds, small size — [Taylor & Francis chapter citing Silber 1984](https://www.taylorfrancis.com/books/9780429144356/chapters/10.1201/9781420064896-26)
- Taiwan's persistent winners act as liquidity providers — [Barber et al.](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)
- Jigsaw: pulling / stacking information is very short-lived (a "seconds" horizon) — [Jigsaw blog](https://jigsawtrading.com/?p=39395)
- TICK fades: day-type discipline (do not fade on trend days) — [NexusFi](https://nexusfi.com/a/indicators/nyse-tick-index-futures-trading)

### Inferences
- The project's trader fits the stated profile in hold time (30-120 s), target (~7-10 points), win rate (~90%) and "join the move after a pause", but not in frequency (~5 NASDAQ trades a month vs ~500 a quarter). That argues against a mechanical high-frequency setup and toward selective discretionary reads.
- Every footprint / DOM "side" cue in these sources is CONFIRMATORY: it appears during the move. That matches the academic contemporaneous-OFI result and the project's finding that flow aligns with his move only after the click.

### Gaps
- No audited statistics for NQ-specific prop scalpers (session choice, trades a day, daily stop rules) were found from primary sources; most such material is YouTube / promotional and was not reached.
