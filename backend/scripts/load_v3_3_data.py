"""Load AERIS V3.3 observations into PostgreSQL/PostGIS.

The V3.3 file is the ML feature store. This loader intentionally keeps only
station identity, timestamp, PM2.5, and PM10 in application tables; derived
ML features and future targets must never be stored as live observations.
"""

from __future__ import annotations

import argparse
import asyncio
import logging
import os
import re
import sys
from pathlib import Path
from typing import Any

import pandas as pd


BACKEND_DIR = Path(__file__).resolve().parents[1]
REPOSITORY_DIR = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))


REQUIRED_COLUMNS = (
    "datetime_utc",
    "target_region",
    "target_name",
    "target_lat",
    "target_lon",
    "pm25",
    "pm10",
)
DEFAULT_BATCH_SIZE = 5_000
# Each observation upsert binds station_id, pm25, pm10, and recorded_at.
# Keep below PostgreSQL/asyncpg's 32,767 bound-parameter limit.
MAX_BATCH_SIZE = 8_000
V3_3_SOURCE = "aeris_v3_3_historical"


def default_dataset_path() -> Path:
    configured_path = os.environ.get("AERIS_DATASET_PATH")
    if configured_path:
        return Path(configured_path)
    return REPOSITORY_DIR / "data/processed/dataset_aeris_v3.3_ml_ready.parquet"


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Load AERIS V3.3 PM2.5 observations into PostgreSQL/PostGIS."
    )
    parser.add_argument(
        "--dataset-path",
        type=Path,
        default=default_dataset_path(),
        help="Path to dataset_aeris_v3.3_ml_ready.parquet.",
    )
    parser.add_argument(
        "--batch-size",
        type=int,
        default=DEFAULT_BATCH_SIZE,
        help="Number of observations per PostgreSQL upsert batch.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Validate and summarize the dataset without connecting to PostgreSQL.",
    )
    return parser.parse_args()


def station_code(region: str, name: str) -> str:
    """Build a stable identifier used for idempotent station upserts."""
    normalized = re.sub(r"[^A-Z0-9]+", "_", f"{region}_{name}".upper()).strip("_")
    return normalized[:100]


def nullable_float(value: Any) -> float | None:
    return None if pd.isna(value) else float(value)


def load_and_validate_dataset(dataset_path: Path) -> pd.DataFrame:
    if not dataset_path.is_file():
        raise FileNotFoundError(f"Dataset not found: {dataset_path}")

    dataframe = pd.read_parquet(dataset_path, columns=list(REQUIRED_COLUMNS))
    missing_columns = set(REQUIRED_COLUMNS) - set(dataframe.columns)
    if missing_columns:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing_columns)}")

    dataframe["datetime_utc"] = pd.to_datetime(
        dataframe["datetime_utc"],
        utc=True,
        errors="coerce",
    )
    for column in ("target_lat", "target_lon", "pm25", "pm10"):
        dataframe[column] = pd.to_numeric(dataframe[column], errors="coerce")

    required_non_null = (
        "datetime_utc",
        "target_region",
        "target_name",
        "target_lat",
        "target_lon",
        "pm25",
    )
    null_counts = {
        column: int(dataframe[column].isna().sum())
        for column in required_non_null
        if dataframe[column].isna().any()
    }
    if null_counts:
        raise ValueError(f"Required observation values are null: {null_counts}")

    duplicate_count = int(
        dataframe.duplicated(["target_name", "datetime_utc"]).sum()
    )
    if duplicate_count:
        raise ValueError(
            "Dataset contains duplicate target_name + datetime_utc observations: "
            f"{duplicate_count}"
        )
    if (dataframe["pm25"] < 0).any() or (dataframe["pm10"].dropna() < 0).any():
        raise ValueError("PM2.5 and PM10 values must not be negative")
    if not dataframe["target_lat"].between(-90, 90).all():
        raise ValueError("Station latitude is outside the valid range")
    if not dataframe["target_lon"].between(-180, 180).all():
        raise ValueError("Station longitude is outside the valid range")

    dataframe["station_code"] = [
        station_code(region, name)
        for region, name in zip(
            dataframe["target_region"],
            dataframe["target_name"],
            strict=True,
        )
    ]
    if dataframe["station_code"].nunique() != dataframe["target_name"].nunique():
        raise ValueError("Station code generation produced a collision")

    return dataframe.sort_values(["target_name", "datetime_utc"]).reset_index(drop=True)


