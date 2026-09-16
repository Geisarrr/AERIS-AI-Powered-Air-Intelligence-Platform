from __future__ import annotations

import logging
from pathlib import Path

import pandas as pd


# ============================================================
# PATH
# ============================================================

INPUT_PATH = Path(
    "data/processed/dataset_aeris_v3_forecast_ready.parquet"
)


OUTPUT_PATH = Path(
    "data/processed/dataset_aeris_v3_forecast_ready_clean.parquet"
)


REPORT_PATH = Path(
    "data/processed/aeris_v3_missing_report.csv"
)


# ============================================================
# LOGGING
# ============================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)



# ============================================================
# MAIN CLEANING
# ============================================================


def main():

    logging.info(
        "Loading dataset..."
    )


    df = pd.read_parquet(
        INPUT_PATH
    )


    logging.info(
        "Original shape : %s",
        df.shape
    )



    # --------------------------------------------------------
    # 1. CLEAN REGION DUPLICATE
    # --------------------------------------------------------

    if "target_region_x" in df.columns:

        df["target_region"] = (
            df["target_region_x"]
        )

        df = df.drop(
            columns=[
                "target_region_x"
            ]
        )


    if "target_region_y" in df.columns:

        df = df.drop(
            columns=[
                "target_region_y"
            ]
        )


    logging.info(
        "Region columns cleaned"
    )



    # --------------------------------------------------------
    # 2. DATETIME NORMALIZATION
    # --------------------------------------------------------

    datetime_cols = [

        "datetime_utc",

        "forecast_run_initialized_utc",

        "forecast_valid_utc"

    ]


    for col in datetime_cols:

        if col in df.columns:

            df[col] = pd.to_datetime(
                df[col],
                utc=True,
                errors="coerce"
            )



    # --------------------------------------------------------
    # 3. REMOVE 100% EMPTY COLUMNS
    # --------------------------------------------------------

    missing = (
        df.isna()
        .mean()
        .sort_values(
            ascending=False
        )
    )


    missing_report = (
        missing
        .reset_index()
    )


    missing_report.columns = [
        "feature",
        "missing_percentage"
    ]


    missing_report[
        "missing_percentage"
    ] *= 100


    missing_report.to_csv(
        REPORT_PATH,
        index=False
    )


    empty_cols = (
        missing[
            missing >= 1.0
        ]
        .index
        .tolist()
    )


    if empty_cols:

        logging.warning(
            "Removing %s fully empty columns",
            len(empty_cols)
        )

        logging.warning(
            "%s",
            empty_cols
        )


        df = df.drop(
            columns=empty_cols
        )


    else:

        logging.info(
            "No fully empty columns found"
        )



    # --------------------------------------------------------
    # 4. DUPLICATE CHECK
    # --------------------------------------------------------

    before = len(df)


    df = df.drop_duplicates()


    after = len(df)


    logging.info(
        "Duplicate removed : %s",
        before - after
    )



    # --------------------------------------------------------
    # 5. SORT DATASET
    # --------------------------------------------------------

    df = df.sort_values(
        [
            "target_name",
            "datetime_utc"
        ]
    ).reset_index(
        drop=True
    )



    # --------------------------------------------------------
    # SAVE
    # --------------------------------------------------------

    df.to_parquet(
        OUTPUT_PATH,
        index=False
    )


    logging.info(
        """
====================================
AERIS V3 CLEAN COMPLETE
====================================

Output:
%s

Shape:
%s

Columns:
%s

Missing report:
%s

""",
        OUTPUT_PATH,
        df.shape,
        len(df.columns),
        REPORT_PATH
    )



if __name__ == "__main__":

    main()