# Mirage

[![Tests](https://github.com/iamZaheer01/mirage/actions/workflows/site.yml/badge.svg?branch=main)](https://github.com/iamZaheer01/mirage/actions/workflows/site.yml)

**When a harvest really failed in Africa, would drought insurance have paid?**

**[Open the live map](https://iamzaheer01.github.io/mirage/)** and check any of 716 regions, 1982 to 2024.

Many insurance schemes for farmers never look at the harvest. They pay when rainfall is low. That is cheap and
fast, but a crop can fail while the rain number looks fine, and then the farmer gets nothing. Mirage measures how
often that happens, using real harvest records and real rainfall.

![Maize in Mwense, Zambia, in 1998: 90% of the crop was lost in one of the wettest years, so the insurance paid
nothing](docs/map.jpg)

## Result

The insurance tested here is a typical contract: it pays when a region's season is among its driest 1 in 5 years. It
is worked out from rainfall records. No real policies or payments are used.

| Crop failures that got nothing | Countries used for design | Countries kept unseen | Random years |
|---|---|---|---|
| All failures | 69.6% of 3,074 | **61.7% of 2,829** | about 80% |
| Severe failures, half the crop or more | 66.5% of 1,469 | 54.7% of 1,253 | about 80% |

Across all 24 countries it would have paid nothing in **3,884 of 5,903 failures, about two in three**. So the rain number does
carry information, but far less than a farmer would hope. The 95% range on the unseen countries is 55% to 69%.

## What didn't work

- **25 smarter rainfall rules**, three of them learned by a model. None was clearly better once it was chosen
  without seeing the country it was tried on.
- **Satellite plant health.** It looked like a real discovery: for country-wide failures it cut the misses from 48%
  to 29%. On the unseen countries it did slightly worse than rain, 49% against 44%. The unseen half existed to
  catch exactly this.

Both stories, with numbers, are in [the design notes](docs/DESIGN.md) and [the final test](docs/FINAL.md).

## How it was kept honest

- The rules were [written down](docs/PLAN.md) before any rainfall was compared with a harvest. Later changes are
  listed there with reasons.
- Every second country was locked away and tested once, at the end. The program refuses to run that test again.
- Rainfall from a wrong, random year brings the misses back to about 79%, as it should.
- Neighbouring regions share the same drought, so ranges are drawn from whole country-years, not single regions.

## Limits

- Pests, war, floods and prices also ruin harvests. This insurance isn't meant to cover those, and the data doesn't
  say which cause it was.
- Harvests are regional averages. A single farm can do much better or worse.
- The harvest data's planting and harvest months tell seasons apart but aren't exact growing dates. Moving the rain
  season by a month, in a check added after the final test, gives 65% to 67% unpaid, against 66% as published.
- Only maize, sorghum and millet. Records are thinner before 1997 and after 2017.

## Run it

Needs Python 3.11 or newer. The tests and the map work straight away, with no downloads:

```
python -m venv .venv
.venv\Scripts\activate            # on Mac or Linux: source .venv/bin/activate
pip install -e ".[dev]"
python -m pytest
node --test tests/site.test.mjs
python -m http.server 8791 --directory web
```

Then open http://localhost:8791.

To repeat the study, put `hvstat_africa_data_v1.2.csv` and `hvstat_africa_boundary_v1.2.gpkg` from
[HarvestStat Africa](https://github.com/HarvestStat/HarvestStat-Africa/tree/main/public) in `data/raw/harvest`, then:

```
python -m mirage.fetch_rain 1981 2024    # 528 maps, 2.6 GB, a few hours because the server allows one at a time
python -m mirage.fetch_green             # satellite plant health
python -m mirage.rain                    # average the rain over each region
python -m mirage.study                   # the main result, first 12 countries
python -m mirage.design                  # the smarter rainfall rules
python -m mirage.design_green            # satellite plant health
python -m mirage.final                   # rehearse the final test on the first 12 countries
python -m mirage.check_seasons           # does moving the season by a month matter?
python -m mirage.export_site             # rebuild the map's data
```

## Data

- Harvests: [HarvestStat Africa 1.2](https://github.com/HarvestStat/HarvestStat-Africa), MIT licence. Lee, D.,
  Anderson, W., Chen, X. et al. Sci Data 12, 690 (2025), [doi.org/10.1038/s41597-025-05001-z](https://doi.org/10.1038/s41597-025-05001-z)
- Rain: [CHIRPS 3.0](https://www.chc.ucsb.edu/data/chirps3), Climate Hazards Center, UC Santa Barbara, public domain
- Plant health: [NOAA STAR](https://www.star.nesdis.noaa.gov/smcd/emb/vci/VH/index.php)

The code is under the [MIT licence](LICENSE). Notices for the data in the map are in
[SOURCES.txt](web/data/SOURCES.txt). This is a student research project, not insurance advice.
