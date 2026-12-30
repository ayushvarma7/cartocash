# Experiment report: would a change raise add-to-cart? (SIMULATED)

**This experiment is simulated.** No change was built or shown to anyone. Visitors come from a
generated event set, so the rates are not from any real shop. All figures: `results/experiment.json`.

## Plain-language summary

- To tell whether a change lifts the share of visitors who add something to their basket by one
  tenth (from about 6.1% to 6.7%), we need about 25,200 visitors in each group. At the traffic in
  this data that is about 47 days.
- When we ran the test with no change at all 2,000 times, it wrongly reported a winner 5.9% of the
  time. That is what a 5% rule should do.
- When we added the one-tenth lift on purpose, the test found it 78.8% of the time, close to the
  80% we planned for.
- If someone checks the results ten times along the way and stops at the first "significant" one,
  the chance of a false winner rises to 20.8%. Decide the end date first and read once.
- In one illustrative run, the changed group added to basket 0.8 points more often (range 0.4 to
  1.2 points).

**What we would do:** run for the full 47 days (seven whole weeks would be 49), check the group
sizes on day one, and read the result once at the end.

---

## Design

| Item | Choice |
|---|---|
| Unit of randomisation | Visitor |
| Assignment | SHA-256 of the visitor id, mixed with a hash of a salt; 50/50; deterministic |
| Metric | Share of visitors with at least one add-to-cart while observed |
| Minimum lift | 10% relative, chosen as the smallest worth acting on for this exercise |
| Significance | 5%, two-sided two-proportion z test |
| Power | 80% |
| Sample | 25,192 per arm (150,000 visitors available, 137 days) |

## Checks

| Check | Result |
|---|---|
| A/A false positive rate (2,000 salts) | 5.9%, 95% interval 4.9% to 7.0% |
| Achieved power with injected lift (2,000 runs) | 78.8%, 95% interval 77.0% to 80.5% |
| False positives with 10 looks (2,000 runs) | 20.8%, 95% interval 19.1% to 22.6% |
| Sample ratio, healthy split (74,991 / 75,009) | p = 0.96, no mismatch |
| Sample ratio, 3% of treatment dropped (74,991 / 72,759) | p < 0.00000001, mismatch |

## Illustrative readout

Control 1,509 of 25,192; treatment 1,705 of 25,192. Difference +0.78 points, 95% interval +0.35
to +1.20, p = 0.0004. The lift was injected, so this shows how to read a result, not a discovery.

## Method

Power runs take the first 25,192 visitors (by first visit) in each arm and turn a share of
non-converters in treatment into converters so that the expected rate rises by exactly 10%.
A/A runs use all visitors and change only the salt. Peeking looks at ten equally spaced points in
visitor arrival order and counts a run if any look is below 5%.

## Limits

- Simulated: a real change can affect returning visitors, time on site or basket size in ways this
  does not model.
- A visitor seen on two devices counts twice and may see both versions.
- Visitors who arrive late have less time to add to basket. A real test should use a fixed window
  per visitor.
- Novelty effects and weekly cycles argue for running whole weeks.
- One primary metric only. Testing several needs a correction.

The experiment metric is "visitor added to cart at least once" in any order. The funnel metric on the
dashboard is stricter (view first, then cart), so the two rates differ slightly.
