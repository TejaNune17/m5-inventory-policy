# Inventory policy simulation on Walmart M5 data

**Question:** given historical retail demand, what reorder policy reaches a 95% service level at the lowest total inventory cost, and how much does a forecast-driven policy beat simpler rules? Service level here means cycle service level (CSL): the share of order cycles with no lost sales.

**Result** (1,000 item-store series, 364 days simulated daily, 7-day lead time, empirical safety stock, $20 per order):

| Policy | Fill rate | CSL | Total cost | vs static | 95% CI |
|---|---:|---:|---:|---:|---|
| P1 static (full history) | 99.36% | 88.4% | $111,424 | 0.0% | n/a |
| P2 forecast-driven (LightGBM, refreshed every 28 days) | 99.43% | 84.8% | $106,844 | -4.1% | -5.7% to -2.8% |
| P2_ma (same, moving-average forecast) | 98.98% | 78.5% | $116,756 | +4.8% | +2.2% to +7.6% |

- **95% CSL:** only the static policy with empirical safety stock reaches it: 95.5% CSL for $112,936 at a 99% target. The forecast-driven policy tops out at 92.6% to 94.3% CSL.
- **At equal service the forecast pays:** at 90% achieved CSL, P2 costs 3.5% less than P1 at $20 per order, and 7.6% less at $2 per order.
- **The gain is robust:** P2 beats P1 by 3.8% to 4.5% across 5 seeds, 4.1% to 6.3% across order costs from $1 to $20, and 3.5% to 5.0% across 9 lead-time scenarios. It is cheaper on 57.5% of series.
- **Accuracy metrics did not pick the winner, inventory outcomes did.** WAPE ranks LightGBM last of the top three (0.759 vs 0.749 ETS). Revenue-weighted RMSSE ranks it first (0.743 vs 0.749). Driving the policy with LightGBM instead of a moving average cuts cost 8.5% (CI -10.9% to -6.5%).

Limitation: M5 contains sales, not stock on hand. Inventory is simulated against observed sales treated as demand. Costs are assumed; order cost is swept from $1 to $20 because it drives the results.

![Cost vs achieved cycle service level](docs/figures/service_cost_curve.png)

Power BI report (opens on a plain-English "Start Here" page; [all pages](powerbi/screenshots/)):

![Executive Summary page](powerbi/screenshots/01_executive.png)

Full write-up: [docs/case_study.md](docs/case_study.md). All numbers: [docs/results.md](docs/results.md) (generated).

---

## What is in the repo

| Step | Code | Output |
|---|---|---|
| Ingest 59M daily rows into DuckDB | `src/ingest.py`, `sql/00_schema.sql` | `data/warehouse.duckdb` |
| Data quality and reconciliation | `src/dq.py`, `sql/01_data_quality.sql` | [docs/dq_report.md](docs/dq_report.md) |
| ABC-XYZ segmentation (SQL, cross-checked in Python) and 1,000-series sample | `src/segment.py`, `sql/02_abc_xyz.sql` | ![ABC-XYZ](docs/figures/abc_xyz_matrix.png) |
| Forecasting: naive, seasonal naive, MA, ETS, LightGBM; rolling origin | `src/forecast.py`, `src/metrics.py` | ![WAPE](docs/figures/wape_by_model_xyz.png) |
| Inventory simulation: 4 policies x 70 scenarios, 2 safety-stock methods | `src/simulate.py` | `policy_results`, `policy_summary` |
| Marts for Power BI, figures, results | `src/report.py`, `sql/03_marts.sql` | `powerbi/data/` (CSV + Parquet), [docs/results.md](docs/results.md) |

Assumptions: [docs/assumptions.md](docs/assumptions.md). Judgment calls: [docs/decisions.md](docs/decisions.md). Method: [docs/methodology.md](docs/methodology.md). Dashboard build guide and DAX: [powerbi/](powerbi/).

## Run it

Requires Python 3.11, GNU make, and a Kaggle account that has accepted the [M5 Forecasting - Accuracy](https://www.kaggle.com/competitions/m5-forecasting-accuracy) rules. Token setup: [data/README.md](data/README.md).

```
make setup   # create .venv and install requirements
make all     # tests, download, load, DQ, segment, forecast, simulate, report
```

`make test` runs the unit tests. They check metrics and the simulation against hand-computed examples, and check forecasting for leakage. Every constant is in `config/assumptions.yaml`.

Measured on a 16-thread, 16 GB laptop: ingest 13.6 min, data quality 30 s, simulation 111 s (70 scenarios), report 5 s. Forecasting (16 LightGBM trainings plus 4,000 ETS fits) is the longest step.

## Stack

Python 3.11 (pandas, numpy, statsmodels, LightGBM, scipy), DuckDB SQL, matplotlib, Power BI, pytest, make.
