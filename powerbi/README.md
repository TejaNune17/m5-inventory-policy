# Power BI build guide

The pipeline writes every table the dashboard needs to `powerbi/data/` (`make report`). Every visual reads a mart; no numbers are typed in.

## Open the saved report

`M5.pbip` is the report in Power BI Project format (`M5.Report/` and `M5.SemanticModel/`, plain-text JSON and TMDL). To open it on your machine:

1. Open `M5.pbip` in Power BI Desktop (enable *Power BI Project (.pbip) save option* under Options > Preview features if prompted).
2. Home > Transform data > Edit parameters: set `DataFolder` to the full path of this repo's `powerbi\data\` folder, including the trailing backslash.
3. Refresh.

Notes on the saved model:
- `dim_ss_method` (calculated table) links `ss_method` across `mart_policy_results`, `mart_kpi`, `mart_service_cost_curve` and `mart_order_cost_sensitivity`, so one safety-stock slicer filters every visual on a page.
- The Executive page has a page filter `scenario_kind = base`. Without it the measures add up all 70 scenarios. The policy slicer drives only the KPI cards; the bar chart and tables always show every policy.

`scripts/` holds the Python that generated the first version of the report pages. The report has been edited since, so re-running it overwrites those edits.

The steps below build the same report from scratch.

## 1. Load data

Load each file in `powerbi/data/`. CSV files: Home > Get data > Text/CSV. `mart_policy_results.parquet`: Home > Get data > Parquet.

| Table | Grain | Used on |
|---|---|---|
| `mart_kpi` | safety-stock method x policy, base scenario | Page 1 |
| `mart_policy_results` (Parquet) | scenario x policy x series | Pages 1, 4 |
| `mart_service_cost_curve` | method x order cost x policy x target | Page 4 |
| `mart_order_cost_sensitivity` | method x order cost x policy | Page 4 |
| `mart_abc_xyz` | ABC x XYZ cell, all series | Page 2 |
| `mart_forecast_accuracy` | model x fold x series | Page 3 |
| `mart_forecast_summary` | model x grouping, pre-aggregated | QA only |
| `dim_item` | item | slicers |
| `dim_store` | store | slicers |
| `dim_calendar` | day | fold dates |

In Power Query set `scenario_service_level`, `target_service_level`, and every cost and rate column to Decimal Number.

## 2. Model (star schema)

Facts: `mart_policy_results`, `mart_forecast_accuracy`. Dimensions: `dim_item`, `dim_store`, `dim_calendar`.

Relationships (single direction, many-to-one):
- `mart_policy_results[item_id]` -> `dim_item[item_id]`
- `mart_policy_results[store_id]` -> `dim_store[store_id]`
- `mart_forecast_accuracy[item_id]` -> `dim_item[item_id]`
- `mart_forecast_accuracy[store_id]` -> `dim_store[store_id]`
- `mart_forecast_accuracy[fold_start_date]` -> `dim_calendar[date]`

`mart_abc_xyz` is a small standalone summary table with no relationships. `mart_kpi`, `mart_service_cost_curve` and `mart_order_cost_sensitivity` relate only to `dim_ss_method` (see above).

## 3. Measures

Create a blank table `_Measures` and add each measure from `measures.dax`.

## 4. Pages

What the saved report contains. Each page is 1920 x 1080. The report is written for readers with no data background:

- **Plain names.** Calculated columns `policy_name` (on the four policy tables), `model_name` (on the forecast tables), and `abc_label`/`xyz_label` (on `mart_abc_xyz`) map codes to readable names, sorted by the code column. Visuals use these, and field labels are renamed per visual (for example `cycle_service_level` shows as "Restock cycles with no stockout").

  | Code | Shown as | Colour |
  |---|---|---|
  | `P0_naive` | Recent-sales rule | grey |
  | `P1_static` | Long-history rule | blue |
  | `P2_forecast` | ML forecast ★ | green |
  | `P2_ma` | Moving-avg forecast | amber |
  | `naive` / `snaive` / `ma28` / `ets` / `lgbm` | Repeat yesterday / Same day last week / 28-day average / Smoothing (ETS) / Machine learning ★ | grey / slate / amber / purple / green |

