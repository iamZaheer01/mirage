"""The insurance: turn monthly rainfall into a season number, and decide whether it pays."""

import numpy as np


def season_months(planting: int, harvest: int) -> list[tuple[int, int]]:
    """Months from planting up to the month before the harvest ends, as (years before harvest, month).

    Planting in November with a May harvest gives November and December of the year before,
    then January to April. A harvest in the planting month a year later covers twelve months.
    """
    months, month = [], planting
    while month != harvest or not months:
        months.append(month)
        month = month % 12 + 1
    crosses = harvest <= planting
    return [(1 if crosses and m >= planting else 0, m) for m in months]


def season_rain(rain: np.ndarray, planting: int, harvest: int, shape: str = "total") -> np.ndarray:
    """One number per harvest year from a (years, 12) table; NaN where the season started before the table.

    shape "total" adds the whole season; "driest3" takes its driest three months in a row.
    """
    stack = []
    for back, month in season_months(planting, harvest):
        column = rain[:, month - 1]
        stack.append(np.concatenate([[np.nan], column[:-1]]) if back else column)
    months = np.stack(stack, axis=1)
    if shape == "total":
        return months.sum(axis=1)
    if shape == "driest3":
        if months.shape[1] < 3:
            return months.sum(axis=1)
        runs = np.stack([months[:, i : i + 3].sum(axis=1) for i in range(months.shape[1] - 2)], axis=1)
        return runs.min(axis=1)
    raise ValueError(shape)


def payout(rain: np.ndarray, start: float = 0.20, full: float = 0.05) -> np.ndarray:
    """Share of the cover paid each year (0 to 1), each year judged only against all the other years.

    Nothing above the `start` quantile, everything at or below the `full` quantile, sliding in between.
    """
    out = np.full(len(rain), np.nan)
    known = np.flatnonzero(~np.isnan(rain))
    value, n = rain[known], len(known)
    others = np.tile(value, (n, 1))[~np.eye(n, dtype=bool)].reshape(n, n - 1)
    begin, end = np.quantile(others, [start, full], axis=1)
    # On the line itself the contract is triggered, so it pays a token amount, never zero.
    sliding = np.maximum((begin - value) / np.maximum(begin - end, 1e-12), 1e-6)
    out[known] = np.where(value > begin, 0.0, np.where(value <= end, 1.0, sliding))
    return out
