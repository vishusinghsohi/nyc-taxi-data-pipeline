from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent

FILE_PATH = PROJECT_ROOT / "data" / "raw" / "taxi_zone_lookup.csv"

df = pd.read_csv(FILE_PATH)

print("\nDATASET SHAPE")
print(df.shape)

print("\nFIRST FIVE RECORDS")
print(df.head())

print("\nDATA TYPES")
print(df.dtypes)

print("\nMISSING VALUES")
print(df.isnull().sum())

print("\nDUPLICATE LOCATION IDs")
print(df["LocationID"].duplicated().sum())

print("\nBOROUGH DISTRIBUTION")
print(df["Borough"].value_counts())

print("\nRECORDS WITH MISSING VALUES")

print(df[df.isnull().any(axis=1)])