- **Fixed colours.** Each policy and model has the same colour on every chart (set per visual with `dataPoint` rules), so green (a muted jade) always marks the ML forecast. Blue has one job: the long-history rule. Storage cost is teal, sales tiers and the revenue heatmap use a gold scale, and page chrome (headers, how-to boxes, table headers) stays neutral slate.
- **Layout.** Each page has a header that states the question it answers, a green "The bottom line" box written in plain English, and (most pages) a neutral "How to read this" box. The text in those boxes is static, so update it if the results change.
- **Dark style.** Each page uses a background image (`StaticResources/RegisteredResources/bg_<page>.png`) that draws the navy gradient, the glowing header with its page icon, and, on the Executive page, the icon tiles behind the five KPI cards. Those tiles are drawn at the cards' positions, so if you move a KPI card, redraw the image too.
- **Number format.** Power BI Desktop groups digits by the PC's region (an Indian locale shows `$1,25,116`), and its format strings ignore Excel's scaling commas. So money columns in tables use per-column display units (`columnFormatting` > `labelDisplayUnits`): costs in thousands (`$125.1K`), revenue in millions (`$15.66M`). Charts and cards use automatic units.
- **Theme.** `M5.Report/StaticResources/RegisteredResources/M5Inventory.json` sets the dark panels, light text, table colours and the data colours.

### Page 0: Start Here
Text only: the problem, the four rules tested (colour-coded), the headline answer, a guide to the other pages, and a glossary of every metric.

### Page 1: Executive summary
- Slicers (in the header): buffer-stock method (`dim_ss_method`, default `empirical`) and the policy shown on the cards (`policy_name`, default ML forecast ★). Page filter `scenario_kind = base`.
- Cards: Total Cost, Cost Delta vs Static %, Cost Delta vs Naive %, Fill Rate, Cycle Service Level. The policy slicer drives these only.
- Stacked bar "Where the money goes": storage (holding), ordering and lost-profit cost per policy.
- Scorecard table: yearly cost, fill rate, clean restock cycles (CSL), cost vs the long-history rule.
- Operations table: units lost, stockout days, orders, average stock value, cost per unit sold, inventory turns, days of supply.
- Line chart "Fair comparison": `mart_service_cost_curve`, total cost against achieved CSL per policy at $20 per order. At base settings the policies reach different service levels, so this is the like-for-like comparison.

`Cost Delta vs Static %` and `Cost Delta vs Naive %` remove the filter on `policy_name` as well as `policy`, so they work in tables grouped by the friendly name.

### Page 2: Segmentation
- Slicers: sales tier (`abc_label`), demand pattern (`xyz_label`).
- Table: every column of `mart_abc_xyz` (products, shares, revenue, products simulated, service target).
- Column chart: revenue by segment, coloured by tier (A gold, B muted gold, C grey).
- Matrix heatmap: tier x pattern, Revenue Share, dark-to-gold gradient.

### Page 3: Forecast accuracy
- Slicers: forecast method, product category, demand pattern (dropdowns).
- Scorecard: WAPE, Bias, MASE, RMSSE, revenue-weighted RMSSE by method.
- Column chart: WAPE by method.
- Column chart: Bias by method. LightGBM over-forecasts (+2.3%) while ETS and MA28 under-forecast (about -2.4%). This explains why LightGBM wins on cost without winning on WAPE.
- Clustered column: WAPE by XYZ pattern and method.

The revenue-weighted RMSSE is computed on the 1,000 sampled store-item series. It is not the official M5 WRMSSE, which weights 12 aggregation levels.

### Page 4: Policy simulation
- Slicers (in the header): buffer-stock method and cost per order (default 20).
- Line chart: cost of reaching each achieved CSL, per policy (efficient frontier).
- Line chart from `mart_order_cost_sensitivity`: yearly cost per policy as order cost goes from $1 to $20.
- Table: `mart_service_cost_curve` by policy and target service level.

### Not built yet
- Forecast page: `abc` and `ets_status` slicers, WAPE by `fold_start_date` line.
- Simulation page: `Target SL` what-if slider with Selected SL cards (DAX is in `measures.dax`), and lead-time slicers with a policy chart.
- An on-hand inventory trajectory for one example series. The pipeline does not export daily simulation state yet.

## 5. Screenshots

`screenshots/` holds captures of each page from Power BI Desktop (Dec 8, 2026): `00_start_here.png`, `01_executive.png`, `02_segmentation.png`, `03_forecast.png`, `04_simulation.png`. The repo README shows `01_executive.png` and links the folder. Re-capture them (File > Export > PDF, or a screenshot tool) if the report changes.
