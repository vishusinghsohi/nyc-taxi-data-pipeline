from pathlib import Path

import pandas as pd

# 1. Define project paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent

RAW_FILE = PROJECT_ROOT / "data" / "raw" / "yellow_tripdata_2024-01.parquet"
OUTPUT_DIR = PROJECT_ROOT / "data" / "processed"
OUTPUT_FILE = OUTPUT_DIR / "yellow_taxi_processed_2024-01.parquet"

# 2. Create output directory if it doesn't exist
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 3. Load raw taxi data
print("Loading raw NYC Taxi data...")

df = pd.read_parquet(RAW_FILE)

print("Original records:", len(df))

# 4. Calculate trip duration
df["trip_duration_minutes"] = (
    df["tpep_dropoff_datetime"] - df["tpep_pickup_datetime"]
).dt.total_seconds() / 60

# 5. Create analytical date and time columns
df["pickup_date"] = df["tpep_pickup_datetime"].dt.date
df["pickup_hour"] = df["tpep_pickup_datetime"].dt.hour
df["pickup_day_of_week"] = df["tpep_pickup_datetime"].dt.day_name()
df["pickup_month"] = df["tpep_pickup_datetime"].dt.month

# 6. Create data quality flags
df["is_valid_duration"] = df["trip_duration_minutes"] > 0

df["is_duration_over_24h"] = df["trip_duration_minutes"] > 1440

df["is_zero_distance"] = df["trip_distance"] == 0

df["is_extreme_distance"] = df["trip_distance"] > 100

df["is_negative_fare"] = df["fare_amount"] < 0

df["is_negative_total"] = df["total_amount"] < 0

df["is_missing_passenger_count"] = df["passenger_count"].isna()

# 7. Generate a data quality summary
print("\n--- PROCESSING SUMMARY ---")

print("Total records:", len(df))

print("Invalid duration records:", (~df["is_valid_duration"]).sum())

print("Trips over 24 hours:", df["is_duration_over_24h"].sum())

print("Zero-distance trips:", df["is_zero_distance"].sum())

print("Extreme-distance trips:", df["is_extreme_distance"].sum())

print("Negative-fare records:", df["is_negative_fare"].sum())

print("Missing passenger counts:", df["is_missing_passenger_count"].sum())

# 8. Save processed data
print("\nSaving processed dataset...")

df.to_parquet(OUTPUT_FILE, index=False, compression="snappy")

print("\nProcessing completed successfully!")
print("Output file:", OUTPUT_FILE)
print("Processed records:", len(df))
