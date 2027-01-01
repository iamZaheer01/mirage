"""Satellite plant health: one number per season from NOAA's weekly province averages."""

import re
import unicodedata
from pathlib import Path

import numpy as np

from mirage.insure import season_months

FOLDER = Path("data/raw/green")
FIRST, LAST = 1981, 2024
MEASURES = {"green": 4, "heat": 5, "health": 6}  # columns VCI, TCI, VHI
ROW = re.compile(r"(\d{4}),\s*(\d+)," + r"\s*(-?[\d.]+)," * 4 + r"\s*(-?[\d.]+)")
CODES = {
    "Angola": "AGO", "Burkina Faso": "BFA", "Ethiopia": "ETH", "Kenya": "KEN", "Madagascar": "MDG",
    "Mali": "MLI", "Mozambique": "MOZ", "Nigeria": "NGA", "Somalia": "SOM", "South Sudan": "SSD",
    "Tanzania, United Republic of": "TZA", "Zambia": "ZMB", "Benin": "BEN", "Chad": "TCD", "Ghana": "GHA",
    "Lesotho": "LSO", "Malawi": "MWI", "Mauritania": "MRT", "Niger": "NER", "Senegal": "SEN",
    "South Africa": "ZAF", "Sudan": "SDN", "Togo": "TGO", "Zimbabwe": "ZWE",
}  # fmt: skip


# Harvest-region names that NOAA spells differently, or that were split off after its map was drawn.
OTHER_NAMES = {
    "Angola": {"Kuando Kubango": "Cuando Cubango", "Kuanza Norte": "Cuanza Norte",
               "Kuanza Sul": "Cuanza Sul"},
    "Burkina Faso": {"Comoe": "Komoé", "Komandjari": "Komondjari", "Noumbiel": "Poni"},
    "Ethiopia": {
        "Benishangul Gumuz": "Benshangul-Gumaz",
        "Gambela": "Gambela Peoples",
        "Harari": "Harari People",
        "SNNPR": "Southern Nations, Nationalities and Peoples",
        "Sidama": "Southern Nations, Nationalities and Peoples",
    },
    "Madagascar": {"Toliara": "Toliary"},
    "Mali": {"Tombouctou": "Timbuktu"},
    "Mozambique": {"Niassa": "Nassa"},
    "Nigeria": {"Nasarawa": "Nassarawa"},
    "Somalia": {
        "Lower Juba": "Jubbada Hoose",
        "Middle Juba": "Jubbada Dhexe",
        "Lower Shabelle": "Shabeellaha Hoose",
        "Middle Shabelle": "Shabeellaha Dhexe",
    },
    "Tanzania, United Republic of": {
        "Geita": "Mwanza", "Katavi": "Rukwa", "Njombe": "Iringa", "Simiyu": "Shinyanga",
    },
    "Benin": {"Atacora": "Atakora", "Couffo": "Kouffo"},
    "Chad": {"Barh el Gazel": "Kanem", "Sila": "Ouaddaï"},
    "Ghana": {
        "Ahafo": "Brong Ahafo", "Bono": "Brong Ahafo", "Bono East": "Brong Ahafo", "North East": "Northern",
        "Savannah": "Northern", "Oti": "Volta", "Western North": "Western",
    },
    "Malawi": {"Likoma": "Nkhata Bay", "Neno": "Mwanza"},
    "Niger": {"Tillaberi": "Tillabéry"},
    "Senegal": {"Kaffrine": "Kaolack", "Kedougou": "Tambacounda", "Sedhiou": "Kolda"},
    "South Africa": {"Free State": "Orange Free State"},
    "Sudan": {
        "Central Darfur": "Darfur", "East Darfur": "Darfur", "North Darfur": "Darfur",
        "South Darfur": "Darfur",
        "West Darfur": "Darfur", "North Kordofan": "Kordofan", "South Kordofan": "Kordofan",
        "West Kordofan": "Kordofan", "Gedaref": "Kassala", "Red Sea": "Kassala", "Gezira": "Blue Nile",
        "Sinnar": "Blue Nile", "White Nile": "Blue Nile", "River Nile": "Northern",
    },
    "Togo": {"Centrale": "Centre"},
    "Zambia": {"Chama": "Eastern", "Muchinga": "Northern"},
}  # fmt: skip
KENYA = {
    "Central": "Kiambu Kirinyaga Murang'a Nyandarua Nyeri",
    "Coast": "Kilifi Kwale Lamu Mombasa Taita_Taveta Tana_River",
    "Eastern": "Embu Isiolo Kitui Machakos Makueni Marsabit Meru Tharaka_Nithi",
    "Nairobi": "Nairobi",
    "North-Eastern": "Garissa Mandera Wajir",
    "Nyanza": "Homa_Bay Kisii Kisumu Migori Nyamira Siaya",
    "Rift Valley": "Baringo Bomet Elgeyo-Marakwet Kajiado Kericho Laikipia Nakuru Nandi Narok Samburu"
    " Trans_Nzoia Turkana Uasin_Gishu West_Pokot",
    "Western": "Bungoma Busia Kakamega Vihiga",
}
OTHER_NAMES["Kenya"] = {c.replace("_", " "): p for p, counties in KENYA.items() for c in counties.split()}


