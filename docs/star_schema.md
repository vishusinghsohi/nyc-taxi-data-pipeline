# Star schema and dbt lineage

```mermaid
erDiagram
    DIM_DATE ||--o{ FACT_TAXI_TRIPS : calendar_date
    DIM_TIME ||--o{ FACT_TAXI_TRIPS : pickup_hour
    DIM_TAXI_ZONE ||--o{ FACT_TAXI_TRIPS : pickup_zone
    DIM_TAXI_ZONE ||--o{ FACT_TAXI_TRIPS : dropoff_zone
    DIM_PAYMENT ||--o{ FACT_TAXI_TRIPS : payment
    DIM_VENDOR ||--o{ FACT_TAXI_TRIPS : recording_vendor
    DIM_RATE_CODE ||--o{ FACT_TAXI_TRIPS : fare_rate
    FACT_TAXI_TRIPS {
        string trip_id PK
        date source_month
        int source_row_number
        date date_key FK
        int time_key FK
        int pickup_zone_key FK
        int dropoff_zone_key FK
        int payment_key FK
        int vendor_key FK
        int rate_code_key FK
    }
```

The fact grain is one physical source record. Its key combines the source month, full SHA-256 of the raw Parquet and the zero-based physical row index exposed by Spark. The key stays stable for byte-identical inputs and legitimate identical records retain distinct identities. The full-row fingerprint is separate and flags exact duplicate candidates. A revised source file receives new identities and requires a deliberate migration to a separate versioned Bronze namespace. Zone IDs are role-playing dimension keys. Existing TLC codes can serve as conformed integer keys. Missing or unmapped keys link to explicit sentinel dimension rows. The rate-code dimension supports comparing negotiated, airport and standard fare records.

```mermaid
flowchart LR
    ST[silver_trips] --> SV[stg_taxi_trips]
    Z[taxi_zones] --> ZV[stg_taxi_zones] --> DZ[dim_taxi_zone]
    SV --> INT[int_trip_keys]
    D[Payment vendor and rate dimensions] --> INT
    INT --> FT[fact_taxi_trips]
    FT --> GR[Performance hourly zone route and trip-pattern marts]
    GR --> BI[Power BI projections and views]
    QA[silver_quality and pipeline_runs] --> MQ[mart_data_quality] --> BI
```

The fact and detailed marts partition on the source month. Serving views aggregate already-reduced data. The staging views normalize monetary columns to cents, and the intermediate model assigns dimension keys and applies a source-month filter. Preserve historical partitions by rerunning each input month when changing model definitions. `full_refresh=false` guards against an unintentional history replacement. [dbt BigQuery configurations](https://docs.getdbt.com/reference/resource-configs/bigquery-configs)
