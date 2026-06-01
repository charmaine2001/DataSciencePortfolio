import os
import sys
import pandas as pd
import numpy as np

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DATA_DIR = os.path.join(BASE_DIR, "My Portfolio Projects")
EXPORTS_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "exports")

DEATHS_PATH = os.path.join(DATA_DIR, "CovidDeaths.xlsx")
VAX_PATH = os.path.join(DATA_DIR, "CovidVaccinations.xlsx")

DEATHS_NUMERIC = [
    "population", "total_cases", "new_cases", "total_deaths", "new_deaths",
    "icu_patients", "hosp_patients", "reproduction_rate",
    "median_age", "gdp_per_capita", "life_expectancy", "human_development_index",
]
VAX_NUMERIC = [
    "new_vaccinations", "total_vaccinations", "people_vaccinated",
    "people_fully_vaccinated", "total_boosters", "stringency_index",
    "population_density", "population",
]


def _load_deaths() -> pd.DataFrame:
    print(f"Loading CovidDeaths from: {DEATHS_PATH}")
    df = pd.read_excel(DEATHS_PATH, engine="openpyxl")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df[df["continent"].notna()].copy()
    for col in DEATHS_NUMERIC:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values(["location", "date"]).drop_duplicates(subset=["location", "date"])
    for col in ["total_cases", "total_deaths"]:
        if col in df.columns:
            df[col] = df.groupby("location")[col].ffill()
    with np.errstate(divide="ignore", invalid="ignore"):
        df["death_rate"] = np.where(
            df["total_cases"].notna() & (df["total_cases"] > 0),
            df["total_deaths"] / df["total_cases"] * 100,
            np.nan,
        )
    print(f"  Deaths loaded: {len(df):,} rows, {df['location'].nunique()} countries")
    return df


def _load_vaccinations() -> pd.DataFrame:
    print(f"Loading CovidVaccinations from: {VAX_PATH}")
    df = pd.read_excel(VAX_PATH, engine="openpyxl")
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df[df["continent"].notna()].copy()
    for col in VAX_NUMERIC:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    df = df.sort_values(["location", "date"]).drop_duplicates(subset=["location", "date"])
    with np.errstate(divide="ignore", invalid="ignore"):
        pop = df["population"] if "population" in df.columns else None
        if pop is not None:
            df["vax_rate"] = np.where(
                pop.notna() & (pop > 0),
                df["people_vaccinated"] / pop * 100,
                np.nan,
            )
            df["fully_vax_rate"] = np.where(
                pop.notna() & (pop > 0),
                df["people_fully_vaccinated"] / pop * 100,
                np.nan,
            )
        else:
            df["vax_rate"] = np.nan
            df["fully_vax_rate"] = np.nan
    print(f"  Vaccinations loaded: {len(df):,} rows, {df['location'].nunique()} countries")
    return df


def generate_covid_summary(deaths: pd.DataFrame, vax: pd.DataFrame) -> pd.DataFrame:
    print("\nGenerating covid_summary.csv ...")

    latest_deaths = (
        deaths.sort_values("date")
        .groupby("location", as_index=False)
        .last()[["location", "continent", "date", "population",
                  "total_cases", "total_deaths", "death_rate",
                  "median_age", "gdp_per_capita", "human_development_index"]]
    )

    latest_vax = (
        vax.sort_values("date")
        .groupby("location", as_index=False)
        .last()[["location", "people_vaccinated", "people_fully_vaccinated",
                 "total_vaccinations", "vax_rate", "fully_vax_rate"]]
    )

    summary = latest_deaths.merge(latest_vax, on="location", how="left")
    summary["date"] = summary["date"].dt.strftime("%Y-%m-%d")

    out_path = os.path.join(EXPORTS_DIR, "covid_summary.csv")
    summary.to_csv(out_path, index=False)
    print(f"  Rows: {len(summary):,} | Date range: {summary['date'].min()} – {summary['date'].max()}")
    print(f"  Saved: {out_path}")
    return summary


def generate_vaccination_progress(vax: pd.DataFrame) -> pd.DataFrame:
    print("\nGenerating vaccination_progress.csv ...")

    df = vax.copy()
    df["month"] = df["date"].dt.to_period("M").dt.to_timestamp()

    monthly = (
        df.groupby(["location", "continent", "month"], as_index=False)
        .agg(
            people_vaccinated=("people_vaccinated", "max"),
            people_fully_vaccinated=("people_fully_vaccinated", "max"),
            total_vaccinations=("total_vaccinations", "max"),
            new_vaccinations_sum=("new_vaccinations", "sum"),
            vax_rate=("vax_rate", "max"),
            fully_vax_rate=("fully_vax_rate", "max"),
        )
    )
    monthly["month"] = monthly["month"].dt.strftime("%Y-%m-%d")

    out_path = os.path.join(EXPORTS_DIR, "vaccination_progress.csv")
    monthly.to_csv(out_path, index=False)
    date_min = monthly["month"].min()
    date_max = monthly["month"].max()
    print(f"  Rows: {len(monthly):,} | Date range: {date_min} – {date_max}")
    print(f"  Saved: {out_path}")
    return monthly


