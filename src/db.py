import os

from dotenv import load_dotenv
from sqlalchemy import create_engine, text

load_dotenv()

DATABASE_URL = os.getenv("DATABASE_URL")

if not DATABASE_URL:
    try:
        import streamlit as st
        from streamlit.runtime.secrets import (
            StreamlitSecretNotFoundError,
        )

        DATABASE_URL = st.secrets["DATABASE_URL"]
    except (
        ImportError,
        KeyError,
        FileNotFoundError,
        StreamlitSecretNotFoundError,
    ):
        DATABASE_URL = None

if not DATABASE_URL:
    raise ValueError(
        "DATABASE_URL is missing. Configure it in .env locally "
        "or in Streamlit Community Cloud secrets."
    )

engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True
)


def test_connection():
    with engine.connect() as connection:
        result = connection.execute(
            text("SELECT current_database(), version();")
        )

        database_name, version = result.fetchone()

        print("Database connection successful!")
        print("Database:", database_name)
        print("PostgreSQL:", version)


if __name__ == "__main__":
    test_connection()