{{ monthly_model(['pickup_zone_key', 'dropoff_zone_key', 'payment_key']) }}

select * from {{ ref('int_trip_keys') }}
