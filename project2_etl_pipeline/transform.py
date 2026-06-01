import pandas as pd
import numpy as np
from logger import setup_logger

logger = setup_logger(__name__)

_DEATHS_NUMERIC = [
    "total_cases", "new_cases", "total_deaths", "new_deaths",
    "icu_patients", "hosp_patients", "reproduction_rate",
    "median_age", "gdp_per_capita", "life_expectancy",
    "human_development_index", "population",
]

_VAX_NUMERIC = [
    "new_vaccinations", "total_vaccinations", "people_vaccinated",
    "people_fully_vaccinated", "total_boosters", "stringency_index",
    "population_density", "population", "hospital_beds_per_thousand",
]

_COMBINED_COLUMNS = [
    "location", "continent", "date", "population",
    "total_cases", "new_cases", "total_deaths", "new_deaths",
    "death_rate", "median_age", "gdp_per_capita", "life_expectancy",
    "human_development_index", "new_vaccinations", "total_vaccinations",
    "people_vaccinated", "people_fully_vaccinated", "total_boosters",
    "stringency_index", "population_density", "hospital_beds_per_thousand",
    "vax_rate",
]


def _cast_numeric(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def clean_deaths(df: pd.DataFrame) -> pd.DataFrame:
    rows_in = len(df)
    logger.info("clean_deaths — rows in: %d", rows_in)

    df = df.copy()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    continent_aggregates = df[df["continent"].isna()].copy()
    df = df[df["continent"].notna()].copy()
    logger.info(
        "Stripped %d continent-level aggregate rows; %d country rows remain",
        len(continent_aggregates),
        len(df),
    )

    df = _cast_numeric(df, _DEATHS_NUMERIC)

    df = df.drop_duplicates(subset=["location", "date"])

    df = df.sort_values(["location", "date"])
    for col in ["total_cases", "total_deaths"]:
        if col in df.columns:
            df[col] = df.groupby("location")[col].ffill()

    with np.errstate(divide="ignore", invalid="ignore"):
        df["death_rate"] = np.where(
            (df["total_cases"].notna()) & (df["total_cases"] > 0),
            df["total_deaths"] / df["total_cases"] * 100,
            np.nan,
        )

    rows_out = len(df)
    logger.info("clean_deaths — rows out: %d", rows_out)
    logger.info(
        "Null counts — total_cases: %d, total_deaths: %d, death_rate: %d",
        df["total_cases"].isna().sum(),
        df["total_deaths"].isna().sum(),
        df["death_rate"].isna().sum(),
    )
    return df


def clean_vaccinations(df: pd.DataFrame, deaths_df: pd.DataFrame) -> pd.DataFrame:
    rows_in = len(df)
    logger.info("clean_vaccinations — rows in: %d", rows_in)

    df = df.merge(
        deaths_df[["location", "date", "population"]],
        on=["location", "date"],
        how="left"
    )

    df = df.copy()

    df["date"] = pd.to_datetime(df["date"], errors="coerce")

    df = df[df["continent"].notna()].copy()

    df = _cast_numeric(df, _VAX_NUMERIC)

    df = df.drop_duplicates(subset=["location", "date"])

    df = df.sort_values(["location", "date"])

    with np.errstate(divide="ignore", invalid="ignore"):
        df["vax_rate"] = np.where(
            (df["population"].notna()) & (df["population"] > 0),
            df["people_vaccinated"] / df["population"] * 100,
            np.nan,
        )

    rows_out = len(df)
    logger.info("clean_vaccinations — rows out: %d", rows_out)
    logger.info(
        "Null counts — people_vaccinated: %d, vax_rate: %d",
        df["people_vaccinated"].isna().sum(),
        df["vax_rate"].isna().sum(),
    )
    return df


def merge_datasets(deaths: pd.DataFrame, vax: pd.DataFrame) -> pd.DataFrame:
    logger.info("merge_datasets — deaths rows: %d, vax rows: %d", len(deaths), len(vax))

    merged = deaths.merge(
        vax,
        on=["location", "date"],
        how="inner",
        suffixes=("", "_vax"),
    )

    available = [c for c in _COMBINED_COLUMNS if c in merged.columns]
    merged = merged[available]

    logger.info("merge_datasets — merged rows: %d, columns: %d", len(merged), len(merged.columns))
    return merged
