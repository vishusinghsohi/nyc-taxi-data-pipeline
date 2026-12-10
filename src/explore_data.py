from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent

TAXI_FILE = PROJECT_ROOT / "data" / "raw" / "yellow_tripdata_2024-01.parquet"
ZONE_FILE = PROJECT_ROOT / "data" / "raw" / "taxi_zone_lookup.csv"

print("Loading NYC Taxi dataset...")

taxi_df = pd.read_parquet(TAXI_FILE)
zones_df = pd.read_csv(ZONE_FILE)

print("\n--- TAXI DATASET ---")
print("Rows and columns:", taxi_df.shape)

print("\nColumn names:")
print(taxi_df.columns.tolist())

print("\nFirst 5 records:")
print(taxi_df.head())

# Zone lookup information
print("\n--- TAXI ZONE DATASET ---")
print("Rows and columns:", zones_df.shape)
print(zones_df.head())

print("\nData exploration completed!")

print("\n--- DATA QUALITY CHECKS ---")

print("Missing values:")
print(taxi_df.isnull().sum())

print("\nDuplicate records:")
print(taxi_df.duplicated().sum())

print("\ncolumn data types:")
print(taxi_df.dtypes)

print("\nTrip distance statistics:")
print(taxi_df["trip_distance"].describe())

print("\nUnique pickup locations:")
print(taxi_df["PULocationID"].nunique())

print("\nUnique dropofflocation:")
print(taxi_df["DOLocationID"].nunique())

print("\nData quality assessement completed!")

print("\n--- INVESTIGATING SUSPICIOUS RECORDS ---")

# Calculate trip duration in minutes
taxi_df["trip_duration_minutes"] = (
    taxi_df["tpep_dropoff_datetime"] - taxi_df["tpep_pickup_datetime"]
).dt.total_seconds() / 60

# Check trip duration
print("\nTrip duration statistics:")
print(taxi_df["trip_duration_minutes"].describe())

# Check zero or negative distances
print("\nTrips with zero distance:")
print((taxi_df["trip_distance"] == 0).sum())

print("\nTrips with negative distance:")
print((taxi_df["trip_distance"] < 0).sum())

print("\nTrips with negative fares:")
print((taxi_df["fare_amount"] < 0).sum())

print("\nTrips with zero fares:")
print((taxi_df["fare_amount"] == 0).sum())

# Display 10 trips with the highest distances
print("\n10 trips with highest distances:")
print(
    taxi_df.nlargest(10, "trip_distance")[
        ["trip_distance", "fare_amount", "tpep_pickup_datetime", "tpep_dropoff_datetime"]
    ]
)

print("\nSuspicious record investigation completed!")


# 8. Detailed investigation of suspicious records

columns_to_inspect = [
    "VendorID",
    "tpep_pickup_datetime",
    "tpep_dropoff_datetime",
    "trip_duration_minutes",
    "passenger_count",
    "trip_distance",
    "PULocationID",
    "DOLocationID",
    "payment_type",
    "fare_amount",
    "total_amount",
]

# Negative duration
print("\n--- NEGATIVE DURATION RECORDS ---")

negative_duration = taxi_df[taxi_df["trip_duration_minutes"] < 0]

print("Count:", len(negative_duration))
print(negative_duration[columns_to_inspect].head(10))

# Extremely long duration (over 24 hours)
print("\n--- TRIPS OVER 24 HOURS ---")

long_trips = taxi_df[taxi_df["trip_duration_minutes"] > 1440]

print("Count:", len(long_trips))
print(long_trips[columns_to_inspect].head(10))

# Extremely long distance (over 100 miles)
print("\n--- TRIPS OVER 100 MILES ---")

long_distance = taxi_df[taxi_df["trip_distance"] > 100]

print("Count:", len(long_distance))
print(long_distance[columns_to_inspect].head(10))

# Negative fares
print("\n--- NEGATIVE FARE RECORDS ---")

negative_fares = taxi_df[taxi_df["fare_amount"] < 0]

print("Count:", len(negative_fares))
print(negative_fares[columns_to_inspect].head(10))

print("\nDetailed investigation completed!")


# 9. Investigate negative fares

print("\n--- NEGATIVE FARE ANALYSIS ---")

negative_fares = taxi_df[taxi_df["fare_amount"] < 0]

print("\nNegative fares by payment type:")
print(negative_fares["payment_type"].value_counts().sort_index())

print("\nTotal amount distribution:")
print(negative_fares["total_amount"].describe())

print("\nNegative fare records with positive total amount:")
print((negative_fares["total_amount"] > 0).sum())

print("\nNegative fare records with negative total amount:")
print((negative_fares["total_amount"] < 0).sum())

print("\nSample negative fare records:")

print(
    negative_fares[
        [
            "VendorID",
            "payment_type",
            "fare_amount",
            "tip_amount",
            "total_amount",
            "tpep_pickup_datetime",
            "tpep_dropoff_datetime",
        ]
    ]
    .head(20)
    .to_string(index=False)
)

# 10. Investigate zero-distance trips

print("\n--- ZERO DISTANCE ANALYSIS ---")

zero_distance = taxi_df[taxi_df["trip_distance"] == 0]

print("Total zero-distance trips:", len(zero_distance))

print("\nZero-distance trips by payment type:")
print(zero_distance["payment_type"].value_counts().sort_index())

print("\nZero-distance trip fare statistics:")
print(zero_distance["fare_amount"].describe())

print("\nSample zero-distance records:")
print(
    zero_distance[
        [
            "VendorID",
            "passenger_count",
            "PULocationID",
            "DOLocationID",
            "fare_amount",
            "total_amount",
        ]
    ]
    .head(15)
    .to_string(index=False)
)

print("\nAdditional investigation completed!")
