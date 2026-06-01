import os
from dotenv import load_dotenv
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine

load_dotenv()

DB_HOST = os.getenv("DB_HOST", "localhost")
DB_PORT = int(os.getenv("DB_PORT", "3306"))
DB_USER = os.getenv("DB_USER", "root")
DB_PASSWORD = os.getenv("DB_PASSWORD", "")
DB_NAME = os.getenv("DB_NAME", "covid_portfolio")
DATA_DIR = os.getenv("DATA_DIR", "../PortfolioProjects")
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")


def get_engine(db_url: str = None) -> Engine:
    if db_url:
        return create_engine(db_url)
    url = f"mysql+pymysql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"
    return create_engine(url, pool_pre_ping=True)
