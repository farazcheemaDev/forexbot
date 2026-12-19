# Short-horizon (seconds to ~5 min) direction predictability in index futures, and expert intuition in trading

Scope note: web research done 2026-12-19 (16 tool calls). Where a figure comes from a search-engine summary rather than the paper's own text, it says so. This repository's own measurements (D:\forexbot\backtest\...) are cited as local sources: they are the only results here measured on NQ itself with retail CFD costs.

## Q1. What is the best documented hit rate for predicting the next ~60-90 s direction of NQ/ES from public data, and with what signals?

### Takeaway
No published study found gives a hit rate for the next 60-90 s of NQ/ES that clears a ~1 bp retail cost. The signals that do predict (order-flow imbalance, queue imbalance, microprice, trade-sign memory) work mainly over the next one or two price changes, and their predictive part is worth about a tick. At the minute scale the best documented index-level effect (intraday momentum) is a half-hour effect with an R2 of 1-2%. The repo's own NQ tests agree: within-window AUC 0.52, rank IC 0.003-0.016 against the 0.054 a CFD spread needs.

### Cited Findings
**Order-flow imbalance (OFI), mostly contemporaneous**
- Cont, Kukanov and Stoikov (J. Financial Econometrics 2014, 12(1):47-88; 50 US stocks, NYSE TAQ): over short intervals, price changes are mainly driven by order-flow imbalance at the best bid/ask. The relation is linear, with a slope inversely proportional to depth — [arXiv 1011.6402](https://arxiv.org/abs/1011.6402); [IDEAS](https://ideas.repec.org/a/oup/jfinec/v12y2013i1p47-88.html)
- That regression explains the *contemporaneous* mid-price change, with a mean R2 of about 65% (as reported secondhand by Xu, Gould and Howison 2019; not checked against CKS's own tables). It explains the move as it happens and does not forecast the next one — [Xu-Gould-Howison arXiv 1907.06230](https://arxiv.org/abs/1907.06230)
- Multi-level OFI: out-of-sample goodness of fit improves with each extra book level included (Xu-Gould-Howison). Cont, Cucuringu and Zhang (2021) also find added explanatory power from deeper levels. Both papers are about price impact, not direction forecasts at a fixed horizon — [arXiv 1907.06230](https://arxiv.org/abs/1907.06230); [CKS search summary](https://ar5iv.labs.arxiv.org/html/1011.6402)
- S&P 500 E-mini specifically (Takahashi, arXiv 2508.06788, 1-second data in 15-minute windows, structural VAR): price and flow impacts are significant at one second, and shocks "dissipate almost entirely within a second". Around macro news, price impact rises and flow impact falls. The paper reports no forecasting R2 or hit rate — [arXiv 2508.06788](https://arxiv.org/abs/2508.06788)

**Queue imbalance and microprice: the next tick, not the next minute**
- Gould and Bonart (arXiv 1512.03492; 10 liquid Nasdaq stocks): logistic regression of the next mid-price move's direction on best-queue imbalance gives a "considerable improvement" over a null model. It is strong for large-tick stocks and moderate for small-tick ones. Exact accuracy figures were not retrieved — [arXiv 1512.03492](https://arxiv.org/pdf/1512.03492)
- A later study (search summary) says imbalance predicts exactly the next ~2 mid-price changes, then decays to almost 0 — [search summary pointing to arXiv 1707.01167](https://arxiv.org/pdf/1707.01167)
- Stoikov's micro-price (Quantitative Finance 2018, 18(12):1959-1966) is the limit of expected future mids given top-of-book imbalance and spread. It predicts short-term prices better than the mid or the weighted mid. By construction it is a martingale estimate of the "fair" price, so it says where the mid is likely to tick next, not where it trends — [IDEAS](https://ideas.repec.org/a/taf/quantf/v18y2018i12p1959-1966.html); [Stoikov slides](https://www.ma.imperial.ac.uk/~ajacquie/Gatheral60/Slides/Gatheral60%20-%20Stoikov.pdf)

**Trade-sign autocorrelation**
- Lillo and Farmer (LSE, 20 stocks): market-order signs have long memory. The autocorrelation decays as a power law with exponent ~0.6 (range 0.36-0.77), Hurst ~0.7. That predictability is offset by anti-correlated fluctuations in size and liquidity, which keep returns close to white noise. Order signs are predictable; returns much less so — [arXiv cond-mat/0311053](https://arxiv.org/abs/cond-mat/0311053); [theory paper cond-mat/0412708](https://ar5iv.labs.arxiv.org/html/cond-mat/0412708)

**Deep learning on books (cash equities, not futures)**
- DeepLOB and later work report "robust out-of-sample accuracy" on cash equities over 3-month tests. Lucchese and Pakkanen call mid-price predictability "ubiquitous at high frequencies", but results depend strongly on how the book is represented. No E-mini/NQ-specific accuracy figure was found — [Lucchese-Pakkanen arXiv 2211.13777](https://arxiv.org/pdf/2211.13777); [DeepLOB arXiv 1808.03668](https://arxiv.org/pdf/1808.03668.pdf)
- A caution from a different market: LOB neural networks with competitive in-sample results "drop significantly" out of sample (EPEX power order books) — [arXiv 1906.06248](https://arxiv.org/pdf/1906.06248)

**Minute-to-hour index effects**
- Market intraday momentum (Gao, Han, Li, Zhou, JFE 2018, 129(2):394-414; SPY 1993-2013): the first half-hour return predicts the last half-hour. In-sample R2 is ~1.6%, rising to ~2.6% with the 12th half-hour added. Out-of-sample R2 is about 1.2-1.4%, or 2.0% with both predictors; working-paper versions differ. Predictability is significant in 12 of 16 developed markets — [Notre Dame working paper](https://www3.nd.edu/~zda/intramom.pdf); [RePEc](https://econpapers.repec.org/RePEc:eee:jfinec:v:129:y:2018:i:2:p:394-414)
- The repo's NQ re-test of this effect (ndx_close_momo.py, NQ 2024-26) found a first-window vs last-hour correlation of -0.005 and a best rule of +0.26 bp a day. Exness half-hours flip sign between halves — dead — [D:\forexbot\backtest\ndx_close_momo.py; CLAUDE.md s10, 2026-10-12]
- Pre-announcement drift (Kurov, Sancetta, Strasser, Wolfe, JFQA 2019; second-by-second E-mini and 10-year note futures, 2008-2014): for several US macro releases, prices start moving the right way ~30 minutes before the release, about half of the total adjustment on average. The 2016 working paper estimates ~$20M a year of pre-release profit in E-minis and finds drift in 11 of 21 announcements. Version counts differ: 7 of 18 in the 2015 Stern version — [Skidmore PDF](https://www.skidmore.edu/economics/documents/KSSW2017-PriceDriftBeforeUSMacroeconomicNews.pdf); [RePEc](https://econpapers.repec.org/RePEc:cup:jfinqa:v:54:y:2019:i:01:p:449-479_00)

**This repo's measurements on NQ (closest to the question)**
- Walk-forward ridge and boosting on 17 price/volume features, 441,760 decisions, 16 years of NQ minutes, horizons of 3/5/15/30 min. Pooled rank IC was +0.003 to +0.016, against +0.054 to +0.018 needed at a 0.77 bp Exness cost. The strongest decile nets -0.2 to -0.5 bp. At a 0.25 bp futures-like cost, 14 of 18 cells are positive and none reaches t = 3 (best +0.59 bp, t 2.3). Volume adds nothing — [D:\forexbot\backtest\nq_scalp_ml.py; CLAUDE.md s10, 2026-11-04]
- Gradient boosting on every second of 31 NQ windows (CME mbp-10 mid, 10-level sizes, aggressor-signed trades; 66,806 labelled +-7-point races), leave-one-window-out: within-window AUC 0.521 (se 0.018). The most confident 20/10/5% of seconds were right 48.5/44.7/42.3%, against ~65% needed — [D:\forexbot\backtest\his_cme_scan.py]
- Bitget DOGE order book, 7 full days: level-1 imbalance predicts the next 10 s on unseen days (IC +0.10 to +0.25, +0.9 to +1.0 bp, about one tick). A queue-aware resting order fills 20-22% of the time, and those fills are the signal's failures: net -2.0 to -2.4 bp a signal, 0 of 4 days positive — [D:\forexbot\backtest\book_hist.py]
- Using the same DOGE day, the required IC to cover 4 bp was 0.41 at 30 s, 0.29 at 1 min and 0.13 at 5 min, against an observed 0.111 / 0.103 / 0.057. The signal is strongest where moves are too small to pay the cost — [D:\forexbot\backtest\window_lab.py]

### Inferences
- The predictable component at this horizon is mostly the next tick or two (queue imbalance, microprice) plus a contemporaneous price-impact relation (OFI). For a market moving ~2-8 points a minute, a one-tick edge (0.25 NQ point) is about an eighth of a 2-point CFD spread.
- No public-data study gives anything like a 60-65% hit rate at 60-90 s on an index future out of sample. Published effects at that scale are 51-55% (AUC ~0.52) or R2 ~1-2% at the half-hour scale.
- Index futures are the price-discovery venue (see Q2), so their own past order flow is the least likely place for a slow, human-visible lag to survive.

### Gaps
- Exact Gould-Bonart accuracy and ROC numbers, and DeepLOB test accuracy, were not retrieved (PDF text not fetched).
- No peer-reviewed paper was found that reports a fixed-horizon (60-90 s) hit rate specifically for NQ or ES from public data. An absence of evidence in this search, not proof none exists.

## Q2. Are there documented microstructure effects a human watching a screen could plausibly exploit (futures leading the CFD/cash, stale quotes, liquidity-provision patterns)?

### Takeaway
The lead-lag effects are real but live in milliseconds. ES/NQ lead SPY/QQQ and the cash index, but the arbitrage window has shrunk to ~7 ms (2011), and even an omniscient taker's profit collapses as the holding period shortens because of the spread. The one effect at human speed is the news-release window, and there the repo found the Exness quote lags the market by about a second (broker latency, not a tradable edge). Liquidity provision pays HFTs, not retail.

### Cited Findings
- Hasbrouck (J. Finance 2003, 58(6):2375-2400; resolution down to 1 s): for the S&P 500 and Nasdaq-100, most price discovery happens in the E-mini market. E-mini price changes generally lead the regular futures and the ETFs — [IDEAS](https://ideas.repec.org/a/bla/jfinan/v58y2003i6p2375-2400.html); [NYU working paper](https://archive.nyu.edu/jspui/bitstream/2451/27374/2/FIN-00-046.pdf)
- Budish, Cramton and Shim (ES vs SPY, 2005-2011): the median arbitrage window fell from 97 ms (2005) to 7 ms (2011), with ~1,000 opportunities a day and a profit per opportunity that did not grow. Their proposed fix is batch auctions at discrete intervals (e.g., 100 ms) — [NBER conference paper](https://conference.nber.org/conf_papers/f69665.pdf)
- Laughlin et al. (2014): measured within ±30 ms of E-mini price-changing trades, SPY's integrated response over positive lags is 6.26 times that over negative lags (E-mini leads). They estimate ~20% of SPY trading responds directly to E-mini moves (a single-study estimate). The Chicago-New Jersey fiber latency is ~6.65 ms; light alone takes ~4 ms — [arXiv 1408.3650](https://arxiv.org/pdf/1408.3650)
- Kearns, Kulesza and Nevmyvaka (2010; 6,279 US stocks, 2008, perfect hindsight, market orders only): the upper-bound profit is ~$21 billion for 10-second holds, falling to ~$21 million at 10 ms. The binding constraint is "the tension between holding period and bid-ask spread". 2009's available profit was roughly half of 2008's (preliminary) — [arXiv 1007.2593](https://arxiv.org/abs/1007.2593)
- HFTs in E-mini S&P (Baron, Brogaard, Kirilenko; Sept 2010 contract, later 2 years): HFTs earned >$23M in one month with a median Sharpe of ~4.5. Revenue is concentrated in a few firms, and aggressive (liquidity-taking) HFTs earn more than passive ones. In the JFQA 2019 version (Swedish stocks), relative latency explains large performance differences between HFT firms — [CFTC OCE PDF](https://www.cftc.gov/idc/groups/public/@economicanalysis/documents/file/oce_riskandreturn0414.pdf); [IDEAS JFQA](https://ideas.repec.org/a/cup/jfinqa/v54y2019i03p993-1024_00.html)
- E-mini order-flow shocks dissipate almost entirely within a second (Takahashi 2025) — [arXiv 2508.06788](https://arxiv.org/abs/2508.06788)
- Repo, NQ trader post-click lead test: after the trader's clicks, NQ, ES, RTY, QQQ, the mega-caps and the Exness CFD move in the SAME second (lag-0 peaks). A spurious 1-second "lead" came from a timestamp-flooring convention and was fixed. No outside market leads at 1-second resolution — [D:\forexbot\backtest\his_post_click_lead.py; CLAUDE.md s3 trap row]
- Repo, news seconds on Exness ticks (2026): entering 0.5-1 s after a release print earns +6.2 bp a trade (t +3.9); at 2 s +0.6 bp, at 10 s -0.9 bp. Exness's quote reached the market ~1 s late on 15 of 18 releases. This is broker latency arbitrage, against broker terms, and needs the number in under 0.5 s — [D:\forexbot\backtest\fx_news_seconds.py]
- Repo, resting at the touch (10 Bitget pairs): the 30 s markout after a passive fill is -0.8 to -2.3 bp on 9 of 10 pairs. Adverse selection eats the half-spread. A book lean helps (+3 bp) but not by enough to cover the fee — [D:\forexbot\backtest\passive_markout.py]
- Repo: the broker's NASDAQ quote (CapitalFX) equals Exness plus a constant, with 1-minute move correlation 0.992. CFD prices track the futures — [D:\forexbot\backtest\his_chart_capfx.py]

### Inferences
- A human reaction time of ~200-300 ms plus platform latency puts every documented futures-to-ETF/cash lead (7-100 ms) out of reach. The only human-speed lag left is a slow retail CFD feed at news releases, a broker-specific artifact that brokers police.
- Liquidity provision is profitable for the fastest firms only. Studies show passive fills suffer adverse selection unless the provider is first in the queue and cancels fast.

### Gaps
- No study was found of retail CFD quotes (Exness, other MT5 brokers) lagging CME NQ outside news moments. The repo checked lead-lag at 1 s and found none, but sub-second CFD staleness during fast tape was not measured systematically.
- ES-vs-NQ lead-lag (as opposed to futures vs ETF) was not found in the literature searched.

## Q3. What fraction of day traders show persistent skill, and what do the skilled ones do differently?

### Takeaway
Under 1% of day traders show predictable, persistent net profitability (Taiwan, 1992-2006, ~360,000 a year). In Brazil's mini-index futures, 97% of persistent day traders lost and ~1% earned more than minimum wage. The persistent winners in Taiwan are not liquidity providers: they trade aggressively (71% aggressive orders), short more, concentrate on a few stocks, and have experience and volume. Past performance is by far the best predictor. HFT profits are concentrated in a few firms and driven by relative speed. Expertise research says intuition is trustworthy only in high-validity environments with rapid, unequivocal feedback, and stock-price prediction is the standard example of a low- or zero-validity one.

### Cited Findings
**Taiwan (Barber, Lee, Liu, Odean, "The Cross-Section of Speculator Skill", May 2011 version; full TSE transaction data 1992-2006)**
- About 360,000 individuals day trade in an average year. About 15% earn abnormal returns net of fees in a given year, and some of that is luck — [BLLO 2011 PDF](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)
- Only the ~1,000 most profitable from the prior year (less than 1% of day traders) go on to earn reliably positive abnormal returns net of costs the next year — [same PDF](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)
- Top 500 by prior-year rank: next-year gross (net) abnormal day-trading return of 49.5 (28.1) bps a day. Prior-year losers: -17.5 (-34.2) bps a day, a spread of ~67 bps a day. The top 500's mean Sharpe ratio is 0.21. The journal version (J. Financial Markets 2014) reports 61.3 (37.9) bps for the top 500 — [2011 PDF](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf); [JFM 2014 on RePEc](https://econpapers.repec.org/RePEc:eee:finmar:v:18:y:2014:i:c:p:1-24)
- What distinguishes the winners:
  - Past performance (returns or dollar profits) is "by a large margin" the best predictor.
  - Experience, past day-trading volume, willingness to short and concentration in a few stocks also predict profitability.
  - Winners are NOT liquidity providers: 71% of the top 500's trades come from aggressive orders. Aggressiveness at best weakly predicts profitability, and every aggressiveness decile loses before and after costs.
  - Profits are not concentrated around earnings announcements (little evidence of inside information).
  - The authors conclude winners "forecast short-term price movements and take advantage of these forecasts by placing aggressive orders".
  — [2011 PDF](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)
- Day trading persists despite the losses: 17% of TSE volume. Previously unprofitable traders with 50+ days of experience had a 95.3% chance of trading again within 12 months, against 96.4% for profitable ones ("Learning, Fast or Slow") — [Learning fast or slow PDF](https://www.econ.puc-rio.br/uploads/adm/seminarios/Learning_fast_or_slow_180606.pdf)
- Taiwan futures (Kuo and Lin): experienced individuals day trade more aggressively but do not learn their types or gain skill that offsets their losses (search summary) — [search result list incl. HKU repository](https://repository.hku.hk/bitstream/10722/184789/1/content.pdf)

**Brazil mini-Ibovespa futures (Chague, De-Losso, Giovannetti, "Day Trading for a Living?", 2019)**
- All 19,646 individuals who began day trading mini-Ibovespa futures in 2013-2015 (CVM data) were tracked. Among those who persisted, 97% lost money. Only 1.1% earned more than the Brazilian minimum wage and 0.5% more than a bank teller's starting salary. There was no evidence of learning; "virtually impossible" to day trade for a living. The 97% and the per-day figures come from summaries, not the paper's text — [SSRN listing](https://papers.ssrn.com/sol3/papers.cfm?abstract_id=3423101); [IDEAS](https://ideas.repec.org/p/fgv/eesptd/525.html); [Quantpedia summary](https://quantpedia.com/retail-day-trading-is-an-uphill-battle/)

**US**
- A 15-person proprietary trading team (Garvey and Murphy): more than $1.4M of intraday profit over 68 trading days in a falling market, about 96,000 trades. A separate retail sample (1,386 direct-access day traders, March-June 2000, 400,000+ trades) found ~50% of traders and ~55% of round trips profitable net of commissions, with profitable trading routed through ECNs rather than market makers. The data cannot separate luck from skill. Both samples are from 2000 — [Murphy, Active Traders PDF](https://www.nuff.ox.ac.uk/Users/MurphyA/Active%20Traders.pdf); [CXO summary](https://www.cxoadvisory.com/individual-investing/the-odds-of-winning-as-an-active-trader/)
- HFT firms in E-mini: a median Sharpe of ~4.5, revenue concentrated among few firms, aggressive HFTs earning more, and relative latency explaining performance differences (JFQA 2019, Sweden) — [CFTC OCE PDF](https://www.cftc.gov/idc/groups/public/@economicanalysis/documents/file/oce_riskandreturn0414.pdf); [IDEAS](https://ideas.repec.org/a/cup/jfinqa/v54y2019i03p993-1024_00.html)

**Expert intuition**
- Kahneman and Klein (Am. Psychologist 2009, "Conditions for intuitive expertise: a failure to disagree"): judging an intuitive judgment requires assessing (1) the predictability (validity) of the environment and (2) the person's opportunity to learn its regularities. Subjective confidence is not a reliable indicator of accuracy — [PubMed 19739881](https://pubmed.ncbi.nlm.nih.gov/19739881/)
- Secondary summaries of the paper: high-validity environments have stable cue-outcome relations (medicine, firefighting), while forecasting individual stock values is treated as zero-validity. Learning requires prolonged practice with rapid, unequivocal feedback. Kahneman later doubted most business decisions meet the high-validity test — [McKinsey interview](https://www.mckinsey.com/capabilities/strategy-and-corporate-finance/our-insights/strategic-decisions-when-can-you-trust-your-gut); [The Decision Lab](https://www.thedecisionlab.com/insights/society/thinking-fast-when-intuition-isnt-all-bad-according-to-its-biggest-critic)
- Fenton-O'Creevy, Soane, Nicholson and Willman (2011, qualitative, investment-bank traders): high and low performers differ in how they engage with their intuitions. Traders using antecedent-focused emotion regulation outperform those using mainly response-focused regulation. High performers take a reflective, critical approach to developing intuition (Vohra and Fenton-O'Creevy 2014) — [LSE Research Online](https://researchonline.lse.ac.uk/id/eprint/36157); [LBS page](https://www.london.edu/faculty-and-research/academic-research/t/thinking-feeling-and-deciding-the-influence-of-emotions-on-the-de)
- Lo and Repin (J. Cognitive Neuroscience 2002, 14:323-339; 10 FX and rates traders live, 5 high-experience and 5 low/moderate): even the most experienced show significant autonomic responses (skin conductance, blood pressure) to market events, and responses differ with experience. A pilot, n=10 — [MIT page](https://web.mit.edu/Alo/www/Papers/repin.html); [NBER digest](https://www.nber.org/digest/mar02/measuring-stress-financial-traders)

### Inferences
- A trader with a ~88-96% short-horizon record over dozens of trades would be in the top fraction of a percent by these studies. That is consistent with the Taiwan evidence that a tiny persistent group exists, and that its gains come from aggressive orders anticipating short-term moves, not from providing liquidity.
- Kahneman-Klein frames the puzzle. Scalping gives rapid, unequivocal feedback (one condition met), but the measured validity of public short-horizon cues is near zero (Q1). Real expertise there would need either a cue set beyond what researchers measure, or regime-specific validity that pooled studies average away.
- The Taiwan predictor "concentration in a few stocks" is a weak analogue of a trader who specialises in one instrument (NQ) and his habitual hours.

### Gaps
- The full JFM 2014 tables (the published 61.3/37.9 bps vs the working paper's 49.5/28.1) were not reconciled. The difference is likely sample or method revisions.
- No study was found of persistent skill specifically among retail CFD/index-futures scalpers with sub-5-minute holds.
- Brazil's exact per-day earnings figures and methods were not read from the paper itself.

## Q4. Any studies of very high win-rate scalpers or of small-target/no-stop strategies' true expectancy?

### Takeaway
No academic study of "high win-rate scalpers" as such was found. What exists says win rate is the exit's doing. With a small target and no (or a wide) stop, a random entry already wins ~94%, the rare loser is large, and expectancy is about minus the cost. The repo measured this directly on NASDAQ ticks: a +7-point/no-stop exit wins 93.7% from random entries, with a break-even win rate of 95.0%.

### Cited Findings
- Repo, NASDAQ ticks, 7,192 random entries over 181 days: every one of 30 target x stop combinations loses (-1.8 to -2.9 points a trade, with the spread ~2.2). A +7 target with no stop wins 93.7% from random entries; the average loser is -132 points and the break-even win rate 95.0%. The trader's 44/46 (95.7%) is statistically indistinguishable from that. His two real losers averaged -19.6 points, so his edge is in the entry and in losing little when wrong — [D:\forexbot\backtest\his_exit_shape.py; CLAUDE.md s10, 2026-11-03]
- Repo, "small profits" scalping (with the day's trend after a 30 s pullback, +3/+5/+7, no stop, 36,034 entries): 0 of 18 cells earn money (best -1.66 points a trade). Break-even win rates are 94.7% (+7) to 98.1% (+3), because the rare loser averages -126 to -151 points (worst -991). Random entries win 93.4-96.6%, so every cell is 1-2 points of win rate short — [D:\forexbot\backtest\small_profit_scalp.py]
- Repo, "knowing when not to" (a disaster filter on a +2.5 bp no-stop trade, 2010-2026, out-of-sample from 2019-12): AUC 0.61-0.63. Keeping the safest 5% lifts the win rate to 98.0%, but the surviving losers average -137 bp and expectancy stays -1.0 bp (vs -1.25 for all entries). 0 of 10 cells are positive — [D:\forexbot\backtest\know_when_not_to.py]
- Repo, hard-stopped copy arithmetic: with a hard stop (20 points, target +12) entered 5 s after his clicks, every 5-10 s cell is positive (+7.0 points, 90% interval +4.1 to +9.8; random-moment controls +0.5). This depends on his live clicks and was picked from 80 cells on 46 trades — [D:\forexbot\backtest\his_copy_surface.py]
- Gould and Bonart and Stoikov (Q1) imply the next tick is partly predictable from the book. That is the only well-documented "high hit rate" short-horizon signal, and a one-tick target cannot pay a multi-tick spread — [arXiv 1512.03492](https://arxiv.org/pdf/1512.03492); [IDEAS Stoikov](https://ideas.repec.org/a/taf/quantf/v18y2018i12p1959-1966.html)
- Taiwan's top day traders have a mean Sharpe of only 0.21 despite 28-49 bps a day. Even skilled speculators' daily outcomes are noisy, so a high win rate is not the same thing as a high Sharpe — [BLLO 2011 PDF](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)

### Inferences
- For a driftless price path, the probability of hitting +a before -b is about b/(a+b), so a small target and a distant or absent stop produce a high win rate with zero gross expectancy; costs make it negative. A standard optional-stopping result, stated here as an inference (no web source fetched). The repo's random-entry measurements (93.4-96.6% wins, negative expectancy) match it.
- A high-win-rate record is therefore evidence of skill only through the *size of the losers* and the *entry's direction rate at a symmetric bracket* (the repo's ±7 race: 88% for the trader vs 50-55% at random moments), not through the raw win rate.

### Gaps
- No peer-reviewed study of very-high-win-rate discretionary scalpers was found. Broker disclosures of retail CFD loss rates (EU-mandated 70-80% "lose money") were not retrieved in this search.
- Cost assumption used throughout: a retail CFD spread of ~2 NQ points, about 0.8-1.0 bp at NQ 20,000-25,000 (repo cites Exness at 0.77 bp all-in and a 2.16-2.2-point spread on its tick data). Futures-like costs of ~0.25 bp were used only as a sensitivity check (nq_scalp_ml.py).
