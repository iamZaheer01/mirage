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

Countries differ a great deal: 38% missed in Malawi, 85% in Benin, where luck alone would miss 85%.

## 2. Does plant health catch country-wide failures better than rain? No

| Country-wide failures missed | Rain | Plant health | Improvement, 95% range |
|---|---|---|---|
| Countries where the lead was found | 47.9% | 28.7% | 14 to 23 points better |
| Unseen countries | 43.6% | 48.8% | 12 points worse to 3 better |

The lead disappeared. It had looked solid, with a range well clear of zero, but it was found by searching
through results and rested on 10 country-years. This is why some countries were locked away.

(Plant health paid slightly less often here, in 18.4% of seasons against 20.4% for rain. That works against
it a little, and the rule was fixed, so the answer stands.)
