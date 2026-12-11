# Power BI report and validation

Open [NYC PIPELINE.pbix](../powerbi/NYC%20PIPELINE.pbix) in Power BI Desktop. The file includes five report pages, 56 visuals, 14 Import tables, 16 active one-to-many relationships and 28 DAX measures. It preserves the original theme, a Shape Map with 263 TLC boundaries, dedicated route origin and destination slicers, and synchronized month slicers. The release review checked the report definitions and embedded model offline and recomputed both months' KPIs from the cached aggregates. CI checks the file's archive integrity. Desktop rendering, live refresh, interaction timings and screenshots remain pending. [Power BI Desktop](https://learn.microsoft.com/en-us/power-bi/fundamentals/desktop-get-the-desktop)

## Phase 12 manual Desktop checklist

Power BI Desktop launched through the Microsoft Store alias in this environment. The automation layer could neither read its accessibility state nor capture its report window. Refresh and visual acceptance therefore require a usable Desktop session. The steps below cover the five pages in one pass.

1. Launch Power BI Desktop and open `powerbi/NYC PIPELINE.pbix`. In **Transform data**, choose **Gold**, then **Advanced Editor**. Confirm `ProjectId` is `nyc-taxi-data-pipeline-515708`, `DatasetName` is `nyc_taxi_marts`, and that the source uses `GoogleBigQuery.Database`. Sign in to the BigQuery connector with the approved Google account. In **Model view**, verify Import mode and 14 tables. Inspect the 16 active relationships for expected one-to-many cardinality and filter direction. Review 28 measures against `powerbi/measures.dax`.
2. Select **Home → Refresh** once. Wait for success and check for query errors. Never change the credential or data source privacy mode to bypass a prompt. If sign-in is required, finish it through the normal Google sign-in dialog.
3. On **Executive Overview**, clear the slicer first, then select January and February individually. Confirm the figures in the table below. With a month selected, switch to each of the other four pages and confirm the same month appears. In **View → Sync slicers**, verify the month slicer is synchronized across all five pages.
4. On **Demand Intelligence**, verify the 18:00 peak for both months, with 212,788 trips in January and 224,885 in February. On **Geographic Analysis**, verify the packaged Shape Map renders, drill or select at least one taxi zone and check that configured visuals respond. Use origin and destination slicers independently and verify the origin–destination matrix. The Upper East Side South to Upper East Side North pair should show 21,883 January trips and 21,024 February trips.
5. On **Revenue and Trip Performance**, compare both months' charges, signed fare adjustments, payment categories and weighted averages. On **Data Quality and Pipeline Monitoring**, check 210,280 flagged and 90 quarantined January records and 255,013 flagged and 34 quarantined February records. The combined totals are 465,293 flagged and 124 quarantined. The original warehouse acceptance snapshot recorded January's latest successful timestamp as `2026-12-10 18:02:40.725188 UTC` and February's as `2026-12-10 18:20:28.901935 UTC`. If data has refreshed since the snapshot, compare against `nyc_taxi_marts.mart_data_quality` from the same namespace.
6. Open **Optimize → Performance Analyzer → Start recording**, select **Refresh visuals**, and capture the render timings for all five pages at one filter state. Test a month change and geographic selection and record the slowest visuals and any failures. Review all 56 visuals using the expected page counts of 11, 11, 11, 13 and 10. After the numerical checks pass, capture a screenshot of each page at **Fit to page**, with report values visible and account details outside the image. Save them locally under `.runtime/phase12/powerbi/` for review before any portfolio publication.

| Metric | January | February | Combined |
|---|---:|---:|---:|
| Source records | 2,964,624 | 3,007,526 | 5,972,150 |
| Recorded trips | 2,964,606 | 3,007,511 | 5,972,117 |
| Recorded passenger charges | $79,455,941.50 | $80,073,233.72 | $159,529,175.22 |
| Average fare | $18.18 | $18.05 | $18.11 |
| Average eligible distance | 3.29 mi | 3.22 mi | 3.26 mi |
| Average eligible duration | 15.60 min | 15.97 min | 15.79 min |

The Phase 12 dry run resolved all 14 Import queries and estimated 39,090,806 processed bytes before minimum billing increments and connector overhead. The largest individual source estimate was 16,692,600 bytes for the route mart. Desktop billed bytes require a completed refresh and a check of the resulting BigQuery jobs.

## Connection and model reference

For the existing project, open **Transform data**, select the **Gold** query and review `ProjectId` and `DatasetName` in **Advanced Editor**. Enter approved credentials in **Data source settings**, then select **Refresh** after the BigQuery scans have been approved. The current repository project uses `nyc_taxi_marts`. The following table and steps also support rebuilding the model from the serving views.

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

On Geographic Analysis, select the Shape Map and open **Format visual → Map settings**. Confirm the packaged map loads and **View map type key** shows IDs 1–263. The Location field is `Map Zone[zone_map_id]` and Color saturation uses `Pickup Trips`. If Desktop requests the boundary file again, select **Custom map → Add a map type** and load [nyc-tlc-taxi-zones.json](../powerbi/nyc-tlc-taxi-zones.json). To regenerate from TLC, run `python powerbi/build_zone_map.py` with Python and Node.js. IDs 264 and 265 are lookup-only and contribute to numeric totals. [TLC boundaries](https://www.nyc.gov/site/tlc/about/tlc-trip-record-data.page) · [Microsoft Shape Map](https://learn.microsoft.com/en-us/power-bi/visuals/power-bi-shape-map)

1. Clear filters and verify the combined Executive cards show 5,972,117 trips, $159,529,175.22 charges, $18.11 average fare, 3.26 miles and 15.79 minutes. Select January and February individually and compare the cards with the [validated KPI table](final_project_report.md). If cards round their labels, use **Show as a table** or set display units to **None** while comparing values.
2. Select January from Executive. Visit the other four pages and confirm each synced Month slicer shows January. Repeat for February and clear the selection. In Demand verify the 18:00 peak, drill through date levels, and review the weekday-by-hour matrix.
3. In Geography, confirm pickup and drop-off charts use their respective counts. Select a mapped zone to filter the geography views. Verify that route origin and destination slicers change the matrix independently. With both route slicers cleared, **Upper East Side South → Upper East Side North** recorded 21,883 January trips and 21,024 February trips.
4. In Revenue, verify signed corrections and weighted averages against the [metric definitions](data_dictionary.md). In Quality confirm 465,293 flagged and 124 quarantined records across both months. `Pipeline Seconds` displays elapsed time since initialization, which can include recovery gaps. Compare each UTC timestamp with its successful audit row.
5. Open **Optimize → Performance analyzer → Start recording**, select **Refresh visuals**, then repeat the Month and Geography interactions. Record page, filter state, elapsed time and the slowest visuals. Review at **Fit to page** for clipped headings, crowded axes and readable matrix labels. Save screenshots only after the cards, map and filters have passed. A publish or service refresh requires separate approval. [Performance analyzer](https://learn.microsoft.com/en-us/power-bi/create-reports/desktop-performance-analyzer)
