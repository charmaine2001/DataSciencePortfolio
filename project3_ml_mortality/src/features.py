import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)

FEATURE_COLUMNS = [
    "vax_rate",
    "fully_vax_rate",
    "median_age",
    "gdp_per_capita",
    "population_density",
    "human_development_index",
    "stringency_index",
    "hospital_beds_per_thousand",
]

TARGET_COLUMN = "death_rate"

MISSING_THRESHOLD = 0.30

AFRICA_COUNTRIES = {
    "Zimbabwe", "South Africa", "Nigeria", "Kenya", "Ethiopia", "Egypt",
    "Ghana", "Tanzania", "Uganda", "Rwanda", "Mozambique", "Zambia",
    "Botswana", "Malawi", "Angola", "Senegal", "Morocco", "Tunisia",
    "Cameroon", "Ivory Coast", "Algeria", "Sudan", "Libya", "Somalia",
    "Madagascar", "Namibia", "Eswatini", "Lesotho", "Djibouti", "Eritrea",
    "Gabon", "Congo", "Democratic Republic of Congo", "Equatorial Guinea",
    "Central African Republic", "Chad", "Niger", "Mali", "Burkina Faso",
    "Guinea", "Sierra Leone", "Liberia", "Togo", "Benin", "Mauritania",
    "Gambia", "Guinea-Bissau", "Cape Verde", "Sao Tome and Principe",
    "Comoros", "Mauritius", "Seychelles", "South Sudan", "Burundi",
    "Zimbabwe",
}


def _compute_fully_vax_rate(df: pd.DataFrame) -> pd.DataFrame:
    if "fully_vax_rate" not in df.columns:
        if "people_fully_vaccinated" in df.columns and "population" in df.columns:
            with np.errstate(divide="ignore", invalid="ignore"):
                df["fully_vax_rate"] = np.where(
                    df["population"].notna() & (df["population"] > 0),
                    df["people_fully_vaccinated"] / df["population"] * 100,
                    np.nan,
                )
        else:
            df["fully_vax_rate"] = np.nan
    return df


def build_country_snapshot(df: pd.DataFrame) -> pd.DataFrame:
    """Build one row per country at peak infection (max total_cases).

    Strategy:
    - Compute derived feature columns that may be missing.
    - Select the row with the highest total_cases for each country.
    - For time-invariant features (age, GDP, HDI, hospital beds), fill from any
      available row rather than relying solely on the peak row.
    - For stringency_index, use the country-level mean across all dates.
    - Drop countries with more than MISSING_THRESHOLD fraction of features missing.
    - Drop countries with a missing target (death_rate).
    """
    df = df.copy()
    df = _compute_fully_vax_rate(df)

    valid = df[df["total_cases"].notna() & (df["total_cases"] > 0)]

    snapshot = (
        valid.sort_values("total_cases", ascending=False)
        .groupby("location", as_index=False)
        .first()
    )

    static_features = [
        "median_age",
        "gdp_per_capita",
        "human_development_index",
        "hospital_beds_per_thousand",
        "population_density",
    ]
    for feat in static_features:
        if feat in df.columns and feat in snapshot.columns:
            first_valid = df[df[feat].notna()].groupby("location")[feat].first()
            snapshot[feat] = snapshot["location"].map(first_valid).combine_first(snapshot[feat])

    if "stringency_index" in df.columns:
        mean_stringency = df.groupby("location")["stringency_index"].mean()
        snapshot["stringency_index"] = snapshot["location"].map(mean_stringency)

    keep_cols = ["location", "continent"] + [TARGET_COLUMN] + FEATURE_COLUMNS
    available = [c for c in keep_cols if c in snapshot.columns]
    snapshot = snapshot[available].copy()

    rows_in = len(snapshot)

    feature_cols_present = [c for c in FEATURE_COLUMNS if c in snapshot.columns]
    n_features = len(feature_cols_present)

    if n_features > 0:
        missing_frac = snapshot[feature_cols_present].isna().mean(axis=1)
        dropped_missing = (missing_frac > MISSING_THRESHOLD).sum()
        snapshot = snapshot[missing_frac <= MISSING_THRESHOLD].copy()
        logger.info(
            "Dropped %d countries exceeding %.0f%% missing-feature threshold",
            dropped_missing,
            MISSING_THRESHOLD * 100,
        )

    dropped_target = snapshot[TARGET_COLUMN].isna().sum()
    snapshot = snapshot[snapshot[TARGET_COLUMN].notna()].copy()
    if dropped_target:
        logger.info("Dropped %d countries with missing target (%s)", dropped_target, TARGET_COLUMN)

    rows_out = len(snapshot)
    logger.info(
        "build_country_snapshot — rows in: %d, rows out: %d (total dropped: %d)",
        rows_in,
        rows_out,
        rows_in - rows_out,
    )

    for col in feature_cols_present:
        n_missing = snapshot[col].isna().sum()
        pct = 100.0 * n_missing / max(rows_out, 1)
        logger.info("  Feature '%s': %d missing (%.1f%%)", col, n_missing, pct)

    return snapshot.reset_index(drop=True)


def get_feature_columns() -> list:
    return list(FEATURE_COLUMNS)


def get_target_column() -> str:
    return TARGET_COLUMN


def flag_africa_zimbabwe(snapshot: pd.DataFrame) -> pd.Series:
    """Return a Series of labels: 'Zimbabwe', 'Africa', or 'Other' per row."""
    labels = pd.Series("Other", index=snapshot.index)
    if "continent" in snapshot.columns:
        africa_mask = snapshot["continent"].str.lower().str.contains("africa", na=False)
        labels[africa_mask] = "Africa"
    if "location" in snapshot.columns:
        loc_africa = snapshot["location"].isin(AFRICA_COUNTRIES)
        labels[loc_africa] = "Africa"
        zim_mask = snapshot["location"] == "Zimbabwe"
        labels[zim_mask] = "Zimbabwe"
    return labels