def plain(name: str) -> str:
    """Lower case, no accents, letters only, so that "Bié" and "Bie" meet."""
    text = unicodedata.normalize("NFKD", name)
    return "".join(c for c in text.lower() if c.isascii() and c.isalpha())


def province_name(text: str) -> str:
    return re.search(r"Province=\s*\d+:\s*(.*?),\s*from", text).group(1).strip()


def monthly(text: str) -> np.ndarray:
    """(measures, years, 12) averages of the weekly values; NaN where a month has no good week."""
    weeks = np.array([[float(v) for v in m] for m in ROW.findall(text)])
    year, week = weeks[:, 0].astype(int), weeks[:, 1].astype(int)
    day = np.minimum((week - 1) * 7 + 3, 364)
    month = np.searchsorted(np.cumsum([31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]), day, side="right")
    out = np.full((len(MEASURES), LAST - FIRST + 1, 12), np.nan)
    good = (weeks[:, 4] >= 0) & (year >= FIRST) & (year <= LAST)
    cell = (year[good] - FIRST) * 12 + month[good]
    count = np.bincount(cell, minlength=out[0].size)
    for i, column in enumerate(MEASURES.values()):
        total = np.bincount(cell, weeks[good, column], out[0].size)
        mean = np.divide(total, count, out=np.full(out[0].size, np.nan), where=count > 0)
        out[i] = mean.reshape(out[0].shape)
    return out


def season_green(table: np.ndarray, planting: int, harvest: int, part: str) -> np.ndarray:
    """Season average per harvest year from (years, 12); NaN if any month of it is missing."""
    columns = []
    for back, month in season_months(planting, harvest):
        column = table[:, month - 1]
        columns.append(np.concatenate([[np.nan], column[:-1]]) if back else column)
    months = np.stack(columns, axis=1)
    if part == "late":
        months = months[:, months.shape[1] // 2 :]
    return months.mean(axis=1)


def province_for(country: str, admin_1: str, admin_2: str, known: set[str]) -> str | None:
    """The NOAA province a harvest region lies in: the smaller area if NOAA has it, else the larger one."""
    other = {plain(k): plain(v) for k, v in OTHER_NAMES.get(country, {}).items()}
    for name in (plain(admin_2), plain(admin_1)):
        for candidate in (other.get(name), name):
            if candidate in known:
                return candidate
    return None


def load(countries: list[str]) -> dict[str, dict[str, np.ndarray]]:
    """country -> province -> (measures, years, 12)."""
    out = {}
    for country in countries:
        pages = [f.read_text(encoding="utf-8") for f in sorted(FOLDER.glob(f"{CODES[country]}_*.csv"))]
        out[country] = {plain(province_name(text)): monthly(text) for text in pages}
    return out
