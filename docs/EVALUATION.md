# Does the 70% schedule help? A simulation

**Everything here is simulated. No student took part, and none of it is evidence that StillKnows helps anyone learn.** It tests the scheduling rule before students see it.

## Bottom line

**With a known quiz date, the current scheduler usually does not beat simple alternatives.** It reviews when forecast recall falls to 70% and ignores the quiz date. With five practices it typically finishes within the first three days of a two-week window, while the other schedules are still practising on day 14.

It does better when each schedule is timed from its own last practice, though not for every simulated learner.

## Setup

- 500 simulated students, 6 skills each, **the same number of practices per skill** under every schedule.
- **Cram:** all on the evening of day 14. **Even:** equal gaps over days 0 to 14. **Expanding:** gaps that double, over days 0 to 14. **70% scheduler:** the app's review rule; a review that would fall after day 14 is moved to day 14.
- Schedules see only answers, confidence and response time. The score is the simulated learner's true chance of recall.
- To avoid grading our model with itself, most learners below forget or learn differently from it. All learner settings are made up.

## Five practices, tested after a quiz on day 14

Percent recalled, **7 days / 28 days** after the quiz. Higher is better.

| Simulated learner | Cram | Even | Expanding | 70% scheduler |
|---|---|---|---|---|
| Follows our own model (circular; sanity check) | 1 / 0 | 0 / 0 | 4 / 2 | 3 / 1 |
| Power-law forgetting | 30 / 16 | 23 / 13 | 27 / 15 | 24 / **17** |
| Activation memory model (ACT-R style) | 27 / 11 | **44 / 27** | 40 / 25 | 25 / 16 |
| Mixed students, exponential forgetting | 14 / 2 | 14 / 8 | **23 / 12** | 14 / 6 |
| Mixed students, power-law forgetting | **35** / 19 | 28 / 17 | 30 / 18 | 27 / **20** |
| Spacing gives no extra learning | **64 / 19** | 1 / 0 | 6 / 1 | 19 / 5 |
| Slow forgetters | 66 / 41 | 69 / 46 | **70 / 47** | 52 / 39 |
| Fast forgetters | **12 / 6** | 5 / 2 | 5 / 3 | 7 / 5 |

**Where the scheduler loses**

- **On quiz day.** One day after the quiz it trails the best alternative in all eight rows, by 22 to 65 points.
- **Against cramming at 7 days.** Cramming scores higher in six rows and ties in one.
- **Against fixed spacing**, the comparison our planned trial uses. The better of the two fixed schedules beats it in six rows at 7 days and four at 28 days.

**Where it wins:** at 28 days it edges out every alternative for power-law forgetting, by about 1 point or less. That is too small to matter, and in the mixed-student case it is within simulation noise.

**Weakest third of mixed students** (power law, 7 / 28 days): cram 19 / 9, even 11 / 6, expanding 12 / 6, scheduler 13 / 9.

## Timed from each schedule's own last practice

This removes the advantage of having practised recently. It asks how long the memory lasts, not how a student does on a set date. Five practices, 7 days later:

| Simulated learner | Cram | Even | Expanding | 70% scheduler |
|---|---|---|---|---|
| Follows our own model | 1 | 0 | 4 | **9** |
| Power-law forgetting | 30 | 23 | 27 | **36** |
| Activation memory model | 27 | 44 | 40 | 44 |
| Mixed students, exponential | 14 | 14 | 23 | **29** |
| Mixed students, power law | 35 | 28 | 30 | **39** |
| Spacing gives no extra learning | **64** | 1 | 6 | 46 |
| Slow forgetters | 66 | 69 | **70** | 69 |
| Fast forgetters | 12 | 5 | 5 | 12 |

At 28 days the lead is weaker: the scheduler is clearly ahead only for the two power-law learners, and behind for the activation, mixed exponential, no-bonus and slow-forgetter learners.

## Other practice counts

With 3 or 8 practices, the scheduler again wins no row clearly at 7 days after the quiz. At that delay it trails the best alternative by up to 18 points (3 practices) and 22 points (8 practices).

## What we take from this

1. Do not claim the scheduler beats cramming or fixed spacing for a test on a set date.
2. The next version should take the quiz date into account, for example by holding one review back for it. This is not built.
3. Only a trial with students can show whether any schedule helps them.

**Limits:** each skill is scheduled alone, with exact review times and no dropout or session length limits. In the activation model, a wrong answer teaches as much as a right one. Rows where every score is near zero say little.

**Reproduce:** `.venv/Scripts/python scripts/eval/policy_sim.py` (seed 2026). It prints every table, including 95% intervals for simulation noise.
