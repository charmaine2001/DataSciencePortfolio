import os
import pandas as pd
from logger import setup_logger

logger = setup_logger(__name__)


def _read_file(file_path: str) -> pd.DataFrame:
    ext = os.path.splitext(file_path)[-1].lower()
    if ext == ".xlsx":
        df = pd.read_excel(file_path, engine="openpyxl")
    elif ext == ".csv":
        df = pd.read_csv(file_path, low_memory=False)
    else:
        raise ValueError(f"Unsupported file extension '{ext}'. Expected .xlsx or .csv.")
    return df


def extract_deaths(file_path: str) -> pd.DataFrame:
    logger.info("Extracting CovidDeaths from: %s", file_path)
    df = _read_file(file_path)
    logger.info(
        "CovidDeaths extracted — rows: %d, columns: %d, cols: %s",
        len(df),
        len(df.columns),
        list(df.columns),
    )
    return df


def extract_vaccinations(file_path: str) -> pd.DataFrame:
    logger.info("Extracting CovidVaccinations from: %s", file_path)
    df = _read_file(file_path)
    logger.info(
        "CovidVaccinations extracted — rows: %d, columns: %d, cols: %s",
        len(df),
        len(df.columns),
        list(df.columns),
    )
    return df
