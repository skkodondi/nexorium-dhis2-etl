import pandas as pd
from sqlalchemy import create_engine, text


def read_query(database_url: str, query: str) -> pd.DataFrame:
    if not database_url:
        raise ValueError("Database URL is empty")
    if not query.strip().lower().startswith(("select", "with")):
        raise ValueError("Source extraction query must be a SELECT or WITH query")
    engine = create_engine(database_url, pool_pre_ping=True)
    try:
        with engine.connect() as conn:
            return pd.read_sql(text(query), conn).fillna("")
    finally:
        engine.dispose()
