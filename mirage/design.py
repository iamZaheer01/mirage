"""Design a better rule on the open countries only.

Every rule is turned into one number per season (low means bad) and pays in the worst 1 year in 5 of it.
Scores always come from countries the rule was not chosen or fitted on.
"""

import json
import warnings
from pathlib import Path

import numpy as np
import polars as pl
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge

from mirage import harvests, rain
from mirage.insure import payout, season_months

RESULT = Path("docs/results/design.json")
SEASON = ["fnid", "planting_month", "harvest_month"]


def month_table(rain_years: np.ndarray, planting: int, harvest: int) -> np.ndarray:
    """(years, months of the season), in season order; the first row is NaN if planting is a year earlier."""
    columns = []
    for back, month in season_months(planting, harvest):
        column = rain_years[:, month - 1]
        columns.append(np.concatenate([[np.nan], column[:-1]]) if back else column)
    return np.stack(columns, axis=1)


def rank(values: np.ndarray) -> np.ndarray:
    """Place of each year among the region's own years, 0 (lowest) to 1; ties share a place."""
    out = np.full(len(values), np.nan)
    known = ~np.isnan(values)
    v = values[known]
    below = (v[:, None] > v[None, :]).sum(1)
    equal = (v[:, None] == v[None, :]).sum(1)
    out[known] = (below + (equal - 1) / 2) / max(len(v) - 1, 1)
    return out


def capped(months: np.ndarray, cap: float) -> np.ndarray:
    """Season total where rain beyond `cap` times that month's usual amount counts for nothing."""
    return np.minimum(months, cap * np.nanmedian(months, axis=0)).sum(axis=1)


def peak(months: np.ndarray, count: int) -> np.ndarray:
    """Only the `count` months in a row that are normally the wettest of the season."""
    usual = np.nanmedian(months, axis=0)
    count = min(count, len(usual))
    sums = [usual[i : i + count].sum() for i in range(len(usual) - count + 1)]
    start = int(np.argmax(sums))
    return months[:, start : start + count]


def thirds(months: np.ndarray) -> list[np.ndarray]:
    """Early, middle and late part of the season."""
    return [part.sum(axis=1) for part in np.array_split(months, 3, axis=1)]


def simple_rules(months: np.ndarray) -> dict[str, np.ndarray]:
    usual = np.nanmedian(months, axis=0)
    wet = usual > 0.05 * usual.sum()
    share = months[:, wet] / usual[wet]
    rules = {"total": months.sum(axis=1)}
    for cap in (0.75, 1.0, 1.25, 1.5):
        rules[f"capped_{cap}"] = capped(months, cap)
    for count in (2, 3, 4):
        rules[f"peak_{count}"] = peak(months, count).sum(axis=1)
        rules[f"peak_{count}_capped"] = capped(peak(months, count), 1.0)
    rules["worst_month"] = share.min(axis=1)
    rules["early"], rules["middle"], rules["late"] = thirds(months)
    return rules


class Lab:
    """All open-country seasons, with every simple rule's number worked out once."""

    def __init__(self, rows: pl.DataFrame, fnid: np.ndarray, years: np.ndarray, table: np.ndarray):
        place = {name: i for i, name in enumerate(fnid)}
        keys = rows.select([*SEASON, "country"]).unique().sort(SEASON)
        self.keys = list(keys.iter_rows())
        self.years = years
        position = {key[:3]: i for i, key in enumerate(self.keys)}
        self.row_key = np.array([position[k] for k in rows.select(SEASON).iter_rows()])
        self.row_year = rows["harvest_year"].to_numpy() - years[0]
        self.country = rows["country"].to_numpy()
        self.year = rows["harvest_year"].to_numpy()
        self.record = rows["record"].to_numpy()
        self.failed = rows["failed"].to_numpy()
        self.loss = rows["loss"].to_numpy()
        values: dict[str, list] = {}
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", RuntimeWarning)
            for region, planting, harvest, _ in self.keys:
                months = month_table(table[place[region]], planting, harvest)
                for name, value in simple_rules(months).items():
                    values.setdefault(name, []).append(value)
        self.index = {name: np.array(v) for name, v in values.items()}
        self.ranks = {name: np.array([rank(v) for v in m]) for name, m in self.index.items()}
        owner = np.array([key[3] for key in self.keys])
        for name in ("total", "capped_1.0"):
            wide = np.zeros_like(self.ranks[name])
            for c in np.unique(owner):
                wide[owner == c] = self.ranks[name][owner == c].mean(axis=0)
            self.ranks[f"{name}_country"] = np.array([rank(v) for v in wide])
            for share in (0.25, 0.5, 0.75, 1.0):
                mixed = (1 - share) * self.ranks[name] + share * wide
                self.index[f"{name}_mix{share}"] = mixed
                self.ranks[f"{name}_mix{share}"] = np.array([rank(v) for v in mixed])

    def paid(self, index: np.ndarray) -> np.ndarray:
        """Payout for every harvest row, from a (season keys, years) table of numbers."""
        return np.array([payout(v) for v in index])[self.row_key, self.row_year]

    def features(self) -> np.ndarray:
        names = ["early", "middle", "late", "total", "capped_1.0", "worst_month", "peak_3", "total_country"]
        return np.stack([self.ranks[n] for n in names], axis=-1)

    def learned(self, kind: str, leave_out: set[str]) -> np.ndarray:
        """Fit harvest loss on the other countries; return minus the predicted loss for every season."""
        table = self.features()
        use = ~np.isin(self.country, list(leave_out))
        x = table[self.row_key[use], self.row_year[use]]
        target = np.clip(self.loss[use], -1, 1)
        names, code, size = np.unique(self.country[use], return_inverse=True, return_counts=True)
        weight = 1 / size[code]
        if kind == "parts":  # how much early, middle and late rain matter: three numbers
            x, table = x[:, :3], table[..., :3]
            model = Ridge(alpha=1e-3)
        elif kind == "linear":
            model = Ridge(alpha=1e-2)
        else:  # a flexible model, to see how much any rule on this rainfall could catch
            model = HistGradientBoostingRegressor(
                max_iter=150, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=150, random_state=0
            )
        model.fit(x, target, sample_weight=weight / weight.mean())
        known = ~np.isnan(table).any(axis=-1)
        out = np.full(known.shape, np.nan)
        out[known] = -model.predict(table[known])
        return out


