from pathlib import Path

import pandas as pd
import logging


# =====================================================
# PATH
# =====================================================

BASE_PATH = Path(
    "data/processed/dataset_aeris_final_merged_all.csv"
)

FORECAST_PATH = Path(
    "data/processed/weather_forecast_historical_raw.parquet"
)

OUTPUT_PATH = Path(
    "data/processed/dataset_aeris_v3.2_forecast_ready.parquet"
)


HORIZONS = [1, 6, 12, 24, 48]


FORECAST_VARIABLES = [

    "temperature_2m_forecast",

    "relative_humidity_2m_forecast",

    "surface_pressure_forecast",

    "wind_speed_10m_forecast",

    "wind_direction_10m_forecast",

    "boundary_layer_height_forecast",

    "dew_point_2m_forecast",

    "vapour_pressure_deficit_forecast",

    "cloud_cover_forecast",

    "precipitation_forecast",

    "shortwave_radiation_forecast",

]


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(message)s"
)



# =====================================================
# LOAD
# =====================================================

def load_data():

    logging.info("Loading AERIS dataset")

    aeris = pd.read_csv(BASE_PATH)


    logging.info(
        f"AERIS rows : {len(aeris):,}"
    )


    logging.info(
        "Loading forecast raw"
    )


    forecast = pd.read_parquet(
        FORECAST_PATH
    )


    logging.info(
        f"Forecast rows : {len(forecast):,}"
    )


    return aeris, forecast




# =====================================================
# TIME PREP
# =====================================================

def prepare_time(aeris, forecast):


    aeris["datetime_utc"] = pd.to_datetime(
        aeris["datetime_utc"],
        utc=True
    )


    forecast[
        "forecast_run_initialized_utc"
    ] = pd.to_datetime(
        forecast[
            "forecast_run_initialized_utc"
        ],
        utc=True
    )


    forecast[
        "forecast_valid_utc"
    ] = pd.to_datetime(
        forecast[
            "forecast_valid_utc"
        ],
        utc=True
    )


    return aeris, forecast





# =====================================================
# FEATURE BUILD
# =====================================================

def create_forecast_features(
    aeris,
    forecast
):


    logging.info(
        "Creating forecast horizon features"
    )


    output = aeris.copy()



    forecast = forecast[
        [
            "target_name",
            "forecast_run_initialized_utc",
            "forecast_valid_utc",
            "model_lead_h"
        ]
        +
        FORECAST_VARIABLES
    ]



    for h in HORIZONS:


        logging.info(
            f"Processing horizon +{h}h"
        )


        temp = forecast.copy()



        # ---------------------------------
        # observation time
        # ---------------------------------

        temp["datetime_utc"] = (

            temp["forecast_valid_utc"]

            -
            pd.Timedelta(hours=h)

        )



        # rename features

        rename = {}

        for col in FORECAST_VARIABLES:

            rename[col] = (

                col.replace(
                    "_forecast",
                    f"_forecast_{h}h"
                )

            )


        temp = temp.rename(
            columns=rename
        )



        # ---------------------------------
        # anti leakage
        # ---------------------------------

        temp = temp[

            temp[
                "forecast_run_initialized_utc"
            ]

            <=

            temp[
                "datetime_utc"
            ]

        ]



        # ---------------------------------
        # choose latest forecast
        # ---------------------------------

        temp = temp.sort_values(

            [
                "target_name",

                "datetime_utc",

                "forecast_run_initialized_utc"

            ]

        )


        temp = temp.drop_duplicates(

            [

                "target_name",

                "datetime_utc"

            ],

            keep="last"

        )



        # remove metadata

        temp = temp[

            [
                "target_name",

                "datetime_utc"

            ]

            +

            list(rename.values())

        ]



        # ---------------------------------
        # merge
        # ---------------------------------

        output = output.merge(

            temp,

            on=[

                "target_name",

                "datetime_utc"

            ],

            how="left"

        )


    return output





# =====================================================
# MAIN
# =====================================================

def main():


    aeris, forecast = load_data()



    aeris, forecast = prepare_time(
        aeris,
        forecast
    )



    result = create_forecast_features(

        aeris,

        forecast

    )



    logging.info(
        "Checking result"
    )



    print(
        "Shape:",
        result.shape
    )



    print(
        "\nForecast missing rate:"
    )


    print(

        result.filter(
            like="forecast"
        )

        .isna()

        .mean()

        .sort_values()

        .head(30)

    )



    result.to_parquet(

        OUTPUT_PATH,

        index=False

    )


    logging.info(

        f"Saved -> {OUTPUT_PATH}"

    )




if __name__ == "__main__":

    main()