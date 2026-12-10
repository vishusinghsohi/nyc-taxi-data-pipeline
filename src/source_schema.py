"""TLC contract shared by Arrow validation and Spark normalization."""

# canonical name, compatible physical type family, required to be present
FIELDS = {
    "VendorID": ("vendor_id", "integer", True),
    "tpep_pickup_datetime": ("pickup_local", "timestamp", True),
    "tpep_dropoff_datetime": ("dropoff_local", "timestamp", True),
    "passenger_count": ("passenger_count", "integer", False),
    "trip_distance": ("trip_distance", "number", True),
    "RatecodeID": ("rate_code", "integer", False),
    "store_and_fwd_flag": ("store_and_fwd_flag", "string", False),
    "PULocationID": ("pickup_zone_id", "integer", True),
    "DOLocationID": ("dropoff_zone_id", "integer", True),
    "payment_type": ("payment_type", "integer", True),
    "fare_amount": ("fare_amount", "number", True),
    "extra": ("extra", "number", False),
    "mta_tax": ("mta_tax", "number", False),
    "tip_amount": ("tip_amount", "number", True),
    "tolls_amount": ("tolls_amount", "number", False),
    "improvement_surcharge": ("improvement_surcharge", "number", False),
    "total_amount": ("total_amount", "number", True),
    "congestion_surcharge": ("congestion_surcharge", "number", False),
    "Airport_fee": ("airport_fee", "number", False),
    "cbd_congestion_fee": ("cbd_congestion_fee", "number", False),
}

REFERENCE_FIELDS = ("LocationID", "Borough", "Zone", "service_zone")
