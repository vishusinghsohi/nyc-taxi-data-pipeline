from pathlib import Path

import pyarrow.parquet as pq

PROJECT_ROOT = Path(__file__).resolve().parent.parent

FILE_PATH = PROJECT_ROOT / "data" / "raw" / "yellow_tripdata_2024-01.parquet"

parquet_file = pq.ParquetFile(FILE_PATH)

print("Total rows:", parquet_file.metadata.num_rows)
print("Total columns:", parquet_file.metadata.num_columns)
print("Row groups:", parquet_file.metadata.num_row_groups)
print("File size:", FILE_PATH.stat().st_size)

print("\nColumn names:")
print(parquet_file.schema_arrow.names)

print("\nSchema:")
print(parquet_file.schema_arrow)

print("\nROW GROUP DETAILS")

for i in range(parquet_file.metadata.num_row_groups):
    row_group = parquet_file.metadata.row_group(i)

    print(f"Row group {i + 1}")
    print("Rows:", row_group.num_rows)
    print("Columns:", row_group.num_columns)
    print("Uncompressed size:", row_group.total_byte_size)


def validate_parquet(local_path):

    print(f"Validating: {local_path.name}")

    # Check 1: File exists
    if not local_path.exists():
        raise FileNotFoundError(f"File not found: {local_path}")

    # Check 2: File is not empty
    if local_path.stat().st_size == 0:
        raise ValueError("File is empty")

    # Check 3: Read Parquet metadata
    with pq.ParquetFile(local_path) as parquet_file:
        metadata = parquet_file.metadata

        # Check 4: Dataset contains records
        if metadata.num_rows == 0:
            raise ValueError("Dataset contains no records")

        # Check 5: Required columns exist
        required_columns = {
            "VendorID",
            "tpep_pickup_datetime",
            "tpep_dropoff_datetime",
            "PULocationID",
            "DOLocationID",
            "trip_distance",
            "fare_amount",
            "total_amount",
        }

        actual_columns = set(parquet_file.schema_arrow.names)

        missing_columns = required_columns - actual_columns

        if missing_columns:
            raise ValueError(f"Missing columns: {missing_columns}")

        print("Validation successful!")
        print("Rows:", metadata.num_rows)
        print("Columns:", metadata.num_columns)
        print("Row groups:", metadata.num_row_groups)

    return True
