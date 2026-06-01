"""
export_to_csv.py
================
Runs the 4 Tableau export queries against the covid_portfolio MySQL database
and saves each result as a CSV file in the exports/ directory.

Usage
-----
    python export_to_csv.py
    python export_to_csv.py --db-url "mysql+pymysql://user:pass@localhost/covid_portfolio"
    python export_to_csv.py --output-dir "/path/to/exports"

Environment variables (loaded from portfolio/.env):
    DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_NAME
"""

import argparse
import os
import sys
from pathlib import Path

import pandas as pd
from dotenv import load_dotenv
from sqlalchemy import create_engine, text


QUERIES = {
    "Tableau_Query_1.csv": {
        "description": "Global totals — total cases, total deaths, death percentage",
        "sql": """
            SELECT
                SUM(new_cases)                                        AS total_cases,
                SUM(new_deaths)                                       AS total_deaths,
                SUM(new_deaths) / NULLIF(SUM(new_cases), 0) * 100    AS death_percentage
            FROM covid_deaths
            WHERE continent IS NOT NULL
            ORDER BY 1, 2
        """,
    },
    "Tableau_Query_2.csv": {
        "description": "Total death count by continent",
        "sql": """
            SELECT
                location,
                SUM(new_deaths) AS total_death_count
            FROM covid_deaths
            WHERE continent IS NULL
              AND location NOT IN (
                  'World', 'European Union', 'International',
                  'High income', 'Upper middle income',
                  'Lower middle income', 'Low income'
              )
            GROUP BY location
            ORDER BY total_death_count DESC
        """,
    },
    "Tableau_Query_3.csv": {
        "description": "Highest infection rate per country (static — for choropleth map)",
        "sql": """
            SELECT
                location,
                population,
                MAX(total_cases)                               AS highest_infection_count,
                MAX(total_cases / NULLIF(population, 0)) * 100 AS percent_population_infected
            FROM covid_deaths
            GROUP BY location, population
            ORDER BY percent_population_infected DESC
        """,
    },
    "Tableau_Query_4.csv": {
        "description": "Infection rate per country per date (time-series — for forecast chart)",
        "sql": """
            SELECT
                location,
                population,
                date,
                MAX(total_cases)                               AS highest_infection_count,
                MAX(total_cases / NULLIF(population, 0)) * 100 AS percent_population_infected
            FROM covid_deaths
            GROUP BY location, population, date
            ORDER BY percent_population_infected DESC
        """,
    },
}


def _build_db_url_from_env() -> str:
    host = os.getenv("DB_HOST", "localhost")
    port = os.getenv("DB_PORT", "3306")
    user = os.getenv("DB_USER", "root")
    password = os.getenv("DB_PASSWORD", "root")
    name = os.getenv("DB_NAME", "covid_portfolio")
    return f"mysql+pymysql://{user}:{password}@{host}:{port}/{name}"


def run_exports(db_url: str, output_dir: Path) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)

    engine = create_engine(db_url)

    with engine.connect() as conn:
        conn.execute(text("USE covid_portfolio"))

        for filename, query_info in QUERIES.items():
            print(f"Running: {query_info['description']} ...")
            df = pd.read_sql(text(query_info["sql"]), conn)

            if df.empty:
                print(f"  WARNING: {filename} returned 0 rows — check that data is loaded.")
            else:
                print(f"  {len(df):,} rows returned.")

            out_path = output_dir / filename
            df.to_csv(out_path, index=False)
            print(f"  Saved -> {out_path}")

    print(f"\nAll {len(QUERIES)} CSV exports complete. Output directory: {output_dir}")


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Export Tableau feed queries from covid_portfolio to CSV."
    )
    parser.add_argument(
        "--db-url",
        default=None,
        help=(
            "SQLAlchemy connection URL, e.g. "
            "'mysql+pymysql://user:pass@localhost/covid_portfolio'. "
            "Defaults to environment variables DB_HOST/DB_PORT/DB_USER/DB_PASSWORD/DB_NAME."
        ),
    )
    parser.add_argument(
        "--output-dir",
        default=None,
        help=(
            "Directory to write CSV files. "
            "Defaults to 'exports/' relative to this script."
        ),
    )
    return parser.parse_args()


def main() -> None:
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if env_file.exists():
        load_dotenv(env_file)

    args = parse_args()

    db_url = args.db_url or _build_db_url_from_env()

    if args.output_dir:
        output_dir = Path(args.output_dir)
    else:
        output_dir = Path(__file__).resolve().parent / "exports"

    try:
        run_exports(db_url, output_dir)
    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
