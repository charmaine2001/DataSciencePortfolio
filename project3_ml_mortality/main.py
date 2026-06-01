"""COVID-19 Mortality Prediction — CLI Entry Point.

Usage examples
--------------
# From a directory containing CovidDeaths.xlsx and CovidVaccinations.xlsx:
    python main.py --data-dir "My Portfolio Projects"

# From explicit separate file paths:
    python main.py --deaths-path path/to/CovidDeaths.xlsx \
                   --vax-path path/to/CovidVaccinations.xlsx

# From a pre-merged CSV (e.g. output of the ETL pipeline):
    python main.py --combined-path path/to/covid_combined.csv

# All options also accept CSV equivalents.  Override output location:
    python main.py --data-dir "..." --output-dir results/ --models-dir saved_models/
"""

import argparse
import logging
import os
import sys

import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from src.features import build_country_snapshot, flag_africa_zimbabwe, get_feature_columns, get_target_column
from src.model import (
    evaluate_models,
    load_model,
    plot_feature_importance,
    plot_predictions_vs_actual,
    save_model,
    train_models,
)

logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] [%(levelname)s] [%(name)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger("main")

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


def _read_file(path: str) -> pd.DataFrame:
    ext = os.path.splitext(path)[-1].lower()
    if ext == ".xlsx":
        return pd.read_excel(path, engine="openpyxl")
    elif ext == ".csv":
        return pd.read_csv(path, low_memory=False)
    else:
        raise ValueError(f"Unsupported file type '{ext}'. Expected .xlsx or .csv.")


def _cast_numeric(df: pd.DataFrame, columns: list) -> pd.DataFrame:
    for col in columns:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce")
    return df


def _clean_deaths(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Cleaning deaths data — rows in: %d", len(df))
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df[df["continent"].notna()].copy()
    df = _cast_numeric(df, _DEATHS_NUMERIC)
    df = df.drop_duplicates(subset=["location", "date"])
    df = df.sort_values(["location", "date"])
    for col in ["total_cases", "total_deaths"]:
        if col in df.columns:
            df[col] = df.groupby("location")[col].ffill()
    df["death_rate"] = np.where(
        df["total_cases"].notna() & (df["total_cases"] > 0),
        df["total_deaths"] / df["total_cases"] * 100,
        np.nan,
    )
    logger.info("Cleaning deaths data — rows out: %d", len(df))
    return df


def _clean_vaccinations(df: pd.DataFrame) -> pd.DataFrame:
    logger.info("Cleaning vaccinations data — rows in: %d", len(df))
    df = df.copy()
    df["date"] = pd.to_datetime(df["date"], errors="coerce")
    df = df[df["continent"].notna()].copy()
    df = _cast_numeric(df, _VAX_NUMERIC)
    df = df.drop_duplicates(subset=["location", "date"])
    df = df.sort_values(["location", "date"])
    df["vax_rate"] = np.where(
        df["population"].notna() & (df["population"] > 0),
        df["people_vaccinated"] / df["population"] * 100,
        np.nan,
    )
    logger.info("Cleaning vaccinations data — rows out: %d", len(df))
    return df


def _merge_datasets(deaths: pd.DataFrame, vax: pd.DataFrame) -> pd.DataFrame:
    merged = deaths.merge(vax, on=["location", "date"], how="inner", suffixes=("", "_vax"))
    available = [c for c in _COMBINED_COLUMNS if c in merged.columns]
    merged = merged[available]
    logger.info("Merged dataset — rows: %d, columns: %d", len(merged), len(merged.columns))
    return merged


def _find_file(directory: str, candidates: list) -> str:
    for name in candidates:
        path = os.path.join(directory, name)
        if os.path.isfile(path):
            return path
    raise FileNotFoundError(
        f"Could not find any of {candidates} in '{directory}'"
    )


def load_combined_data(
    data_dir: str = None,
    deaths_path: str = None,
    vax_path: str = None,
    combined_path: str = None,
) -> pd.DataFrame:
    """Load and merge raw data. Accepts three modes (in priority order):
    1. combined_path — pre-merged CSV/XLSX from the ETL pipeline.
    2. deaths_path + vax_path — explicit file paths for both raw files.
    3. data_dir — directory containing CovidDeaths.xlsx/.csv and CovidVaccinations.xlsx/.csv.
    """
    if combined_path:
        logger.info("Loading pre-merged dataset from %s", combined_path)
        df = _read_file(combined_path)
        logger.info("  Combined dataset — rows: %d, cols: %d", len(df), len(df.columns))
        df["date"] = pd.to_datetime(df["date"], errors="coerce")
        return df

    if deaths_path and vax_path:
        logger.info("Loading from explicit paths — deaths: %s | vax: %s", deaths_path, vax_path)
    elif data_dir:
        logger.info("Searching for data files in '%s'", data_dir)
        deaths_path = _find_file(
            data_dir,
            ["CovidDeaths.xlsx", "CovidDeaths.csv", "covid_deaths.xlsx", "covid_deaths.csv"],
        )
        vax_path = _find_file(
            data_dir,
            ["CovidVaccinations.xlsx", "CovidVaccinations.csv", "covid_vaccinations.xlsx", "covid_vaccinations.csv"],
        )
        logger.info("  Deaths file  → %s", deaths_path)
        logger.info("  Vax file     → %s", vax_path)
    else:
        raise ValueError(
            "Provide one of: --combined-path, both --deaths-path and --vax-path, or --data-dir."
        )
    deaths_raw = _read_file(deaths_path)
    vax_raw = _read_file(vax_path)

    # Clean deaths dataset first (contains population column)
    deaths_clean = _clean_deaths(deaths_raw)

    # Add population column into vaccinations dataset
    logger.info("Merging population data into vaccinations dataset")

    vax_raw = vax_raw.merge(
        deaths_clean[["location", "date", "population"]],
        on=["location", "date"],
        how="left"
    )

    # Clean vaccinations dataset AFTER enrichment
    vax_clean = _clean_vaccinations(vax_raw)

    # Merge final cleaned datasets
    return _merge_datasets(deaths_clean, vax_clean)

    # deaths_raw = _read_file(deaths_path)
    # vax_raw = _read_file(vax_path)
    # deaths_clean = _clean_deaths(deaths_raw)
    # vax_clean = _clean_vaccinations(vax_raw)
    # return _merge_datasets(deaths_clean, vax_clean)


    


def run(args: argparse.Namespace) -> int:
    output_dir = os.path.abspath(args.output_dir)
    models_dir = os.path.abspath(args.models_dir)
    os.makedirs(output_dir, exist_ok=True)
    os.makedirs(models_dir, exist_ok=True)

    logger.info("=== COVID-19 ML Mortality Prediction Pipeline ===")
    logger.info("Output dir  : %s", output_dir)
    logger.info("Models dir  : %s", models_dir)

    combined_df = load_combined_data(
        data_dir=args.data_dir,
        deaths_path=args.deaths_path,
        vax_path=args.vax_path,
        combined_path=args.combined_path,
    )

    logger.info("--- Feature Engineering ---")
    snapshot = build_country_snapshot(combined_df)
    logger.info("Country snapshot — %d countries", len(snapshot))

    if len(snapshot) < 10:
        logger.error("Too few countries in snapshot (%d). Check data paths and quality.", len(snapshot))
        return 1

    region_labels = flag_africa_zimbabwe(snapshot)
    logger.info(
        "Region breakdown — Zimbabwe: %d | Africa: %d | Other: %d",
        (region_labels == "Zimbabwe").sum(),
        (region_labels == "Africa").sum(),
        (region_labels == "Other").sum(),
    )

    feature_cols = [c for c in get_feature_columns() if c in snapshot.columns]
    target_col = get_target_column()

    X = snapshot[feature_cols]
    y = snapshot[target_col]
    locations = snapshot["location"] if "location" in snapshot.columns else None

    logger.info("Features used : %s", feature_cols)
    logger.info("Target        : %s", target_col)
    logger.info("Dataset shape : X=%s  y=%s", X.shape, y.shape)

    test_size = max(0.2, min(0.3, 20 / len(snapshot)))
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=42
    )
    loc_test = locations.loc[X_test.index] if locations is not None else None

    logger.info(
        "Train/test split — train: %d, test: %d (test_size=%.2f)",
        len(X_train), len(X_test), test_size,
    )

    logger.info("--- Model Training ---")
    fitted_models = train_models(X_train, y_train)

    logger.info("--- Model Evaluation ---")
    metrics_df = evaluate_models(fitted_models, X_test, y_test)
    logger.info("\n%s", metrics_df.to_string(index=False))

    metrics_path = os.path.join(output_dir, "model_metrics.csv")
    metrics_df.to_csv(metrics_path, index=False)
    logger.info("Metrics table saved → %s", metrics_path)

    best_model_name = metrics_df.iloc[0]["model"]
    best_model = fitted_models[best_model_name]
    best_r2 = metrics_df.iloc[0]["R2"]
    logger.info("Best model: %s  (R²=%.4f)", best_model_name, best_r2)

    if best_r2 < 0.25:
        logger.warning(
            "Best model R² (%.4f) is below the 0.25 baseline threshold. "
            "Consider adding more features or reviewing data quality.",
            best_r2,
        )

    logger.info("--- Generating Output Charts ---")

    importance_path = os.path.join(output_dir, "feature_importance.png")
    plot_feature_importance(best_model, feature_cols, importance_path)

    best_y_pred = best_model.predict(X_test)
    pva_path = os.path.join(output_dir, "predictions_vs_actual.png")
    plot_predictions_vs_actual(
        best_y_pred, y_test, best_model_name, pva_path, locations=loc_test
    )

    for name, pipeline in fitted_models.items():
        if name != best_model_name:
            y_pred_i = pipeline.predict(X_test)
            out_i = os.path.join(output_dir, f"predictions_vs_actual_{name.lower()}.png")
            plot_predictions_vs_actual(y_pred_i, y_test, name, out_i, locations=loc_test)

    logger.info("--- Saving Best Model ---")
    best_model_path = os.path.join(models_dir, "best_model.pkl")
    save_model(best_model, best_model_path)

    for name, pipeline in fitted_models.items():
        model_file = os.path.join(models_dir, f"{name.lower()}.pkl")
        save_model(pipeline, model_file)

    logger.info("=== Pipeline Complete ===")
    logger.info("  Best model   : %s  R²=%.4f", best_model_name, best_r2)
    logger.info("  Model saved  : %s", best_model_path)
    logger.info("  Outputs      : %s", output_dir)

    if args.highlight_africa:
        _print_africa_summary(snapshot, region_labels, best_model, feature_cols, target_col)

    return 0


def _print_africa_summary(
    snapshot: pd.DataFrame,
    region_labels: pd.Series,
    best_model,
    feature_cols: list,
    target_col: str,
) -> None:
    logger.info("--- Africa / Zimbabwe Spotlight ---")
    africa_df = snapshot[region_labels.isin(["Africa", "Zimbabwe"])].copy()
    if africa_df.empty:
        logger.info("  No African countries found in snapshot.")
        return

    X_africa = africa_df[feature_cols]
    y_africa = africa_df[target_col]
    y_pred_africa = best_model.predict(X_africa)
    africa_df = africa_df.copy()
    africa_df["predicted_death_rate"] = y_pred_africa
    africa_df["residual"] = y_pred_africa - y_africa.values

    display_cols = ["location", target_col, "predicted_death_rate", "residual", "vax_rate", "gdp_per_capita"]
    display_cols = [c for c in display_cols if c in africa_df.columns]

    logger.info("\nAfrica/Zimbabwe predictions:\n%s", africa_df[display_cols].to_string(index=False))

    zim = africa_df[africa_df["location"] == "Zimbabwe"]
    if not zim.empty:
        row = zim.iloc[0]
        logger.info(
            "Zimbabwe — actual death_rate: %.4f%% | predicted: %.4f%% | vax_rate: %.2f%%",
            row.get(target_col, float("nan")),
            row["predicted_death_rate"],
            row.get("vax_rate", float("nan")),
        )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="COVID-19 ML Mortality Prediction — train and evaluate models predicting death_rate.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )

    data_group = parser.add_mutually_exclusive_group()
    data_group.add_argument(
        "--data-dir",
        metavar="DIR",
        help="Directory containing CovidDeaths.xlsx/.csv and CovidVaccinations.xlsx/.csv.",
    )
    data_group.add_argument(
        "--combined-path",
        metavar="FILE",
        help="Path to a pre-merged CSV/XLSX (e.g. output of the ETL pipeline).",
    )

    parser.add_argument(
        "--deaths-path",
        metavar="FILE",
        help="Explicit path to CovidDeaths.xlsx or CovidDeaths.csv (use with --vax-path).",
    )
    parser.add_argument(
        "--vax-path",
        metavar="FILE",
        help="Explicit path to CovidVaccinations.xlsx or CovidVaccinations.csv (use with --deaths-path).",
    )

    parser.add_argument(
        "--output-dir",
        metavar="DIR",
        default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "outputs"),
        help="Directory for output charts and metrics CSV. (default: outputs/)",
    )
    parser.add_argument(
        "--models-dir",
        metavar="DIR",
        default=os.path.join(os.path.dirname(os.path.abspath(__file__)), "models"),
        help="Directory to save trained model .pkl files. (default: models/)",
    )
    parser.add_argument(
        "--highlight-africa",
        action="store_true",
        default=True,
        help="Print a detailed prediction table for Africa / Zimbabwe. (default: True)",
    )
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity. (default: INFO)",
    )
    return parser


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    logging.getLogger().setLevel(getattr(logging, args.log_level))

    if not args.combined_path and not args.data_dir and not (args.deaths_path and args.vax_path):
        parser.error(
            "Provide one of: --data-dir, --combined-path, or both --deaths-path and --vax-path."
        )

    try:
        exit_code = run(args)
    except FileNotFoundError as exc:
        logger.error("File not found: %s", exc)
        exit_code = 1
    except Exception as exc:
        logger.exception("Unexpected error: %s", exc)
        exit_code = 1

    sys.exit(exit_code)


if __name__ == "__main__":
    main()
