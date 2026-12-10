select
    calendar_date as date_key,
    calendar_date,
    date_trunc(calendar_date, month) as month_start,
    extract(year from calendar_date) as calendar_year,
    extract(month from calendar_date) as month_number,
    format_date('%Y-%m', calendar_date) as year_month,
    mod(extract(dayofweek from calendar_date) + 5, 7) + 1 as weekday_number,
    format_date('%A', calendar_date) as weekday_name,
    extract(dayofweek from calendar_date) in (1, 7) as is_weekend
from unnest(array_concat(
    [date '1900-01-01'],
    generate_date_array(date '2009-01-01', date '2100-12-31')
)) as calendar_date
