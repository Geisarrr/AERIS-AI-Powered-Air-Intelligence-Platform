from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd


# ============================================================
# PATH
# ============================================================

BASE_DATA = Path(
    "data/processed/dataset_aeris_final_merged_all.csv"
)

CHUNK_DIR = Path(
    "data/interim/weather_forecast_raw_chunks"
)

FORECAST_RAW_OUTPUT = Path(
    "data/processed/weather_forecast_historical_raw.parquet"
)

OUTPUT_PATH = Path(
    "data/processed/dataset_aeris_v3_forecast_ready.parquet"
)


# ============================================================
# CONFIG
# ============================================================

FORECAST_HORIZONS = [
    1,
    6,
    12,
    24,
    48,
]


FORECAST_FEATURES = [

    "temperature_2m_forecast",
    "relative_humidity_2m_forecast",
    "precipitation_forecast",
    "surface_pressure_forecast",

    "wind_speed_10m_forecast",
    "wind_direction_10m_forecast",

    "boundary_layer_height_forecast",
    "dew_point_2m_forecast",
    "vapour_pressure_deficit_forecast",

    "cloud_cover_forecast",
    "shortwave_radiation_forecast",

    "wind_gusts_10m_forecast",
    "wind_speed_100m_forecast",
    "wind_direction_100m_forecast",

]


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s",
)


# ============================================================
# LOAD CHUNKS
# ============================================================


def build_raw_forecast_dataset():

    logging.info(
        "Loading forecast chunks..."
    )


    files = sorted(
        CHUNK_DIR.glob(
            "run_*.parquet"
        )
    )


    if not files:
        raise FileNotFoundError(
            "No forecast parquet chunks found"
        )


    logging.info(
        "Chunks found : %s",
        f"{len(files):,}"
    )


    frames = []

    for i, file in enumerate(files,1):

        df = pd.read_parquet(file)

        frames.append(df)


        if i % 500 == 0:
            logging.info(
                "Loaded %s chunks",
                i
            )


    forecast = pd.concat(
        frames,
        ignore_index=True
    )


    logging.info(
        "Raw forecast rows : %s",
        f"{len(forecast):,}"
    )


    # normalize datetime

    datetime_cols = [
        "forecast_run_initialized_utc",
        "forecast_valid_utc",
    ]


    for col in datetime_cols:

        forecast[col] = pd.to_datetime(
            forecast[col],
            utc=True
        )


    forecast = forecast.drop_duplicates()


    forecast = forecast.sort_values(
        [
            "target_name",
            "forecast_valid_utc",
            "forecast_run_initialized_utc",
        ]
    )


    forecast.to_parquet(
        FORECAST_RAW_OUTPUT,
        index=False
    )


    logging.info(
        "Saved raw forecast -> %s",
        FORECAST_RAW_OUTPUT
    )


    return forecast



# ============================================================
# CREATE HORIZON FEATURES
# ============================================================


def create_forecast_features(
    forecast: pd.DataFrame
):


    logging.info(
        "Creating horizon features..."
    )


    selected = forecast[
        forecast["model_lead_h"].isin(
            FORECAST_HORIZONS
        )
    ].copy()



    selected = selected[
        [
            "target_name",
            "target_region",

            "forecast_run_initialized_utc",
            "forecast_valid_utc",

            "model_lead_h",

        ]
        +
        FORECAST_FEATURES
    ]



    # pivot horizon

    wide = selected.pivot_table(

        index=[
            "target_name",
            "target_region",
            "forecast_run_initialized_utc",
            "forecast_valid_utc",
        ],

        columns="model_lead_h",

        values=FORECAST_FEATURES,

        aggfunc="first"

    )



    wide.columns = [

        f"{feature}_{hour}h"

        for feature, hour

        in wide.columns

    ]


    wide = wide.reset_index()


    logging.info(
        "Forecast feature rows : %s",
        f"{len(wide):,}"
    )


    return wide



# ============================================================
# AS OF JOIN
# ============================================================


def merge_with_aeris(
    base: pd.DataFrame,
    forecast_features: pd.DataFrame
):

    logging.info(
        "Running AS-OF JOIN..."
    )


    base["datetime_utc"] = pd.to_datetime(
        base["datetime_utc"],
        utc=True
    )


    forecast_features[
        "forecast_run_initialized_utc"
    ] = pd.to_datetime(
        forecast_features[
            "forecast_run_initialized_utc"
        ],
        utc=True
    )


    # IMPORTANT:
    # merge_asof requires global sorting

    base = base.sort_values(
        [
            "datetime_utc",
            "target_name"
        ]
    ).reset_index(drop=True)


    forecast_features = forecast_features.sort_values(
        [
            "forecast_run_initialized_utc",
            "target_name"
        ]
    ).reset_index(drop=True)



    merged = pd.merge_asof(

        base,

        forecast_features,

        left_on="datetime_utc",

        right_on="forecast_run_initialized_utc",

        by="target_name",

        direction="backward",

        tolerance=pd.Timedelta(
            "72h"
        )

    )


    return merged



# ============================================================
# MAIN
# ============================================================


def main():

    logging.info(
        "Loading AERIS dataset..."
    )


    base = pd.read_csv(
        BASE_DATA
    )


    logging.info(
        "Base rows : %s",
        f"{len(base):,}"
    )



    forecast = build_raw_forecast_dataset()



    forecast_features = create_forecast_features(
        forecast
    )



    merged = merge_with_aeris(
        base,
        forecast_features
    )


    merged.to_parquet(
        OUTPUT_PATH,
        index=False
    )


    logging.info(
        """
====================================
AERIS V3 FORECAST DATASET COMPLETE
====================================

Output:
%s

Rows:
%s

Columns:
%s

""",
        OUTPUT_PATH,
        f"{len(merged):,}",
        f"{len(merged.columns):,}"

    )



if __name__ == "__main__":

    main()