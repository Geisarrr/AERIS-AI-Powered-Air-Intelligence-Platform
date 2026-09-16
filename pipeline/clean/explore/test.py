import pandas as pd

df = pd.read_parquet(
"data/processed/weather_forecast_historical_raw.parquet"
)

print(
df[
[
"forecast_run_initialized_utc",
"forecast_valid_utc",
"model_lead_h"
]
]
.head(20)
)