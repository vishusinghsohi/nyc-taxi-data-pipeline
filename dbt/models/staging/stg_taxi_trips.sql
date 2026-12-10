select
    * replace (
        {% set monetary_fields = ['fare_amount', 'extra', 'mta_tax', 'tip_amount', 'tolls_amount',
            'improvement_surcharge', 'total_amount', 'congestion_surcharge', 'airport_fee', 'cbd_congestion_fee'] %}
        {% for field in monetary_fields %}
        round(safe_cast({{ field }} as numeric), 2) as {{ field }}{% if not loop.last %},{% endif %}
        {% endfor %}
    )
from {{ source('silver', 'silver_trips') }}
