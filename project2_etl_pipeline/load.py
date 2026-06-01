import pandas as pd
from sqlalchemy.engine import Engine
from sqlalchemy import text
from logger import setup_logger

logger = setup_logger(__name__)

_CHUNKSIZE = 1000


def load_to_mysql(
    df: pd.DataFrame,
    table_name: str,
    engine: Engine,
    if_exists: str = "replace",
) -> None:
    rows_in = len(df)
    logger.info(
        "Loading table '%s' — rows: %d, if_exists='%s'",
        table_name,
        rows_in,
        if_exists,
    )

    df.to_sql(
        name=table_name,
        con=engine,
        if_exists=if_exists,
        index=False,
        chunksize=_CHUNKSIZE,
        method="multi",
    )

    with engine.connect() as conn:
        result = conn.execute(text(f"SELECT COUNT(*) FROM `{table_name}`"))
        db_count = result.scalar()

    if db_count == rows_in:
        logger.info(
            "Load verified — table '%s': %d rows in DB matches %d rows in DataFrame",
            table_name,
            db_count,
            rows_in,
        )
    else:
        logger.warning(
            "Row count mismatch for '%s': DataFrame=%d, DB=%d",
            table_name,
            rows_in,
            db_count,
        )
