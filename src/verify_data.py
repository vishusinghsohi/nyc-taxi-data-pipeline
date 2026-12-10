from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent

PROCESSED_FILE = PROJECT_ROOT / "data" / "processed" / "yellow_taxi_processed_2024-01.parquet"

df = pd.read_parquet(PROCESSED_FILE)

print("PROCESSED DATA VERIFICATION")
print("---------------------------")

print("Total rows:", len(df))
print("Total columns:", len(df.columns))

print("\nNew columns:")
print(
    [
        "trip_duration_minutes",
        "pickup_date",
        "pickup_hour",
        "pickup_day_of_week",
        "pickup_month",
        "is_valid_duration",
        "is_zero_distance",
        "is_negative_fare",
    ]
)

print("\nSample processed records:")
print(df.head())

print("\nVerification completed!")
