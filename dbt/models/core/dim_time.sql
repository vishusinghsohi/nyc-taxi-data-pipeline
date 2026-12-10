select
    hour_number as time_key,
    hour_number,
    if(hour_number = -1, 'Unknown', format('%02d:00', hour_number)) as hour_label
from unnest(generate_array(-1, 23)) as hour_number