def generate_regional_analysis(deaths: pd.DataFrame, vax: pd.DataFrame) -> pd.DataFrame:
    print("\nGenerating regional_analysis.csv ...")

    latest_deaths = (
        deaths.sort_values("date")
        .groupby("location", as_index=False)
        .last()[["location", "continent", "population", "total_cases", "total_deaths", "death_rate"]]
    )
    latest_vax = (
        vax.sort_values("date")
        .groupby("location", as_index=False)
        .last()[["location", "people_vaccinated", "people_fully_vaccinated", "vax_rate"]]
    )
    country_level = latest_deaths.merge(latest_vax, on="location", how="left")

    regional = (
        country_level.groupby("continent", as_index=False)
        .agg(
            num_countries=("location", "nunique"),
            total_population=("population", "sum"),
            total_cases=("total_cases", "sum"),
            total_deaths=("total_deaths", "sum"),
            avg_death_rate=("death_rate", "mean"),
            total_vaccinated=("people_vaccinated", "sum"),
            total_fully_vaccinated=("people_fully_vaccinated", "sum"),
            avg_vax_rate=("vax_rate", "mean"),
        )
    )
    with np.errstate(divide="ignore", invalid="ignore"):
        regional["overall_death_rate"] = np.where(
            regional["total_cases"] > 0,
            regional["total_deaths"] / regional["total_cases"] * 100,
            np.nan,
        )

    out_path = os.path.join(EXPORTS_DIR, "regional_analysis.csv")
    regional.to_csv(out_path, index=False)
    print(f"  Rows: {len(regional):,} continents")
    print(f"  Saved: {out_path}")
    return regional


def generate_country_timeseries(deaths: pd.DataFrame, vax: pd.DataFrame) -> pd.DataFrame:
    print("\nGenerating country_timeseries.csv ...")

    top20_locations = (
        deaths.groupby("location")["total_cases"]
        .max()
        .nlargest(20)
        .index.tolist()
    )

    included_locations = list(set(top20_locations) | {"Zimbabwe"})
    print(f"  Including {len(top20_locations)} top countries by total cases + Zimbabwe")
    print(f"  Total unique locations: {len(included_locations)}")

    deaths_ts = deaths[deaths["location"].isin(included_locations)][
        ["location", "continent", "date", "population",
         "new_cases", "new_deaths", "total_cases", "total_deaths", "death_rate"]
    ].copy()

    vax_ts = vax[vax["location"].isin(included_locations)][
        ["location", "date", "new_vaccinations", "people_vaccinated", "vax_rate"]
    ].copy()

    ts = deaths_ts.merge(vax_ts, on=["location", "date"], how="left")
    ts = ts.sort_values(["location", "date"])

    for col in ["new_cases", "new_deaths", "new_vaccinations"]:
        if col in ts.columns:
            ts[col] = ts[col].clip(lower=0)

    ts["rolling_7d_cases"] = (
        ts.groupby("location")["new_cases"]
        .transform(lambda x: x.rolling(7, min_periods=1).mean())
    )
    ts["rolling_7d_deaths"] = (
        ts.groupby("location")["new_deaths"]
        .transform(lambda x: x.rolling(7, min_periods=1).mean())
    )
    ts["rolling_7d_vaccinations"] = (
        ts.groupby("location")["new_vaccinations"]
        .transform(lambda x: x.rolling(7, min_periods=1).mean())
    )

    ts["date"] = ts["date"].dt.strftime("%Y-%m-%d")

    out_path = os.path.join(EXPORTS_DIR, "country_timeseries.csv")
    ts.to_csv(out_path, index=False)
    date_min = ts["date"].min()
    date_max = ts["date"].max()
    print(f"  Rows: {len(ts):,} | Date range: {date_min} – {date_max}")
    print(f"  Countries included: {sorted(included_locations)}")
    print(f"  Zimbabwe present: {'Zimbabwe' in ts['location'].values}")
    print(f"  Saved: {out_path}")
    return ts


def main():
    os.makedirs(EXPORTS_DIR, exist_ok=True)

    for path in [DEATHS_PATH, VAX_PATH]:
        if not os.path.exists(path):
            print(f"ERROR: Data file not found: {path}", file=sys.stderr)
            sys.exit(1)

    deaths = _load_deaths()
    vax = _load_vaccinations()

    summary = generate_covid_summary(deaths, vax)
    vaccination_progress = generate_vaccination_progress(vax)
    regional = generate_regional_analysis(deaths, vax)
    timeseries = generate_country_timeseries(deaths, vax)

    print("\n" + "=" * 60)
    print("SUMMARY STATISTICS")
    print("=" * 60)
    print(f"covid_summary.csv          : {len(summary):>6,} rows  ({summary['location'].nunique()} countries)")
    print(f"vaccination_progress.csv   : {len(vaccination_progress):>6,} rows")
    print(f"regional_analysis.csv      : {len(regional):>6,} rows  ({regional['continent'].nunique()} continents)")
    print(f"country_timeseries.csv     : {len(timeseries):>6,} rows  ({timeseries['location'].nunique()} countries)")
    print(f"\nExports directory: {EXPORTS_DIR}")
    print("=" * 60)


if __name__ == "__main__":
    main()