def missed_by_country(lab: Lab, paid: np.ndarray, names: list[str]) -> np.ndarray:
    return np.array([(paid[lab.failed & (lab.country == c)] == 0).mean() for c in names])


def open_lab() -> Lab:
    with np.load(rain.OUT) as saved:
        return Lab(harvests.load(locked=False), saved["fnid"], saved["years"], saved["rain"])


def choose(lab: Lab, paid: dict[str, np.ndarray], names: list[str]) -> str:
    """The rule that misses least on these countries, in total and with each country equal."""
    mine = lab.failed & np.isin(lab.country, names)
    score = {r: (p[mine] == 0).mean() + missed_by_country(lab, p, names).mean() for r, p in paid.items()}
    return min(score, key=score.get)


def gain_range(lab: Lab, old: np.ndarray, new: np.ndarray, draws: int = 4000) -> list[float]:
    """95% range of the drop in miss rate, redrawing whole country-years, both rules on the same draw."""
    label = np.char.add(lab.country[lab.failed].astype(str), lab.year[lab.failed].astype(str))
    _, code = np.unique(label, return_inverse=True)
    size = np.bincount(code)
    drop = np.bincount(code, (old[lab.failed] == 0) * 1.0 - (new[lab.failed] == 0) * 1.0)
    pick = np.random.default_rng(5).integers(0, len(size), (draws, len(size)))
    return [float(v) for v in np.quantile(drop[pick].sum(1) / size[pick].sum(1), [0.025, 0.975])]


def judge(lab: Lab, simple: dict[str, np.ndarray], kinds: tuple[str, ...]) -> tuple[dict, dict]:
    """Score every rule, plus the rule picked for each country without looking at that country."""
    countries = sorted(set(lab.country))
    enough = [c for c in countries if lab.failed[lab.country == c].sum() >= 10]
    blind, picks = np.full(len(lab.country), np.nan), {}
    for c in countries:
        picks[c] = choose(lab, simple, [e for e in enough if e != c])
        mine = lab.country == c
        blind[mine] = simple[picks[c]][mine]
    paid = {**simple, "chosen_blind": blind}
    for kind in kinds:
        out = np.full(len(lab.country), np.nan)
        for c in countries:
            mine = lab.country == c
            out[mine] = lab.paid(lab.learned(kind, {c}))[mine]
        paid[f"learned_{kind}"] = out

    report = {"failures": int(lab.failed.sum()), "rules": {}, "picked_for_each_country": picks}
    good = lab.loss <= 0
    for name, p in paid.items():
        if np.isnan(p).any():
            raise ValueError(f"{name} has no payout for some harvests")
        report["rules"][name] = {
            "missed": float((p[lab.failed] == 0).mean()),
            "missed_countries_equal": float(missed_by_country(lab, p, enough).mean()),
            "gain_range95": gain_range(lab, paid["total"], p),
            "pays": float((p > 0).mean()),
            "paid_in_good_seasons": float((p[good] > 0).mean()),
        }
    return report, paid


def show(report: dict) -> None:
    print(f"{'rule':24s}{'missed':>8s}{'equal':>8s}{'pays':>7s}{'good':>7s}   range of gain")
    for name, r in sorted(report["rules"].items(), key=lambda kv: kv[1]["missed"]):
        low, high = r["gain_range95"]
        print(
            f"{name:24s}{r['missed']:8.3f}{r['missed_countries_equal']:8.3f}{r['pays']:7.3f}"
            f"{r['paid_in_good_seasons']:7.3f}   {low:+.3f} to {high:+.3f}"
        )
    print({k: v for k, v in report.items() if k != "rules"})


def main() -> None:
    lab = open_lab()
    simple = {name: lab.paid(index) for name, index in lab.index.items()}
    report, _ = judge(lab, simple, ("parts", "linear", "flexible"))
    place = lab.ranks["total"][lab.row_key, lab.row_year]
    report["failures_in_wetter_than_usual_seasons"] = float((place[lab.failed] > 0.5).mean())
    report["same_for_severe"] = float((place[lab.loss >= harvests.SEVERE] > 0.5).mean())
    report["all_seasons_wetter_than_usual"] = float((place > 0.5).mean())
    RESULT.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    show(report)


if __name__ == "__main__":
    main()
