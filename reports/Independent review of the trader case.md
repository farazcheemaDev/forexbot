# Independent review of the trader case

*2026-12-19. A read-only review by an agent with no stake in earlier conclusions. Nothing in the repo was changed. The three
checks below are scratch scripts in
`C:\Users\HP\AppData\Local\Temp\claude\fef2cc426e076a16\7477a05b-323b-46ec-bb60-607f958bd129\scratchpad\independent\`
(`ir_checks.py`, `ir_c2.py`, `ir_c2b.py`, with outputs `ir_checks_part1.txt`, `ir_c2.txt`, `ir_c2b.txt`). Trades come from
`backtest.his_decompose.trades()`; prices from the 1-second grids in `strategy_analysis/data/push_atlas/`. No names or
account numbers were read or copied.*

## Short version

- **The edge is real and is measured correctly.** Rebuilt from scratch with my own code, the +-7 race from his click + 2 s
  is **86.4% vs 53.2%** for the same side at other moments of the same sittings (67 of 70 clicks covered, `ir_checks.py`).
  The excess is +2.2 points at 10 s, +6.4 at 60 s and +8.1 at 90 s.
- **The project kept asking the wrong kind of question for most of its last 90 sections.** It hunted for a STATE of the
  chart, tape or other markets that predicts direction. The shape of his edge points to an EVENT that has not started yet:
  a short burst of order flow of roughly fixed size that pushes the price 7-10 points for about 90 s and then partly
  reverses. A state-based feature cannot see a flow that has not begun, so those tests could only come back null, and
  they did.
- **Two findings change how the project's results should be read.** (1) s228's reading of "calm beats wild" is backwards:
  in points his edge does not shrink when markets get wild, it gets diluted by noise, which is what a fixed-size impulse
  does (C1). (2) The give-back after 90 s (s141 / s142) replicates, and is cleaner than the project said: on the pushes
  that worked, he gives back a median 6.6 points over the next 2.5 minutes, while market moves of the same size in the
  same volatility give back nothing (C2).
- **Bottom line:** my best explanation is that he acts on advance knowledge of short-lived order flow that comes from
  outside public market data. I put that at about 60%.

## A. Methodology audit

Ranked by how much each item could have hidden a real signal or distorted a reading.

1. **A framing error: the search was for states, but the fingerprint is an event** (s143-s232). s141 already called the
   edge "a temporary push of about 90 s, not information", and s222 showed his pushes are made by the same mix of traders
   as any push that continues, with nothing before the click (s168: identical tape at 100 ms; s221: look-alike pushes
   joined 1 s late lose). Taken together, that says the information concerns other traders' imminent orders, not price
   patterns. Yet ~90 further sections tested chart, candle, level, indicator, volume and cross-market state at the click.
   Those tests were well run, but given s141 and s168 they could not succeed if the mechanism is flow anticipation. This
   is the biggest problem I found: effort went into a family the evidence had already ruled out.

2. **s228's interpretation is not supported, and is probably backwards** (`backtest/his_watch_time.py`; my C1). s228 argued
   that "an information edge should not fade in wild markets; a perceptual read does". That holds only for information
   about value, whose moves scale with volatility. A signal about a flow of fixed size makes a move of fixed size in
   points, and noise drowns it when volatility is high. C1 shows exactly that pattern: his excess at 90 s is +6.6 / +7.6 /
   +10.2 points (calm / mid / wild, X = 5.3 / 7.4 / 13.5), so it is flat-to-rising in points. In units of X it falls
   (1.30 / 1.02 / 0.71), and the X-scaled race falls with it (95.7 / 81.8 / 68.2%). A scale-free chart read would keep the
   scaled race flat. The fit is weak (excess/X vs X, slope -0.044, se 0.034), but the direction contradicts the reading
   that the project now leans on ("a perceptual read of orderly price action").

3. **The after-90-s give-back was set aside too quickly** (s141 / s142, `backtest/his_reversal_check.py`). s142 called it "a
   tendency, not solid", because a few large snap-backs carry it, and mostly in trades that had NOT reached +7 by 90 s.
   Re-cut by the size of the first 90 s (C2b), the robust part sits in the pushes that WORKED: with m90 >= 7 (n 34), he
   gives back a median -6.6 points from 90 s to 240 s against market moves matched on the m90 size and X. Trimmed mean
   -4.8, Wilcoxon p 0.037, 71% of clicks below the matched market. The matched market gives back about 0 (`ir_c2b.txt`).
   The give-back is in the clean winners, which is the textbook signature of temporary price impact. It is post hoc (I
   chose the subset after seeing C2), so register it for his forward trades.

4. **The documents disagree about what happens just before the click.** Doc 23 §3 and s34 / s51 say "the market has not
   moved his way yet" and "he enters on a small pullback (~0.7 points)". s204b and my C3 say otherwise. On average the
   price is 1.5 points against him 10 s before the click (se 1.0) and comes back to the click price by the click second,
   so the last 10 s move +1.5 his way; the dip sits at -10 to -5 s, not at -1 s. The difference is small, but it changes
   the copy-delay arithmetic and the "he anticipates the move" framing. Reconcile the docs: say "a dip 5-10 s before,
   recovered into the click".

5. **The power checks test the classifier, not the time alignment.** The planted-input checks (push_atlas F, s200) prove a
   model can find a signal built from the label. They do not prove that the features and the label line up in time: a
   label shifted by a minute would still let a planted input be found. `cross_market_reveal.py`'s tick-grid bounce on
   Euro Stoxx / silver (s224) does act as a real positive control for that pipeline. `push_atlas.py`, `chart_net.py` and
   `trend_continue.py` should each show a known short-horizon effect (for example the 1-2 s mid reversal) before their
   nulls are read. I expect the nulls to stand; it is cheap insurance.

6. **Most click-level tests had low power, and the leans are chance-sized.** With <= 70 clicks, "his side agrees X%,
   Holm 1.00" means "cannot tell", as s208 says (power for a 62% habit is ~28%). Over ~230 sections and thousands of
   cells, a handful of 60-67% leans (NASDAQ ahead of the S&P at 60 s, fading the 5-minute stretch, a calm last minute,
   S1 / S2) is what chance alone produces. The market-level tests, on 10^5-10^6 moments, are the strong evidence, and they
   are consistently 49-51%. Read the case on those, not on the leans.

7. **Two clock choices used a slightly circular criterion** (s164, s183). Clocks were chosen partly by "market move over
   each hold vs points banked", which favours offsets where the market went his way. It is harmless here, because the
   whole-hour alternatives miss the price-level fit by 26-36 points. But clocks should be chosen by price-level fit alone,
   and the notes should say so.

8. **Gaps in data coverage** (no change to the verdict). A CME depth-and-trades model at market scale exists only on 31
   windows (22.7 h, `his_cme_scan.py`, AUC 0.521). That matters little, because the CME book and tape at his clicks are
   ordinary down to 100 ms (s63, s168, s207), and a single feature carrying an 87% edge would show even on 44 clicks.

**What I checked and found sound.** The trade table and clocks (fill prices fit the market at +0.5 s, s190). The race code
(`his_decompose.race`): my rebuild matches it within a point. The controls: same-sitting, same-side controls (53%) are the
right null, and since they share his sitting's drift they are, if anything, conservative. Day clustering: 22 of 23 days.
The forward record (21 of 24). The fill checks (s196, s230: no stale-quote edge).

## B. Hypotheses never tested, or tested badly

Ranked by plausibility, with whether data on disk can test them.

1. **He anticipates an imminent burst of order flow from a source outside public data** (plausibility high; partly testable
   on disk). The evidence for it: a fixed size in points (C1); a ~90-s temporary push that half-reverses (C2, s141); the
   move begins at his click with nothing before it (C3, s168); his pushes look like any push that continues (s222); it
   works on NASDAQ and on calm metal days (s223); and his first trade of a sitting is as good as the later ones (s44). Two
   checks on disk:
   (a) a **metaorder fingerprint** on the 31 CME windows: trade-sign run lengths and sign autocorrelation by trade COUNT in
   the 0-90 s after his click, against path-matched continuing pushes. s222 compared volume shares by lot size, not sign
   persistence, so this is new;
   (b) a **registered forward test** on his new trades: excess flat in points across volatility terciles, and a 90-240 s
   give-back on trades with m90 >= 7 against matched market moves.
   A sub-case: a shared external trigger that fires at bar close. The tight 10-16 s delay after the 1-minute close in
   January-August (s73: median 14 s) looks more like an alert plus a human reaction than an open-ended chart read, and it
   vanished later (s108, s208: 4 of 24 forward). That fits a change of source or setup. It cannot be tested further with
   market data.

2. **He perceives something in the price itself that the Exness 1-s grid does not show** (plausibility low; mostly tested).
   The models score 0.50 on the 1-s grid (s218, s229, s231, s232), the CME book and tape at his clicks are ordinary down to
   100 ms, and his broker's quotes equal the market (s191). In the 14 December sitting he traded 9 times in 14 minutes,
   flipped six times and won 8 of 9 races, while the best model is ~52% even on its surest 1%. A rare-pattern explanation
   does not fit someone who is right that often inside a busy sitting.

3. **A slower-moving input sets the side and the minute picks the entry** (low; tested). The hour oracle (s120) and
   cross-market drivers (s122, s197) rule it out, and the "right an hour later" lean failed forward (s208).

4. **A recording or clock artifact** (very low). Fill prices, ticket order, the race from +2 s, and my independent rebuild
   all agree.

## C. Checks I ran (predictions recorded in the script docstrings before each run)

| check | prediction | result | verdict |
|---|---|---|---|
| C1: excess vs volatility terciles (`ir_checks.py`) | flat in points, falling in X units (55%) | excess90 +6.6 / +7.6 / +10.2 pts; /X 1.30 / 1.02 / 0.71; scaled race 95.7 / 81.8 / 68.2% (controls 52-53%); slope of excess/X on X -0.044 (se 0.034) | right in direction, not significant |
| C2: 90 -> 600 s give-back vs matched market (`ir_c2.py`) | him below matched by >= 1.5 pts (45%) | 90->600: -2.6 (se 3.9), median +0.4: **not confirmed**. 90->240 (added before the run): -5.1 (se 2.4), matched market -0.05; also matched on m30: -2.0 (se 1.8) | 600 s: null; 240 s: borderline |
| C2b: post-hoc subsets (`ir_c2b.py`) | none | pushes with m90 >= 7 (n 34): median -6.6, trim20 -4.8, Wilcoxon p 0.037, 71% below; m90 < 7: median -0.6, p 0.85 | post hoc; register forward |
| C3: 1-s path around the click (`ir_checks.py`) | starts within 0-2 s, nothing before (70%) | -10 s: -1.48 (se 0.97), -5 s: -0.76, -1 s: 0.0, +1 s: +0.52, +5 s: +1.57, +10 s: +2.26; controls ~0 | right; docs need fixing (A4) |

## D. Bottom line

**Best explanation.** At his click he knows that a short burst of one-sided order flow is about to arrive: someone's
buying or selling, worth about 7-10 NQ points over the next ~90 s, which then partly reverses. That knowledge comes from
an input that is not in any public market data recorded here. It is information about other traders' orders, not a
reading of the chart. The pieces that fit: a fixed size in points, temporary impact, a start exactly at his click, an
ordinary-looking tape, working on more than one instrument, and fading as noise grows.

**Confidence:**
- about 60% for flow anticipation from an outside input;
- about 15% for a genuine perceptual read that the 1-s quote grid cannot capture;
- about 15% for a mix (a skilled read of a source that also moves the market);
- about 10% for something not yet imagined.

Pure public-chart reading is very unlikely given the 0.50 models on 10^5-10^6 moments.

**The single most useful next step.** Stop testing chart, tape and cross-market STATES at the click. They cannot see a flow
that has not started, and that family is exhausted. Instead, freeze two predictions for his next trades and score them
with the existing forward scorers:

1. his excess at 90 s is flat in points across volatility terciles;
2. on trades with m90 >= 7, the 90->240 s change sits below market moves matched on size and volatility.

In parallel, run the metaorder-fingerprint test (sign persistence by trade count) on the 31 CME windows on disk. If both
hold up, the right conclusion is that his side comes from flow information outside public data, and that no bot built on
public feeds can reproduce it. The research on his side can then close with a clear reason rather than another null.