def log_dataset_summary(dataframe: pd.DataFrame, dataset_path: Path) -> None:
    logging.info("Dataset: %s", dataset_path)
    logging.info("Observations: %s", f"{len(dataframe):,}")
    logging.info("Stations: %s", dataframe["station_code"].nunique())
    logging.info(
        "Time range: %s to %s",
        dataframe["datetime_utc"].min().isoformat(),
        dataframe["datetime_utc"].max().isoformat(),
    )
    logging.info("PM10 null observations retained: %s", int(dataframe["pm10"].isna().sum()))


async def upsert_dataset(dataframe: pd.DataFrame, batch_size: int) -> None:
    from geoalchemy2 import WKTElement
    from sqlalchemy import select
    from sqlalchemy.dialects.postgresql import insert

    from app.db.session import AsyncSessionLocal
    from app.models.air_quality import AirQuality
    from app.models.station import Station

    station_rows = []
    for row in (
        dataframe[
            [
                "station_code",
                "target_name",
                "target_region",
                "target_lat",
                "target_lon",
            ]
        ]
        .drop_duplicates("station_code")
        .itertuples(index=False)
    ):
        station_rows.append(
            {
                "code": row.station_code,
                "name": row.target_name,
                "region": row.target_region,
                "latitude": float(row.target_lat),
                "longitude": float(row.target_lon),
                "geom": WKTElement(
                    f"POINT({float(row.target_lon)} {float(row.target_lat)})",
                    srid=4326,
                ),
            }
        )

    async with AsyncSessionLocal() as session:
        station_statement = insert(Station).values(station_rows)
        station_statement = station_statement.on_conflict_do_update(
            index_elements=[Station.code],
            set_={
                "name": station_statement.excluded.name,
                "region": station_statement.excluded.region,
                "latitude": station_statement.excluded.latitude,
                "longitude": station_statement.excluded.longitude,
                "geom": station_statement.excluded.geom,
            },
        )
        await session.execute(station_statement)
        await session.commit()

        station_result = await session.execute(
            select(Station.code, Station.id).where(
                Station.code.in_([row["code"] for row in station_rows])
            )
        )
        station_ids = dict(station_result.all())
        if len(station_ids) != len(station_rows):
            raise RuntimeError("Could not resolve every upserted station ID")

        observations = []
        for row in dataframe[
            ["station_code", "datetime_utc", "pm25", "pm10"]
        ].itertuples(index=False):
            observations.append(
                {
                    "station_id": station_ids[row.station_code],
                    "recorded_at": row.datetime_utc.to_pydatetime(),
                    "pm25": float(row.pm25),
                    "pm10": nullable_float(row.pm10),
                    "source": V3_3_SOURCE,
                }
            )

        for start_index in range(0, len(observations), batch_size):
            batch = observations[start_index : start_index + batch_size]
            observation_statement = insert(AirQuality).values(batch)
            observation_statement = observation_statement.on_conflict_do_update(
                index_elements=[AirQuality.station_id, AirQuality.recorded_at],
                set_={
                    "pm25": observation_statement.excluded.pm25,
                    "pm10": observation_statement.excluded.pm10,
                    "source": observation_statement.excluded.source,
                },
            )
            await session.execute(observation_statement)
            await session.commit()
            logging.info(
                "Upserted observations %s-%s of %s",
                start_index + 1,
                min(start_index + len(batch), len(observations)),
                len(observations),
            )


async def run_load(dataframe: pd.DataFrame, batch_size: int) -> None:
    """Run a load and release the async engine before the event loop closes."""
    from app.db.session import engine

    try:
        await upsert_dataset(dataframe, batch_size)
    finally:
        await engine.dispose()


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
    )
    args = parse_args()
    if not 1 <= args.batch_size <= MAX_BATCH_SIZE:
        raise ValueError(
            f"--batch-size must be between 1 and {MAX_BATCH_SIZE:,} for PostgreSQL"
        )

    dataframe = load_and_validate_dataset(args.dataset_path)
    log_dataset_summary(dataframe, args.dataset_path)
    if args.dry_run:
        logging.info("Dry run complete; PostgreSQL was not changed.")
        return

    asyncio.run(run_load(dataframe, args.batch_size))
    logging.info("Load complete. Re-running this command safely upserts the same data.")


if __name__ == "__main__":
    main()
