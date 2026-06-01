import argparse
import os
import sys

from config import get_engine, DATA_DIR, LOG_LEVEL
from logger import setup_logger
from extract import extract_deaths, extract_vaccinations
from transform import clean_deaths, clean_vaccinations, merge_datasets
from load import load_to_mysql


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="COVID-19 ETL Pipeline — Extract, Transform, Load to MySQL",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    parser.add_argument(
        "--source-dir",
        default=None,
        help="Directory containing CovidDeaths.xlsx and CovidVaccinations.xlsx (or .csv equivalents). "
             "Falls back to DATA_DIR env var.",
    )
    parser.add_argument(
        "--deaths-file",
        default="CovidDeaths.xlsx",
        help="Filename of the deaths dataset inside --source-dir.",
    )
    parser.add_argument(
        "--vaccinations-file",
        default="CovidVaccinations.xlsx",
        help="Filename of the vaccinations dataset inside --source-dir.",
    )
    parser.add_argument(
        "--db-url",
        default=None,
        help="SQLAlchemy database URL (e.g. mysql+pymysql://user:pass@host/db). "
             "Falls back to DB_* env vars.",
    )
    parser.add_argument(
        "--if-exists",
        choices=["replace", "append"],
        default="replace",
        help="Behaviour if table already exists in MySQL.",
    )
    parser.add_argument(
        "--log-level",
        default=None,
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity. Falls back to LOG_LEVEL env var.",
    )
    parser.add_argument(
        "--log-file",
        default="pipeline.log",
        help="Path to the log file.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    log_level = args.log_level or LOG_LEVEL
    logger = setup_logger("etl_pipeline", log_level=log_level, log_file=args.log_file)

    logger.info("=== COVID-19 ETL Pipeline starting ===")

    source_dir = args.source_dir or DATA_DIR
    if not source_dir:
        logger.error("No source directory specified. Use --source-dir or set DATA_DIR in .env")
        return 1

    deaths_path = os.path.join(source_dir, args.deaths_file)
    vax_path = os.path.join(source_dir, args.vaccinations_file)

    for path in (deaths_path, vax_path):
        if not os.path.exists(path):
            logger.error("Source file not found: %s", path)
            return 1

    try:
        logger.info("--- EXTRACT ---")
        raw_deaths = extract_deaths(deaths_path)
        raw_vax = extract_vaccinations(vax_path)

        logger.info("--- TRANSFORM ---")
        clean_d = clean_deaths(raw_deaths)
        clean_v = clean_vaccinations(raw_vax, raw_deaths)
        combined = merge_datasets(clean_d, clean_v)

        logger.info("--- LOAD ---")
        engine = get_engine(args.db_url)
        load_to_mysql(clean_d, "covid_deaths", engine, if_exists=args.if_exists)
        load_to_mysql(clean_v, "covid_vaccinations", engine, if_exists=args.if_exists)
        load_to_mysql(combined, "covid_combined", engine, if_exists=args.if_exists)

        logger.info("=== ETL Pipeline completed successfully ===")
        return 0

    except Exception as exc:
        logger.error("ETL Pipeline failed: %s", exc, exc_info=True)
        return 1


if __name__ == "__main__":
    sys.exit(main())
