# Power BI build and validation

The repository supplies BigQuery Gold views, [Power Query](../powerbi/import.pq), [DAX measures](../powerbi/measures.dax), a [theme](../powerbi/theme.json), and a converter for the official TLC zone boundaries. Finish report assembly in Power BI Desktop. A PBIX and a published report are pending.

## Connect the semantic model

1. In Desktop, select **Get data → Google BigQuery**, authenticate with a Google account with BigQuery Job User on the query project and Data Viewer access to the Gold dataset. The underlying views read Core and Audit, so grant access to those dependencies or have an administrator configure authorized views. The repository's Power Query sets `UseStorageApi=false` for the small aggregate imports. Check the billing project and dataset namespace.
2. Choose **Import**. These monthly aggregates refresh in batches and are small. DirectQuery runs BigQuery queries during report interactions and increases latency and scan volume. Enable a service-side refresh only if publishing, access and cost have been approved. [Microsoft BigQuery connector](https://learn.microsoft.com/en-us/power-query/connectors/googlebigquery)
3. Import these objects and rename the tables. Set zone, payment and hour keys to Whole Number, date columns to Date, and money columns to Fixed Decimal Number. Set UTC run timestamps to Date/Time. Turn off auto date/time.

| Desktop table | Gold object |
|---|---|
| Month | `pbi_month` |
| Date | `pbi_date` |
| Pickup Zone | `pbi_zone` |
| Drop-off Zone | Reference query to Pickup Zone |
| Map Zone | Reference query to Pickup Zone |
| Payment | `pbi_payment` |
| Time | `pbi_time` |
| Performance | `mart_daily_performance` |
| Hourly | `mart_hourly_demand` |
| ZoneDemand | `mart_zone_demand` |
| Routes | `mart_origin_destination` |
| Patterns | `mart_trip_patterns` |
| Quality | `mart_data_quality` |
| QualityRules | `pbi_quality_rules` |

4. In Model view remove automatic relationships. Create active one-to-many relationships with a single filter direction from dimension to mart using the following keys.

| One side | Many side |
|---|---|
| Month[source_month] | Date[month_start], Quality[source_month], QualityRules[source_month] |
| Date[calendar_date] | Performance, Hourly, ZoneDemand, Routes, Patterns [pickup_date] |
| Pickup Zone[zone_key] | Performance, Hourly, Routes, Patterns [pickup_zone_key] |
| Drop-off Zone[zone_key] | Routes[dropoff_zone_key] |
| Map Zone[zone_key] | ZoneDemand[zone_key] |
| Payment[payment_key] | Performance[payment_key] |
| Time[time_key] | Hourly[pickup_hour] |

5. Mark `Date` as a date table with `calendar_date` when the imported months form a contiguous interval. If months are missing, import the full date dimension with its 1900 sentinel excluded and leave the month relationship in place. Sort weekday name by weekday number and hour label by time key. Create a Year → Month → Date drill-down hierarchy. Create each measure from the DAX file separately. Format amounts as USD, ratios as percentages and distance and duration to one decimal.
6. Select **View → Themes → Browse for themes** and apply the JSON. Use a 16:9 canvas, left-aligned titles and consistent filter and card positions. Sync the shared Month slicer across pages. Place pickup borough and zone slicers on Executive, Demand and Revenue. On Geography use the Map Zone slicers for role-based visuals and the role-playing slicers for Routes. Keep Quality at source-month grain.

## Page layout

| Page | Build |
|---|---|
| Executive Overview | Top row cards for Recorded Trips, Recorded Charges, Average Fare, Average Distance and Average Duration. Below, use the Date hierarchy and Recorded Trips for a monthly trend with drill-down. Add the metric scope in a tooltip. |
| Demand Intelligence | Hourly Recorded Trips by `Time[hour_label]`, weekday columns by `Date[weekday_name]`, Weekday/Weekend bars using Trips per Observed Day, and a Peak Hour card. Build a matrix with weekday rows, hour columns and background conditional formatting on volume. |
| Geographic Analysis | Shape map with Map Zone's string key and Pickup Trips. Add borough bars, a descending Top N pickup-zone bar chart, and a separate drop-off bar chart. Use a route matrix with Pickup Zone rows and Drop-off Zone columns and Route Recorded Trips. Keep route and role-based slicer interactions separate. |
| Revenue and Trip Performance | Line chart of fares and charges by pickup date, zone bars for recorded charges, payment bars, and a distance-band by duration-band matrix. Display Recorded Tips and Credit Card Recorded Tips separately. Include a tooltip for negative fares and signed corrections. |
| Data Quality and Pipeline Monitoring | Cards for Processed, Unflagged, Flagged and Quarantined Records. Use a descending rule-violation bar chart, missing passenger count card, and a month table with pipeline seconds and latest successful UTC run. |

## Geographic boundaries and acceptance

From the repository root, run `python powerbi/build_zone_map.py` using the project Python and Node.js. Add a Shape Map visual and load `.runtime/taxi-map/taxi-zones.topojson` via **Format visual → Map settings → Map type → Custom map**. Add a text copy of `Map Zone[zone_key]` as Location and Pickup Trips as Color saturation. In the map key preview, confirm the official zone IDs match. Unmapped and lookup-only IDs still contribute to tables and totals. [TLC lookup and shapefile](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) · [Microsoft Shape Map](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-shape-map)

Compare Executive totals with `python -m src.benchmark --year 2024 --month 1 --execute` and repeat for February. Confirm month and borough filtering, drill-down, direction of route pairs and the UTC refresh card. Refer to [metric definitions](data_dictionary.md) for denominators. Save the PBIX locally. If publishing is approved, validate the service-side connection, refresh and report access before sharing.
