# The final test

Run once, on 2 January 2027, on 12 countries kept unseen until then: Benin, Chad, Ghana, Lesotho, Malawi,
Mauritania, Niger, Senegal, South Africa, Sudan, Togo and Zimbabwe. Both questions were fixed beforehand in
`PLAN.md`. Numbers: `docs/results/locked.json`. `python -m mirage.final --locked` refuses to run again.

## 1. Does the main finding hold? Mostly, but the insurance did better here

| Crop failures where the contract paid nothing | Countries used for design | Unseen countries |
|---|---|---|
| All failures | 69.6% of 3,074 (range 64 to 75) | **61.7% of 2,829** (range 55 to 69) |
| Severe failures, half the crop or more | 66.5% of 1,469 | 54.7% of 1,253 |
| At least half the country's records failed | 47.9% of 265 | 43.4% of 895 |
| If it had paid in random years | 80.7% | 79.0% |

Across all 24 countries together: 3,884 of 5,903 failures, 65.8%, against 79.9% by luck.

The average with every country counted equally is 69.0% in the first half (luck 79.8%) and 67.3% in the unseen
half (luck 82.3%). The unseen half looks better in the table mainly because of Malawi and Niger, where the
insurance did well and failures are many: without those two it is 69.6%.

In seasons when the harvest was normal or better, it still paid 15% of the time in both halves.

The two other designs, over all failures:

| Paid nothing | Countries used for design | Unseen countries |
|---|---|---|
| Driest three months in a row, 1 in 5 years | 71.5% (luck 78.2%) | 68.5% (luck 78.5%) |
| Whole season, 1 in 10 years | 82.1% (luck 90.2%) | 77.1% (luck 88.5%) |

Neither beat its own luck by as much as the main contract did.

Countries differ a great deal: 38% missed in Malawi, 85% in Benin, where luck alone would miss 85%.

## 2. Does plant health catch country-wide failures better than rain? No

| Country-wide failures missed | Rain | Plant health | Improvement, 95% range |
|---|---|---|---|
| Countries where the lead was found | 47.9% | 28.7% | 14 to 23 points better |
| Unseen countries | 43.6% | 48.8% | 12 points worse to 3 better |

Rain misses 43.6% here and 43.4% in the first table because this comparison leaves out harvests without
satellite data (844 country-wide failures instead of 895).

Plant health was judged on the order of the years and rain on its actual millimetres, which the plan did not
spell out. Judging plant health on its actual values too gives 30.2% and 48.6% instead of 28.7% and 48.8%, so
the answer is the same either way.

The lead disappeared. It had looked solid, with a range well clear of zero, but it was found by searching
through results and rested on 10 country-years. This is why some countries were locked away.

(Plant health paid slightly less often here, in 18.4% of seasons against 20.4% for rain. That works against
it a little, and the rule was fixed, so the answer stands.)

## Added afterwards: do the season months matter?

HarvestStat's authors note that the planting and harvest months tell seasons apart and are not the real
growing dates. This was missed when the plan was written. So the rain season was moved and the main contract
counted again over all 5,903 failures (`python -m mirage.check_seasons`, `docs/results/seasons.json`):

| Rain season | Paid nothing |
|---|---|
| As published | 65.8% |
| Starts a month later | 67.3% |
| Ends a month earlier | 65.1% |
| Both | 66.8% |

The share stays in the range 65% to 67%, against about 80% by luck. True local growing dates could still give a
different answer in some places.
