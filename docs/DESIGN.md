# Trying to design a better rainfall rule

Open countries only, 3,074 crop failures. The locked countries were not touched.
Numbers: `docs/results/design.json`. Repeat with `python -m mirage.design`.

## What was tried

25 rules besides the plain season total, all paying in the worst 1 year in 5: capping each month's rain,
the normally wettest months only, the worst month, the early, middle or late season, mixing in the whole
country's rain, and three learned rules, including a flexible machine-learning model.

## What happened

| Rule | Paid nothing | Likely range of the improvement |
|---|---|---|
| Plain season total (the main contract) | 69.6% | |
| Best of all, picked with hindsight (capped rain, averaged over the country) | 66.2% | 3 points worse to 10 better |
| Best rule picked without seeing the country it is tried on | 68.4% | 4 points worse to 7 better |
| Flexible machine-learning model | 70.5% | 6 points worse to 4 better |

**No rule is clearly better, so none was chosen.** The main contract stays as it is.

## Why: the wall is the rainfall number, not the formula

- 38% of crop failures (35% of severe ones) came in seasons with *more* rain than usual for that region.
  No rule that pays for low season rain can catch those.
- Poor records explain part of it. Where a second crop in the same region and season also failed, the
  contract missed 65%. Where the other crop was fine, it missed 78%. This comparison was added after the
  results were seen, so it is a hint and not a planned test.

## What this does not show

- Only monthly rainfall, averaged over regions, was used. Daily rain, heat, soil moisture or satellite
  greenness might do better, and were not tried.
- A rule fitted to one place with local knowledge could beat these general ones there.

# Second round: adding satellite plant health

Open countries except South Sudan (NOAA's map has no names for it): 2,917 crop failures, all rules on the
same harvests. Numbers: `docs/results/design_green.json`. Repeat with `python -m mirage.design_green`.

| Rule | Paid nothing | Likely range of the improvement |
|---|---|---|
| Rain only (the main contract) | 69.6% | |
| Best rule picked without seeing the country it is tried on | 69.7% | 6 points worse to 5 better |
| Best with hindsight (plant health, second half of the season) | 66.2% | 2 points worse to 9 better |

**This fails the bar set in `PLAN.md`: no clear improvement overall.** The 66.2% is not even a fair win,
because that rule also paid more often (22.1% of seasons against 18.6%). Made to pay about as often as
rain (19.6%), it misses 69.6%, exactly the same.

In 21% of crop failures, rain and plant health were both better than usual. Neither signal saw those
failures coming.

## A lead, not a result

Looking inside the numbers afterwards, plant health did much better in one group: the 265 failures in
years when at least half of a country's records failed together.

| | Rain only | Plant health, paying about as often |
|---|---|---|
| Missed in country-wide failures | 47.9% | 28.7% |

It was never worse than rain in any of the 10 country-years (checked at the original payout rate), but this
was found by looking, after the results were known, and 10 events is very few. It counts only if it
appears again in countries that were never looked at.
