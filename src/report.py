"""Build marts (sql/03_marts.sql), export them to CSV for Power BI, and draw the report figures."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.ticker
import numpy as np
import pandas as pd

from common import ROOT, connect, load_config, path

MARTS = ["mart_kpi", "mart_abc_xyz", "mart_forecast_accuracy", "mart_forecast_summary", "mart_policy_results",
         "mart_service_cost_curve", "mart_order_cost_sensitivity", "dim_calendar", "dim_item", "dim_store"]
PARQUET_MARTS = {"mart_policy_results"}   # too large for CSV in git; Power BI reads Parquet natively


def fig_matrix(con, out):
    m = con.execute("SELECT abc, xyz, series, revenue_share FROM mart_abc_xyz").df()
    fig, axes = plt.subplots(1, 2, figsize=(9, 3.8))
    for ax, col, title, fmt in [(axes[0], "series", "Series count", "{:,.0f}"),
                                (axes[1], "revenue_share", "Revenue share", "{:.1%}")]:
        grid = m.pivot(index="abc", columns="xyz", values=col).reindex(index=list("ABC"), columns=list("XYZ")).fillna(0)
        vals = grid.to_numpy()
        ax.imshow(vals, cmap="Blues")
        for (r, c), v in np.ndenumerate(vals):
            ax.text(c, r, fmt.format(v), ha="center", va="center", fontsize=9,
                    color="white" if v > 0.6 * vals.max() else "black")
        ax.set_xticks(range(3), list("XYZ"))
        ax.set_yticks(range(3), list("ABC"))
        ax.set_title(title)
    fig.suptitle("ABC-XYZ matrix, all series, 52 weeks before simulation")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


POLICY_STYLE = {"P0_naive": "tab:gray", "P1_static": "tab:blue", "P2_forecast": "tab:green", "P2_ma": "tab:orange"}


def fig_curve(con, out, method: str, goal: float):
    """Total cost vs achieved cycle service level, one panel per sweep order cost."""
    c = con.execute(f"SELECT * FROM mart_service_cost_curve WHERE ss_method = '{method}'").df()
    costs = sorted(c.order_cost_per_order.unique())
    fig, axes = plt.subplots(1, len(costs), figsize=(5.2 * len(costs), 4.2))
    for ax, S in zip(np.atleast_1d(axes), costs):
        for pol, g in c[c.order_cost_per_order == S].groupby("policy"):
            g = g.sort_values("target_service_level")
            ax.plot(g.cycle_service_level, g.total_cost, marker="o", ms=4, label=pol, color=POLICY_STYLE[pol])
        ax.axvline(goal, color="black", ls="--", lw=1)
        ax.text(goal, ax.get_ylim()[1], f" {goal:.0%} goal", va="top", fontsize=8)
        ax.set_title(f"${S:g} per order")
        ax.set_xlabel("achieved cycle service level")
        ax.set_ylabel("total cost, 364 days, 1,000 series ($)")
        ax.yaxis.set_major_formatter(matplotlib.ticker.StrMethodFormatter("{x:,.0f}"))
        ax.xaxis.set_major_formatter(matplotlib.ticker.PercentFormatter(1.0, decimals=0))
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    fig.suptitle(f"Cost vs achieved cycle service level, {method} safety stock, targets 85% to 99.9%")
    fig.tight_layout()
    fig.savefig(out, dpi=150)
    plt.close(fig)


def paired_bootstrap(a: np.ndarray, b: np.ndarray, n: int, seed: int) -> dict:
    """Relative difference sum(b)/sum(a) - 1 with a 95% percentile CI from resampling series (paired)."""
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(a), (n, len(a)))
    boots = b[idx].sum(axis=1) / a[idx].sum(axis=1) - 1
    lo, hi = np.percentile(boots, [2.5, 97.5])
    return dict(delta_pct=round((b.sum() / a.sum() - 1) * 100, 1), ci_low_pct=round(lo * 100, 1),
                ci_high_pct=round(hi * 100, 1), share_series_cheaper_pct=round((b < a).mean() * 100, 1))


def md_table(df) -> str:
    cols = list(df.columns)
    out = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    out += ["| " + " | ".join(str(v) for v in row) + " |" for row in df.itertuples(index=False)]
    return "\n".join(out)


def results_md(con, cfg, out) -> None:
    """Headline numbers for README and case study. Generated; do not edit by hand."""
    q = lambda s: con.execute(s).df()
    goal = cfg["service_level_goal"]
    head = cfg["inventory"]["headline_method"]
    n_boot, seed = cfg["scenarios"]["bootstrap_resamples"], cfg["random_seed"]

    # 1. Policy comparison with paired bootstrap CIs, base scenario per method
    kpi = q("""SELECT ss_method, policy, round(fill_rate * 100, 2) AS fill_rate_pct,
                      round(cycle_service_level * 100, 1) AS csl_pct, cycles_evaluated, median_orders,
                      round(avg_inventory_value) AS avg_inventory_value, round(holding_cost) AS holding,
                      round(order_cost) AS ordering, round(lost_margin) AS lost_margin, round(total_cost) AS total_cost,
                      round(cost_delta_vs_static * 100, 1) AS cost_vs_p1_pct
               FROM mart_kpi ORDER BY ss_method, policy""")
    res = q("""SELECT scenario, ss_method, scenario_kind, order_cost_per_order, seed, policy, series_idx, total_cost
               FROM mart_policy_results WHERE scenario_kind IN ('base', 'order_cost', 'seed')""")
    piv = res.pivot_table(index=["scenario", "ss_method", "scenario_kind", "order_cost_per_order", "seed", "series_idx"],
                          columns="policy", values="total_cost").reset_index()
    comps = [("P1_static", "P2_forecast"), ("P1_static", "P2_ma"), ("P2_ma", "P2_forecast"), ("P0_naive", "P1_static")]
    boot_rows = []
    for (scen, m, kind, S, sd), g in piv.groupby(["scenario", "ss_method", "scenario_kind", "order_cost_per_order", "seed"]):
        for a, b in comps:
            if kind != "base" and (a, b) != ("P1_static", "P2_forecast"):
                continue
            boot_rows.append(dict(ss_method=m, kind=kind, order_cost=S, seed=sd, comparison=f"{b} vs {a}",
                                  **paired_bootstrap(g[a].to_numpy(), g[b].to_numpy(), n_boot, seed)))
    boot = pd.DataFrame(boot_rows)
    boot_base = boot[boot.kind == "base"].drop(columns=["kind", "order_cost", "seed"])
    boot_oc = boot[boot.kind.isin(["base", "order_cost"]) & (boot.comparison == "P2_forecast vs P1_static")].drop(
        columns=["kind", "seed", "comparison"]).sort_values(["ss_method", "order_cost"])
    boot_seed = boot[(boot.kind.isin(["base", "seed"])) & (boot.comparison == "P2_forecast vs P1_static")].groupby(
        "ss_method").agg(seeds=("seed", "count"), delta_min_pct=("delta_pct", "min"), delta_max_pct=("delta_pct", "max"),
                         ci_low_min_pct=("ci_low_pct", "min"), ci_high_max_pct=("ci_high_pct", "max")).reset_index()

    # 2. The business question: cheapest configuration with achieved CSL >= goal
    curve = q("SELECT * FROM mart_service_cost_curve")
    met = curve[curve.cycle_service_level >= goal]
    answer = (met.sort_values("total_cost").groupby(["order_cost_per_order"]).head(1)
              [["order_cost_per_order", "ss_method", "policy", "target_service_level", "cycle_service_level",
                "fill_rate", "total_cost"]].sort_values("order_cost_per_order"))
    answer["cycle_service_level"] = (answer.cycle_service_level * 100).round(1)
    answer["fill_rate"] = (answer.fill_rate * 100).round(2)
    answer["total_cost"] = answer.total_cost.round()
    reach = curve.groupby(["ss_method", "order_cost_per_order", "policy"]).agg(
        max_csl_pct=("cycle_service_level", lambda s: round(s.max() * 100, 1))).reset_index()
    reach[f"reaches_{goal:.0%}"] = reach.max_csl_pct >= goal * 100
    # cost at a common achieved CSL, interpolated along each sweep (policies compared at equal service)
    match_rows = []
    for (m, S, pol), g in curve.groupby(["ss_method", "order_cost_per_order", "policy"]):
        g = g.sort_values("cycle_service_level")
        for lvl in (0.85, 0.90):
            ok = g.cycle_service_level.min() <= lvl <= g.cycle_service_level.max()
            match_rows.append(dict(ss_method=m, order_cost=S, policy=pol, csl=lvl,
                                   cost=round(float(np.interp(lvl, g.cycle_service_level, g.total_cost))) if ok else None))
    match = pd.DataFrame(match_rows).pivot_table(index=["ss_method", "order_cost", "csl"], columns="policy",
                                                 values="cost").reset_index()
    match["P2_vs_P1_pct"] = ((match["P2_forecast"] / match["P1_static"] - 1) * 100).round(1)
    sweep_tbl = curve[curve.ss_method == head][["order_cost_per_order", "policy", "target_service_level",
                                               "cycle_service_level", "fill_rate", "total_cost"]].copy()
    sweep_tbl["cycle_service_level"] = (sweep_tbl.cycle_service_level * 100).round(1)
    sweep_tbl["fill_rate"] = (sweep_tbl.fill_rate * 100).round(2)
    sweep_tbl["total_cost"] = sweep_tbl.total_cost.round()

    # 3. Order cost sensitivity
    oc = q("""SELECT ss_method, order_cost_per_order, policy, median_orders, cycles_evaluated,
                     round(cycle_service_level * 100, 1) AS csl_pct, round(order_cost_share * 100, 1) AS order_cost_share_pct,
                     round(total_cost) AS total_cost
              FROM mart_order_cost_sensitivity ORDER BY ss_method, order_cost_per_order, policy""")

    # 4. Forecast accuracy
    acc = q("""SELECT model, round(wape, 3) AS wape, round(bias, 3) AS bias, round(mase, 3) AS mase,
                      round(rmsse, 3) AS rmsse, round(wrmsse, 3) AS rmsse_revenue_weighted
               FROM mart_forecast_summary WHERE group_type = 'all' ORDER BY rmsse_revenue_weighted""")
    acc_seg = q("""SELECT group_type AS by_, group_value AS class, model, round(wape, 3) AS wape
                   FROM mart_forecast_summary WHERE group_type IN ('abc', 'xyz', 'ets_status')""").pivot(
        index=["by_", "class"], columns="model", values="wape").reset_index()
    acc_ets = q("""SELECT group_value AS ets_status, model, n_series_folds, round(wape, 3) AS wape,
                          round(rmsse, 3) AS rmsse, round(wrmsse, 3) AS rmsse_revenue_weighted
                   FROM mart_forecast_summary WHERE group_type = 'ets_status' ORDER BY ets_status, wape""")

    # 5. Lead time and cell detail for the headline method
    lt = q(f"""SELECT p.policy, s.lead_time, s.lead_time_sd, round(p.fill_rate * 100, 2) AS fill_rate_pct,
                      round(p.cycle_service_level * 100, 1) AS csl_pct, round(p.total_cost) AS total_cost,
                      round(p.cost_delta_vs_static * 100, 1) AS cost_vs_p1_pct
               FROM policy_summary p JOIN sim_scenarios s USING (scenario)
               WHERE s.ss_method = '{head}' AND s.kind IN ('base', 'lead_time')
               ORDER BY s.lead_time, s.lead_time_sd, p.policy""")
    cell = q(f"""SELECT cell, policy, round(sum(units_sold) / sum(units_demanded) * 100, 2) AS fill_rate_pct,
                        round(sum(cycles_ok) / sum(cycles_evaluated) * 100, 1) AS csl_pct, round(sum(total_cost)) AS total_cost
                 FROM mart_policy_results WHERE scenario_kind = 'base' AND ss_method = '{head}'
                 GROUP BY cell, policy ORDER BY cell, policy""")
    cell["cost_above_cheapest"] = cell["total_cost"] - cell.groupby("cell")["total_cost"].transform("min")
    best = cell.loc[cell.groupby("cell")["total_cost"].idxmin(), ["cell", "policy", "total_cost"]]
    abc = q("""SELECT abc, sum(series)::INTEGER AS series, round(sum(revenue_share) * 100, 1) AS revenue_share_pct,
                      round(sum(series_share) * 100, 1) AS series_share_pct
               FROM mart_abc_xyz GROUP BY abc ORDER BY abc""")
    ets_fb = q("""SELECT count(DISTINCT (series_idx, origin)) FILTER (WHERE method <> 'ets') AS fallback,
                         count(DISTINCT (series_idx, origin)) AS total FROM forecasts WHERE model = 'ets'""")

    text = [
        "# Results", "", "Generated by `src/report.py` from the marts. Do not edit by hand.", "",
        f"Service level means cycle service level (CSL): the share of order cycles with no lost sales. Goal: {goal:.0%}.",
        f"Headline safety-stock method: {head}. Base scenario: per-cell targets, L = 7, sigma_L = 1, $20 per order, "
        "1,000 series, 364 days.", "",
        f"## 1. Which configuration reaches {goal:.0%} CSL at the lowest cost", "",
        "Cheapest tested configuration with achieved CSL at or above the goal, per order cost "
        "(sweeps over targets, both safety-stock methods, all policies):", "", md_table(answer), "",
        "Highest CSL each policy reaches in the sweep:", "", md_table(reach), "",
        "Total cost at equal achieved CSL (interpolated along each sweep; blank = outside the policy's range):", "",
        md_table(match), "",
        f"## 2. Forecast-driven vs static: paired bootstrap over series ({n_boot:,} resamples)", "",
        md_table(boot_base), "",
        "P2_forecast vs P1_static across order costs (base targets):", "", md_table(boot_oc), "",
        f"P2_forecast vs P1_static across seeds ({cfg['random_seed']} plus {cfg['scenarios']['replicate_seeds']}):", "",
        md_table(boot_seed), "",
        "## 3. Policy comparison, base scenario", "", md_table(kpi), "",
        "## 4. Order cost sensitivity (base targets)", "", md_table(oc), "",
        f"## 5. Service level sweep, {head} safety stock", "", md_table(sweep_tbl), "",
        "## 6. Forecast accuracy, 4 folds x 28 days, 1,000 series", "", md_table(acc), "",
        "WAPE by segment, including whether ETS actually fit or fell back to the moving average:", "",
        md_table(acc_seg), "", md_table(acc_ets), "",
        f"ETS fell back to the 28-day moving average on {int(ets_fb.fallback[0]):,} of {int(ets_fb.total[0]):,} series-folds.",
        "",
        "## 7. ABC classes, all 30,490 series", "", md_table(abc), "",
        f"## 8. Lead time scenarios, {head} safety stock", "", md_table(lt), "",
        f"## 9. Base scenario by ABC-XYZ cell, {head} safety stock", "", md_table(cell), "",
        "Lowest total cost per cell:", "", md_table(best), "",
    ]
    out.write_text("\n".join(text), encoding="utf-8")


def main() -> None:
    cfg = load_config()
    con = connect(cfg)
    con.execute((ROOT / "sql" / "03_marts.sql").read_text(encoding="utf-8"))
    out_dir = path(cfg, "marts_dir")
    for t in MARTS:
        if t in PARQUET_MARTS:
            f = out_dir / f"{t}.parquet"
            con.execute(f"COPY (SELECT * FROM {t}) TO '{f.as_posix()}' (FORMAT PARQUET, COMPRESSION ZSTD)")
            (out_dir / f"{t}.csv").unlink(missing_ok=True)
        else:
            f = out_dir / f"{t}.csv"
            con.execute(f"COPY (SELECT * FROM {t}) TO '{f.as_posix()}' (HEADER, DELIMITER ',')")
        n = con.execute(f"SELECT count(*) FROM {t}").fetchone()[0]
        print(f"{t}: {n:,} rows -> {f.relative_to(ROOT)}")
    figs = path(cfg, "figures_dir")
    fig_matrix(con, figs / "abc_xyz_matrix.png")
    fig_curve(con, figs / "service_cost_curve.png", cfg["inventory"]["headline_method"], cfg["service_level_goal"])
    results_md(con, cfg, ROOT / "docs" / "results.md")
    con.close()


if __name__ == "__main__":
    main()
