# Reverse-engineering / cloning another trader's strategy from trade records

Scope: behavioural cloning and imitation learning on trade logs, inverse reinforcement learning (IRL) on traders, copy-trading and social-trading evidence (eToro, Darwinex, ZuluTrade, Collective2), strategy cloning from performance statistics (Adaptrade), hedge-fund replication, delayed copying of public disclosures (13F), forensic analysis of trader records, and this repo's own case (the NASDAQ trader, docs/23-his-strategy.md). Research done 2026-12-19, about 19 tool calls. Reddit was not used.

## Q1. Has anyone published a successful reverse-engineering of a discretionary short-term trader's entry/side logic? What made it work?

### Takeaway
I found no published, verified case of decoding a *human discretionary short-term* trader's entry and side logic from their trade records. Every documented "successful clone" falls into one of four groups. (a) The target was an algorithm, usually in a simulator, so the clone saw the same inputs the target used. (b) The match was to summary statistics of a mechanical system, not to its trades. (c) The model explained what drives trading *activity* (when people trade), not which side wins. (d) The model classified trader *types*, not their alpha. What made those cases work: the information the target used was inside the data given to the learner.

### Cited Findings
- **Algorithmic target, simulated market.** le Calvez and Cliff ("Deep Learning can Replicate Adaptive Traders in a Limit-Order-Book Financial Market", arXiv 1811.02880) trained a deep network on the quotes and orders of a trader in a simulated limit order book. The network copied the trader's behaviour and in some cases beat it. The target was an algorithmic ZIP trader, not a human, and the authors call the work a proof of concept. — [arXiv 1811.02880](https://arxiv.org/pdf/1811.02880)
- **"DeepTrader".** Wray, Meades and Cliff (arXiv 2012.00821) train a copy on Level-2 order-book snapshots paired with the quotes an existing successful trader T issued at those moments. The copy learns by passive observation, without explicit price prediction. They report it "learns to match or outperform" existing *algorithmic* trading systems across market scenarios. The abstract gives no numerical comparison against T and only says the method "can in principle" create an explainable copy. Comparisons are against algorithms. — [arXiv 2012.00821](https://arxiv.org/abs/2012.00821)
- **Classify, then imitate.** Mahfouz et al. ("Learning to Classify and Imitate Trading Agents in Continuous Double Auction Markets", arXiv 2110.01325) classify trading-agent archetypes in a limit order book and then imitate them with behavioural cloning. The agents are synthetic. — [arXiv 2110.01325](https://arxiv.org/abs/2110.01325v2)
- **Summary-statistic cloning of a known mechanical system (Adaptrade, Newsletter Issue 1, 2011-09-14).** Mike Bryant reverse-engineered his own E-mini S&P system "MiniMax" from its TradeStation performance report. Every reported metric was a "Target" goal in Adaptrade Builder's genetic programming, complexity was penalised, and the build ran with a population of 5,000 for 20 generations. He seeded it with structural knowledge: volatility breakout, entry and stop orders, long/short symmetry.
  - Clone vs original: net profit $66,673 vs $68,463; trades 248 vs 260; win rate 58% vs 59%; profit factor 1.63 vs 1.70; max drawdown $9,300 vs $8,500; max losing trade -$2,500 vs -$3,600.
  - The clone **did not recover the original logic**. It was "somewhat simpler", with correlated indicators producing similar results.
  - The text contradicts itself on bar size (15-minute vs daily). No out-of-sample figures are given, only "good".
  - — [Adaptrade NL-ReverseEngr](https://www.adaptrade.com/Newsletter/NL-ReverseEngr.htm); newsletter index listing Issue 1 and the later "strategy cloning" Issue 34 (2022): [Adaptrade Newsletter index](https://www.adaptrade.com/Newsletter/index.htm)
- **Builder's "cloning" feature copies a strategy you have already written.** It does not import a trade list to regenerate a strategy. The trade list is an output window. — [Softpedia changelog](https://www.softpedia.com/progChangelog/Adaptrade-Builder-Changelog-182979.html); [Adaptrade How it Works](https://adaptrade.com/Builder/HowStep3.htm)
- **IRL on real futures data, used for identification, not cloning.** Yang, Qiao, Beling, Scherer and Kirilenko model trader decisions as a Markov decision process and recover reward functions from observed actions. The rewards then serve as features to classify or cluster traders.
  - Earlier simulated E-mini work (2012): >90% accuracy separating high-frequency trading from other strategies, and spoofing was identified.
  - The 2015 *Quantitative Finance* paper uses real E-mini data. A secondary summary reports Gaussian-process IRL at 95-99% classification accuracy for HFT strategies; that figure is unverified against the paper.
  - — [IDEAS: Yang et al. 2015 Quant Finance](https://ideas.repec.org/a/taf/quantf/v15y2015i10p1683-1703.html); [Stevens: behavior based learning in identifying HFT strategies](https://researchwith.stevens.edu/en/publications/behavior-based-learning-in-identifying-high-frequency-trading-str/); [CFTC OCE paper](https://www.cftc.gov/idc/groups/public/@economicanalysis/documents/file/oce_algorithmictradingstrateg.pdf)
- **Predicting institutional trades.** Ke and Lines ("What Drives Trading in Financial Markets? A Big Data Perspective", Yale/Columbia, Jan 2023) use deep Bayesian neural networks on institutional equity portfolios. They predict trading decisions with **up to 86% accuracy out of sample** (random 90/10 split).
  - Macroeconomic conditions and market liquidity account for 66-91% of the explained variance. Stock fundamentals, firm news and analyst forecasts explain comparatively little.
  - This predicts *whether and how much* institutions trade, not whether the trades make money.
  - — [Ke & Lines PDF via AFA](https://afajof.org/management/viewp.php?n=112644) (text extracted from the PDF)
- **Retail trader behaviour.** Yang, Kolesnikova, Lessmann et al. (arXiv 1812.06175) predict whether individual retail spread traders will be profitable, a "risky trader" classifier. They report it beats baselines and could lift the broker's annual profit about 16%. It predicts the *trader's outcome*, not the trade's direction. — [arXiv 1812.06175](https://arxiv.org/abs/1812.06175v1)
- A Tampere thesis forecasts buy / hold / sell for roughly 100 active Nokia household traders with LSTM/CNN networks. LSTM was best, but the differences between models were not large. — [Tampere thesis](https://trepo.tuni.fi/bitstream/10024/122081/2/EnehLauri.pdf)
- **This repo's own case: a real discretionary NASDAQ scalper's statement, about 46 NASDAQ trades.**
  - His *outcome* was reproduced and replicated out of sample: he wins the +-7-point race 88% of the time vs 50-57% for nearby moments, and 38 of 43 post-contact trades.
  - Copying 5-10 seconds late keeps the edge (+6.6 to +7.0 points a trade); the edge is gone by 20 seconds.
  - His *side* was not found in any public data tested: 75-feature decoder AUC about 0.49-0.52; CME book and tape within-window AUC 0.521; RSI, volume profile, gamma, TICK, headlines, options, dark pools, macro futures all at chance.
  - His exits are mechanical point targets, and his win rate is largely produced by the exit shape: random entries with the same exit win 93.7%.
  - — internal: D:\forexbot\docs\23-his-strategy.md, D:\forexbot\strategy_analysis\his_strategy.md (s32-s123), D:\forexbot\CLAUDE.md session log 2026-10-02 .. 2026-11-27

### Inferences
- Every success shares one structural property: the target's decision inputs were inside the learner's data. Algorithmic agents in a simulator see only the order book, which the cloner also sees. Institutional trading volume responds to public macro and liquidity variables. A human discretionary trader whose edge comes from information or perception outside the recorded feeds is the case where cloning has not been shown to work.
- The Adaptrade example shows that matching summary statistics is weakly identified. Different, simpler logic reproduced the same profit, win rate and trade count. A trade log fits many rule sets, so a "matching clone" is not evidence that the true logic was found. The same applies to the trader case: many rules can match his 88% race rate in-sample by chance.
- Prediction accuracy figures in this literature (83%, 86%, 90-99%) mostly measure *classification of activity or type*. They are not *directional skill*. Do not read them as "the clone captured the edge".

### Gaps
- I found no paper reporting a human discretionary short-term trader's directional logic recovered from records and validated forward. Absence of evidence in about 19 searches is not proof that none exists. Proprietary prop-firm or broker work (for example, "B-book" flow analytics) would not be published.
- I did not verify the 95-99% GPIRL figure against the 2015 paper's own tables.
- I did not open Mahfouz et al. 2110.01325 in full, so its imitation accuracy numbers are not reported here.

## Q2. What do imitation-learning / IRL papers on trading report (accuracy, generalization)?

### Takeaway
IRL and behavioural cloning work well at *recognising and categorising* strategies: HFT vs non-HFT and spoofing detection report >90% accuracy. They also reproduce *simulated algorithmic* traders' quoting. None reports a clone of a real human trader that keeps the original's profitability out of sample. Generalisation is shown inside the same simulator or market regime, not across regimes.

### Cited Findings
- IRL is pitched as "more informative and robust than summary-statistic approaches" and suited to "discovering new behaviour patterns of market participants". Linear IRL and Gaussian-process IRL were compared on real E-mini futures. The learned reward functions form a feature space for supervised classification or unsupervised clustering of traders. — [IDEAS: Yang et al. 2015](https://ideas.repec.org/a/taf/quantf/v15y2015i10p1683-1703.html); [Stevens reward-learning paper](https://researchwith.stevens.edu/en/publications/algorithmic-trading-behavior-identification-using-reward-learning/)
- Simulated E-mini: >90% accuracy separating HFT from other strategies (linear-programming IRL), and a manipulative strategy (spoofing) was detected. — [Stevens: HFT identification](https://researchwith.stevens.edu/en/publications/behavior-based-learning-in-identifying-high-frequency-trading-str/); [CFTC OCE](https://www.cftc.gov/idc/groups/public/@economicanalysis/documents/file/oce_algorithmictradingstrateg.pdf)
- A deep network replicated an adaptive algorithmic (ZIP) trader in a simulated limit order book and sometimes beat it. The authors call it a proof of concept. — [arXiv 1811.02880](https://arxiv.org/pdf/1811.02880)
- DeepTrader matches or beats algorithmic benchmark traders in simulated scenarios, with no numeric fidelity-to-target reported in the abstract. — [arXiv 2012.00821](https://arxiv.org/abs/2012.00821)
- Behavioural cloning is described as especially useful in trading because agents can *demonstrate* behaviour rather than have their policy specified. The demonstrators in that paper are synthetic agents. — [arXiv 2110.01325](https://arxiv.org/abs/2110.01325v2)
- Newer generative-imitation work: "Prospects of Imitating Trading Agents" (arXiv 2509.00982) uses synthetic data. "Persona-Trained Monte Carlo" (arXiv 2606.29556) says its pipeline "has not been run", so treat it as unvalidated. — [arXiv 2509.00982](https://arxiv.org/html/2509.00982v1); [arXiv 2606.29556](https://arxiv.org/pdf/2606.29556)
- Institutional-trade prediction: up to 86% out of sample, with most explanatory power from macro and liquidity variables. Validation is a *random* 90/10 split, not a time-ordered holdout, which flatters generalisation for time-series data. — [Ke & Lines](https://afajof.org/management/viewp.php?n=112644)
- On eToro data, a logit for *whom people choose to mirror* reached accuracy 0.83 (95% CI 0.82-0.83, n = 160,890). It describes copier behaviour, not leader alpha. — [Joseph, Riedl, Pentland, Moro, arXiv 2507.01817](https://arxiv.org/abs/2507.01817) (numbers from the PDF text)

### Inferences
- The field's demonstrated competence is *strategy identification*: telling HFT from non-HFT, flagging spoofing, clustering trader types. That is useful for regulators and surveillance, not for capturing alpha.
- "Clone matches or beats target" results are in closed simulated markets where the target's inputs are fully observed and the environment is stationary. Real-market, human-target, forward-validated results are absent from what I found.
- Random train/test splits are a recurring methodological weakness (Ke & Lines). Time-ordered or leave-one-period-out validation is the honest standard. This repo found that leave-one-group-out pooled AUC can itself be biased below 0.5 (his_cme_scan.py trap).

### Gaps
- No quantitative out-of-sample *profit* comparison between a behavioural clone and a real human trader was found.
- I did not survey the robotics and autonomous-driving imitation-learning literature for transferable failure-mode theory (covariate shift, causal confusion). It is relevant but outside the finance scope searched.

## Q3. What does copy-trading research say about how much of a leader's edge survives copying with a delay?

### Takeaway
On retail social-trading platforms, copiers mostly lose. That is mainly because they pick leaders by popularity rather than performance, and leaders are rewarded for *looking* profitable. Execution delay, slippage and volume add a systematic drag that grows with strategy speed and with copied size. For slow strategies, such as 13F holdings disclosed up to 45 days late, a meaningful part of a skilled manager's edge survives the delay. For short-term strategies, decay is fast: in this repo's NASDAQ case the edge survived 5-10 seconds and was gone by 20.

### Cited Findings
- **eToro (Joseph, Riedl, Pentland, Moro 2025, arXiv 2507.01817).**
  - Mirrored trades yield an average **-61.24 +- 0.98 bps**, while the same traders' self-initiated trades yield **-6.88 +- 0.43 bps**.
  - Mirror choice weights popularity far above performance (log-odds beta_pop = 15.68 +- 0.58 vs beta_perf = 0.34 +- 0.08).
  - "Trading explorers" who revise whom they mirror do better.
  - In the model, cutting the popularity-to-performance weight by 10% raises platform performance by 6.6%.
  - — [arXiv abs](https://arxiv.org/abs/2507.01817); figures from the [PDF](https://www.arxiv.org/pdf/2507.01817)
- **Lab experiment (Apesteguia, Oechssler, Weidenholzer, *Management Science* 2020).** Showing others' performance raises risk-taking, more so when copying is possible. They conclude copy trading leads to excessive risk-taking. — [BSE page](https://bse.eu/research/publications/copy-trading)
- **Incentives (CHI 2024, Kawai et al.).** Copiers want competent leaders, while leaders are incentivised to *appear* profitable. — [CHI24 paper](https://www.andrew.cmu.edu/user/nicolasc/publications/Kawai-CHI24.pdf)
- **Platform-imposed delay (Univ. of Minnesota, Forex social-trading platform).** Delaying the display of trades discourages free-riding but weakens followers' ability to evaluate traders. Delay is a design lever that trades off copier value against leader protection. — [Carlson School "Social Trading"](https://carlsonschool.umn.edu/sites/carlsonschool.umn.edu/files/inline-files/Social_Trading.pdf)
- **Darwinex, from its own documentation.**
  - "Divergence" is the gap between the trader's theoretical return and the investor's actual return.
  - **Investor volume is the main systematic cause**; latency adds random divergence; base-currency differences are minor.
  - A blog heuristic says problems typically start once order sizes pass about 1 million nominal.
  - A DARWIN is closed to new money when divergence uses up its capacity.
  - The DARWIN quote was changed to reflect investors' execution quality.
  - — [Darwinex divergence help](https://help.darwinex.com/divergence); [eliminating divergence caused by slippage](https://blog.darwinex.com/eliminating-divergence-caused-by-slippage); [applying divergence to DARWINs quote](https://blog.darwinex.com/applying-divergence-to-darwins-quote)
- **Weak source, provenance unclear (not peer-reviewed).** One page claims providers earn about +38.6%/yr vs followers about +9.4%/yr net. It says the sample is 12,480 mirrored trades, 27 providers and 1,930 follower accounts over 2024-25, with the gap attributed to delay, slippage, spread, fees, funding and sizing mismatch. — [influencerq page](https://influencerq-web.pages.dev/research/how-slippage-and-fees-destroy-copy-trading-returns)
- **Weak source (opinion piece).** A 90-day crypto copy-trading study (Binance, Bybit, MEXC) is said to find 97% of leaders profitable on their own positions but only 43.6% producing positive returns for copiers. Methodology unverified. — [AInvest](https://www.ainvest.com/news/leader-copying-losing-point-2608/)
- **Scalping fragility.** ZuluTrade user reports flag spreads and slippage as particularly harmful for scalping strategies. This is anecdotal. — [Benzinga ZuluTrade review](https://www.benzinga.com/money/zulutrade-review)
- **Slow strategies survive delay.** Mimicking Berkshire Hathaway's disclosed holdings (Martin and Puthenpurackal, "Imitation is the Sincerest Form of Flattery") earned about 6.0-6.6% annualised abnormal returns in one version (1980-2006). A secondary article cites about 11%/yr for 1976-2008, which should be treated cautiously. 13F lag is up to 45 days. — [tearsheet summary](https://tearsheet.co/uncategorized/when-following-the-fast-money-can-be-a-good-long-term-strategy/); [WealthManagement "Bring in the clones"](https://www.wealthmanagement.com/alternative-investments/bring-in-the-clones); [CXO Advisory](https://www.cxoadvisory.com/?p=7307)
- **Alpha decay generally.**
  - Institutional trade alpha declines gradually after the trade (Di Mascio, Lines, Naik, "Alpha Decay"). — [Alpha Decay PDF](https://jhfinance.web.unc.edu/wp-content/uploads/sites/12369/2016/02/Alpha-Decay.pdf)
  - Published anomalies return 26% less out of sample and 58% less after publication (McLean and Pontiff, as summarised by IBKR). — [IBKR Quant](https://www.interactivebrokers.com/campus/ibkr-quant-news/when-insider-trading-signals-reach-you-the-alpha-is-already-gone/)
  - The decay rate sets how fast one must trade. — [Nasdaq/Bloomberg](https://www.nasdaq.com/articles/how-fast-should-you-trade-2019-11-07)
- **Hedge-fund replication, factor clones (Hasanhodzic and Lo, 1,610 TASS funds).** Linear clones on liquid factors matched some categories (for example, funds of funds) but fell well short in Event Driven and Emerging Markets. The clones were more liquid. Genetic-algorithm index clones report out-of-sample correlations of at least 60% (1999-2010). — [Lo, "Can Hedge-Fund Returns Be Replicated?"](https://web.mit.edu/~alo/www/Papers/replicate.html); [core.ac.uk GA clones](https://core.ac.uk/download/228203318.pdf)
- **This repo's own short-term case.** A copy entered 5-10 s after the NASDAQ trader's click keeps the edge (+6.6 to +7.0 points a trade on his exit). By 20 s it is gone. With his no-stop exit, a 15-30 s copy lost one trade of -123 points. With a hard stop, the 5-10 s cells stayed positive, but these were chosen from 80 cells on 46 trades. — internal: D:\forexbot\docs\23-his-strategy.md; CLAUDE.md 2026-10-02 and 2026-11-22 entries (his_copy_delay.py, his_copy_surface.py)

### Inferences
- Copy-trading returns fall into three layers. (1) Selection: most copiers pick by popularity, and leaders who look skilled are often lucky or high-variance. (2) Execution drag: latency, spread and slippage, scaling with the strategy's trade frequency and the target size per trade. (3) Capacity: follower volume moves the price, Darwinex's "systematic" divergence. For a 7-point NASDAQ scalp with a about 2-point retail spread, layer 2 alone decides survival.
- How much edge survives delay depends on the signal's half-life relative to the delay. 13F clones (half-life of months, 45-day delay) keep a good part. Scalps (half-life of seconds) need sub-10-second replication.
- Leader skill is rare and noisy. Among Taiwanese day traders, under 1% predictably earn positive net abnormal returns (see Q4), so the base rate for "this leader has real skill" is very low even before copying costs.

### Gaps
- I found no peer-reviewed study that directly measures copier return as a function of execution delay in seconds on eToro, ZuluTrade or Collective2. Collective2 autotrade slippage data were not found.
- The Maven Securities alpha-decay figures sometimes cited (US vs Europe annual cost) could not be located. Not reported.
- I could not verify the methodology of the influencerq and AInvest figures.

## Q4. What practical lessons / failure modes recur?

### Takeaway
The recurring failure modes are:
1. The deciding information is not in the data (discretionary or private inputs).
2. Weak identification: many rule sets fit one trade log.
3. Small samples and luck masquerading as skill.
4. Regime change and alpha decay.
5. Execution and capacity drag for copiers.
6. Popularity or selection bias in whom is copied.
7. Validation that leaks: random splits, pooled leave-one-group-out metrics, day-vote averaging.

### Cited Findings
- **Skill is rare and must be tested for persistence (Barber, Lee, Liu, Odean, *J. Financial Markets* 2014, all Taiwan day traders 1992-2006).**
  - Ranked on year y, the top 500 earn 61.3 bp/day gross and 37.9 bp/day net in year y+1.
  - The bottom-ranked earn -11.5 bp/day gross and -28.9 bp/day net.
  - **Less than 1%** of day traders predictably and reliably earn positive net abnormal returns.
  - A working draft states that about 15% earn abnormal returns in a given period.
  - — [IDEAS abstract](https://ideas.repec.org/a/eee/finmar/v18y2014icp1-24.html); [Odean working paper](https://faculty.haas.berkeley.edu/odean/papers/day%20traders/Day%20Trading%20Skill%20110523.pdf)
- **Weak identification.** A GP clone matched MiniMax's statistics with simpler, different logic. The author warns the search "doesn't guarantee we'll find the same logic", and that hypothetical results can be hindsight-driven. — [Adaptrade NL-ReverseEngr](https://www.adaptrade.com/Newsletter/NL-ReverseEngr.htm)
- **Replication fails where the return source is idiosyncratic or illiquid.** Factor clones failed in Event Driven and Emerging Markets. — [Hasanhodzic & Lo](https://web.mit.edu/~alo/www/Papers/replicate.html)
- **Popularity bias and leaders' incentive to look good.** — [arXiv 2507.01817](https://arxiv.org/abs/2507.01817); [Kawai CHI24](https://www.andrew.cmu.edu/user/nicolasc/publications/Kawai-CHI24.pdf)
- **Copying induces excess risk-taking.** — [Apesteguia et al. 2020](https://bse.eu/research/publications/copy-trading)
- **Capacity and volume drag.** — [Darwinex divergence](https://help.darwinex.com/divergence)
- **Decay after publication or discovery** (26% lower out of sample, 58% lower after publication). — [IBKR summarising McLean & Pontiff](https://www.interactivebrokers.com/campus/ibkr-quant-news/when-insider-trading-signals-reach-you-the-alpha-is-already-gone/)
- **Activity predictability is not alpha predictability.** Institutional trades are predictable mostly from macro and liquidity, not from firm information. — [Ke & Lines](https://afajof.org/management/viewp.php?n=112644)
- **This repo's own lessons from the NASDAQ trader case** (internal: D:\forexbot\docs\23-his-strategy.md, strategy_analysis/his_strategy.md, CLAUDE.md s3 trap table):
  - (a) A high win rate can be an artefact of the exit shape: +7 target with no stop wins 93.7% from random entries.
  - (b) A broker statement's clock can be off by an hour in winter (fixed s35). That made his winter prices look "off-market".
  - (c) Pooled leave-one-group-out AUC can read below 0.5 from a base-rate artefact.
  - (d) Series stamped at different second conventions create a fake one-second "lead".
  - (e) Re-draw a sample of comparison moments before believing a result: +11.7 became +0.8 over 40 re-draws.
  - (f) Matched moments from the same sitting, not random days, are the right control.
  - (g) The record was verified as live (ticket counters rising with close time), which rules out the "picked after the fact" explanation for the closes and entries.

### Inferences
- A decoding attempt is worth running only if the hypothesised input is in the data. When a 75-feature model on all public market data scores AUC about 0.5 at the target's moments while a planted 2-3 feature pattern is recovered at 0.72-0.96 (the repo's power check), the honest conclusion is "not in these data". It is not "impossible".
- For short-horizon discretionary traders, the literature and this repo agree on what can be exploited from their records. Exit shape, timing, session habits and sizing can be measured and copied. The side or entry information has not been shown to be recoverable from public market data in any published case found.
- Before trying to decode, test persistence and luck. With about 46 trades, a <1% base rate for real skill (Barber et al.) means a forward record (blind out-of-sample trades) is the strongest single check, as the repo did with 38 of 43 post-contact trades.

### Gaps
- No public prop-firm (FTMO, Topstep) analytics on decoding funded traders' logic were found. Prop-firm statistics are mostly pass rates and are vendor-reported.
- No study found quantifies how many trades are needed to recover a discretionary rule by behavioural cloning at a given accuracy. The repo's own power checks (`blindness_check.py`, the `his_model.py --power`) are the closest available evidence.
