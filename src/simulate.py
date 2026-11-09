"""Inventory policy simulation against real daily demand for the stratified sample.

Policies (continuous (s, Q) with daily review, lost sales). Q = EOQ in every policy.
  P0 naive            demand estimate from the trailing 90 days before simulation start; fixed.
  P1 static           demand estimate from the full post-launch history before simulation start; fixed.
  P2 forecast         LightGBM 28-day forecast mean + out-of-sample LightGBM errors over the prior 3 blocks;
                      recomputed every 28 days.
  P2_ma               as P2, but driven by the 28-day moving-average forecast and its own out-of-sample errors.
                      Judges the forecast by inventory outcome rather than accuracy metric.

Reorder point, two safety-stock methods (scenario column ss_method):
  normal     ROP = d_bar * L + z * sqrt(L sigma_d^2 + d_bar^2 sigma_L^2)
  empirical  ROP = SL-quantile of Monte Carlo lead-time demand: lead time drawn as in the simulation,
             demand summed over that many consecutive days (P0/P1: of history; P2: forecast mean x lead time
             + a consecutive run of past out-of-sample errors). No normality assumption.

Timing convention: an order placed at the end of day t with lead time L is received at the start of day
t + L + 1, so it covers exactly L days of demand exposure (days t+1 .. t+L).

Outputs: tables sim_scenarios, policy_params, policy_results, policy_summary.
"""
from __future__ import annotations

from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass

import numpy as np
import pandas as pd

import metrics
from common import connect, load_config, windows

POLICIES = ["P0_naive", "P1_static", "P2_forecast", "P2_ma"]


# --- core engine (pure, unit tested) ------------------------------------------------

@dataclass
class SimResult:
    on_hand_end: np.ndarray   # end-of-day on-hand units
    sales: np.ndarray
    lost: np.ndarray
    order_qty: np.ndarray     # units ordered at end of each day (0 if none)
    orders: list              # (place_day, receive_day, qty)


def simulate_series(demand, rop, q, lead_time: int, sigma_l: float, rng: np.random.Generator,
                    initial_on_hand: float) -> SimResult:
    """Daily (s, Q) simulation with lost sales.

    demand: int array, length N. rop, q: arrays of length N (per-day policy parameters).
    Lead time per order = max(1, round(lead_time + sigma_l * N(0, 1))).
    """
    demand = np.asarray(demand, float)
    rop = np.broadcast_to(np.asarray(rop, float), demand.shape)
    q = np.broadcast_to(np.asarray(q, float), demand.shape)
    N = len(demand)
    on_hand = float(initial_on_hand)
    pipeline = np.zeros(N + 1)           # receipts by day; receipts after the horizon are dropped
    on_order = 0.0
    out_oh, out_s, out_l, out_q = (np.zeros(N) for _ in range(4))
    orders = []
    for t in range(N):
        # 1. receive
        if pipeline[t]:
            on_hand += pipeline[t]
            on_order -= pipeline[t]
        # 2. demand
        s = min(demand[t], on_hand)
        on_hand -= s
        out_s[t], out_l[t] = s, demand[t] - s
        # 3. review and order
        if on_hand + on_order <= rop[t]:
            lt = max(1, int(round(lead_time + sigma_l * rng.standard_normal())))
            qty = q[t]
            arrive = t + lt + 1
            if arrive < N:
                pipeline[arrive] += qty
            on_order += qty
            out_q[t] = qty
            orders.append((t, arrive, qty))
        # 4. end-of-day position
        out_oh[t] = on_hand
    return SimResult(out_oh, out_s, out_l, out_q, orders)


def cycle_service_level(res: SimResult) -> tuple[int, int]:
    """(orders whose lead-time window had no lost sales, orders whose lead-time window is fully observed).
    Lead-time window of an order placed end of day t and received start of day r is days t+1 .. r-1."""
    N = len(res.lost)
    ok = evaluated = 0
    for t, r, _ in res.orders:
        if r > N:
            continue
        evaluated += 1
        ok += int(res.lost[t + 1: r].sum() == 0)
    return ok, evaluated


def kpis(res: SimResult, demand, price, unit_cost: float, holding_rate: float, order_cost: float,
         days_per_year: int) -> dict:
    demand = np.asarray(demand, float)
    price = np.asarray(price, float)
    ok, ev = cycle_service_level(res)
    n_orders = int((res.order_qty > 0).sum())
    holding = float(res.on_hand_end.sum() * unit_cost * holding_rate / days_per_year)
    ordering = n_orders * order_cost
    lost_value = float((res.lost * price).sum())
    lost_margin = float((res.lost * (price - unit_cost)).sum())
    return dict(
        units_demanded=float(demand.sum()), units_sold=float(res.sales.sum()), units_lost=float(res.lost.sum()),
        fill_rate=float(res.sales.sum() / demand.sum()) if demand.sum() > 0 else np.nan,
        cycles_ok=ok, cycles_evaluated=ev, cycle_service_level=ok / ev if ev else np.nan,
        stockout_days=int((res.lost > 0).sum()), n_orders=n_orders,
        avg_on_hand=float(res.on_hand_end.mean()), avg_inventory_value=float(res.on_hand_end.mean() * unit_cost),
        holding_cost=holding, order_cost=ordering, lost_sales_value=lost_value, lost_margin=lost_margin,
        total_cost=holding + ordering + lost_margin, revenue=float((res.sales * price).sum()),
        min_on_hand=float(res.on_hand_end.min()),
    )


def policy_params(d_bar: float, sigma_d: float, z: float, lead_time: float, sigma_l: float,
                  unit_cost: float, holding_rate: float, order_cost: float, days_per_year: int) -> tuple[float, float]:
    """(ROP, Q). Q = EOQ rounded up, at least 1 unit."""
    ss = metrics.safety_stock(z, lead_time, sigma_d, d_bar, sigma_l)
    rop = metrics.reorder_point(d_bar, lead_time, ss)
    e = metrics.eoq(d_bar * days_per_year, order_cost, holding_rate * unit_cost)
    return rop, float(max(1, np.ceil(e)))



def sample_lead_times(lead_time: float, sigma_l: float, rng: np.random.Generator, n: int) -> np.ndarray:
    """Same lead-time distribution as simulate_series: max(1, round(L + sigma_L * N(0,1)))."""
    return np.maximum(1, np.rint(lead_time + sigma_l * rng.standard_normal(n))).astype(int)


def window_sums(x, lengths, rng: np.random.Generator) -> np.ndarray:
    """Sum of x over a random run of `lengths[k]` consecutive days, one run per k.
    Lengths longer than x are capped at len(x)."""
    x = np.asarray(x, float)
    c = np.concatenate([[0.0], np.cumsum(x)])
    lengths = np.minimum(lengths, len(x))
    starts = (rng.random(len(lengths)) * (len(x) - lengths + 1)).astype(int)
    return c[starts + lengths] - c[starts]


def empirical_rop(service_level: float, lead_times: np.ndarray, rng: np.random.Generator,
                  history=None, d_bar: float | None = None, errors=None) -> float:
    """SL-quantile of simulated lead-time demand, floored at 0.
    history given: lead-time demand = sum of history over a random run of lead-time length.
    d_bar and errors given: lead-time demand = d_bar * lead time + sum of errors over a random run."""
    if history is not None:
        ltd = window_sums(history, lead_times, rng)
    else:
        ltd = d_bar * lead_times + window_sums(errors, lead_times, rng)
    return float(max(0.0, np.quantile(ltd, service_level)))


# --- inputs -------------------------------------------------------------------------

def load_inputs(con, cfg, w):
    sample = con.execute("SELECT series_idx, item_id, store_id, cat_id, abc, xyz, cell, first_sale_d "
                         "FROM sample_series ORDER BY series_idx").df()
    n = len(sample)
    long = con.execute(
        """SELECT s.series_idx, f.d, f.units, f.sell_price
           FROM fact_sales f JOIN sample_series s USING (item_id, store_id)"""
    ).df()
    T = int(long.d.max())
    Y = np.full((n, T), np.nan)
    P = np.full((n, T), np.nan)
    Y[long.series_idx, long.d - 1] = long.units
    P[long.series_idx, long.d - 1] = long.sell_price
    P = pd.DataFrame(P).T.ffill().bfill().T.to_numpy()
    first = sample.first_sale_d.to_numpy().astype(int)
    for i in range(n):
        Y[i, : first[i] - 1] = np.nan

    # LightGBM: forecast mean per origin and out-of-sample errors (actual - forecast), shape (n, 28)
    lg = con.execute("SELECT origin, series_idx, d, forecast, actual FROM forecasts WHERE model = 'lgbm'").df()
    F, E = {}, {}
    for o, g in lg.groupby("origin"):
        f = g.pivot(index="series_idx", columns="d", values="forecast").sort_index().to_numpy()
        a = g.pivot(index="series_idx", columns="d", values="actual").sort_index().to_numpy()
        F[o], E[o] = f.mean(axis=1), a - f
    # 28-day moving average: forecast = mean of the 28 days before the origin, flat over the horizon
    h = w.horizon
    Fm, Em = {}, {}
    for o in w.lgb_origins:
        Fm[o] = Y[:, o - 1 - h: o - 1].mean(axis=1)
        Em[o] = Y[:, o - 1: o - 1 + h] - Fm[o][:, None]
    return sample, Y, P, {"P2_forecast": (F, E), "P2_ma": (Fm, Em)}


def build_params(sample, Y, P, fcs, cfg, w, scen):
    """Per-series daily ROP and Q arrays over the simulation window for each policy."""
    inv = cfg["inventory"]
    N = w.sim_end - w.sim_start + 1
    s0 = w.sim_start - 1                       # column index of the first simulated day
    hr, dpy = inv["annual_holding_rate"], inv["days_per_year"]
    S, L, sl_sd, method = scen["order_cost"], int(scen["lead_time"]), float(scen["lead_time_sd"]), scen["ss_method"]
    nw, ew, draws = inv["naive_window_days"], inv["p2_error_window_blocks"], inv["empirical_draws"]
    sim_origins = [o for o in w.lgb_origins if o >= w.sim_start]
    if pd.isna(scen["service_level"]):        # base, order-cost, lead-time, seed scenarios: per-cell targets
        sls = np.array([cfg["service_level_targets"][c] for c in sample.cell])
    else:
        sls = np.full(len(sample), float(scen["service_level"]))
    out = {p: (np.zeros((len(sample), N)), np.zeros((len(sample), N))) for p in POLICIES}
    unit_cost = np.zeros(len(sample))
    rows = []
    for i in range(len(sample)):
        hist = Y[i, :s0]
        hist = hist[~np.isnan(hist)]
        unit_cost[i] = inv["unit_cost_share_of_price"] * P[i, s0 - cfg["calendar"]["segment_window_days"]: s0].mean()
        uc, sl = unit_cost[i], sls[i]
        z = metrics.z_value(sl)
        rng = np.random.default_rng([int(scen["seed"]), i, 1])     # Monte Carlo stream, separate from lead times
        lts = sample_lead_times(L, sl_sd, rng, draws) if method == "empirical" else None

        def params(d_bar, sd, history=None, errors=None):
            rop, q = policy_params(d_bar, sd, z, L, sl_sd, uc, hr, S, dpy)
            if method == "empirical":
                rop = empirical_rop(sl, lts, rng, history=history, d_bar=d_bar, errors=errors)
            return rop, q

        for pol, h in {"P0_naive": hist[-nw:], "P1_static": hist}.items():
            rop, q = params(h.mean(), h.std(), history=h)
            out[pol][0][i, :], out[pol][1][i, :] = rop, q
            rows.append(dict(series_idx=i, policy=pol, block_start_d=w.sim_start, d_bar=h.mean(), sigma_d=h.std(),
                             rop=rop, q=q))
        for pol, (F, E) in fcs.items():
            for o in sim_origins:
                errs = np.concatenate([E[po][i] for po in w.lgb_origins if o - ew * w.horizon <= po < o])
                d_bar = float(F[o][i])
                rop, q = params(d_bar, float(errs.std()), errors=errs)
                sl_ = slice(o - w.sim_start, o - w.sim_start + w.horizon)
                out[pol][0][i, sl_], out[pol][1][i, sl_] = rop, q
                rows.append(dict(series_idx=i, policy=pol, block_start_d=o, d_bar=d_bar, sigma_d=float(errs.std()),
                                 rop=rop, q=q))
    return out, unit_cost, pd.DataFrame(rows)


def scenarios(cfg) -> pd.DataFrame:
    inv, sc = cfg["inventory"], cfg["scenarios"]
    L0, sd0, S0, seed0 = inv["lead_time_days"], inv["lead_time_sd_days"], inv["order_cost"], cfg["random_seed"]
    rows = []

    def add(method, name, kind, sl=None, L=L0, sd=sd0, S=S0, seed=seed0):
        rows.append(dict(scenario=f"{method[:3]}_{name}", kind=kind, ss_method=method, service_level=sl,
                         lead_time=L, lead_time_sd=sd, order_cost=float(S), seed=seed))

    for m in inv["safety_stock_methods"]:
        add(m, "base", "base")
        for S in sc["sweep_order_costs"]:
            for sl in sc["service_level_sweep"]:
                add(m, f"sl_{sl}_S{S:g}", "service_level", sl=sl, S=S)
        for S in sc["order_costs"]:
            if S != S0:
                add(m, f"oc_{S:g}", "order_cost", S=S)
        for L in sc["lead_times"]:
            for sd in sc["lead_time_sds"]:
                if not (L == L0 and sd == sd0):
                    add(m, f"lt_{L}_sd_{sd}", "lead_time", L=L, sd=sd)
        for s in sc["replicate_seeds"]:
            add(m, f"seed_{s}", "seed", seed=s)
    return pd.DataFrame(rows)


def run_scenario(args):
    scen, sample, Y, P, fcs, cfg, w = args
    inv = cfg["inventory"]
    params, unit_cost, ptab = build_params(sample, Y, P, fcs, cfg, w, scen)
    demand = Y[:, w.sim_start - 1: w.sim_end]
    price = P[:, w.sim_start - 1: w.sim_end]
    L, sl_sd = int(scen["lead_time"]), float(scen["lead_time_sd"])
    results = []
    for pol in POLICIES:
        rop, q = params[pol]
        for i in range(len(sample)):
            rng = np.random.default_rng([int(scen["seed"]), i])   # same lead-time stream for every policy
            res = simulate_series(demand[i], rop[i], q[i], L, sl_sd, rng, np.ceil(rop[i, 0]))
            k = kpis(res, demand[i], price[i], unit_cost[i], inv["annual_holding_rate"], scen["order_cost"],
                     inv["days_per_year"])
            results.append(dict(scenario=scen["scenario"], policy=pol, series_idx=i, unit_cost=unit_cost[i], **k))
    ptab.insert(0, "scenario", scen["scenario"])
    keep_params = scen["kind"] == "base"
    return pd.DataFrame(results), (ptab if keep_params else ptab.iloc[0:0])


def summarize(res: pd.DataFrame) -> pd.DataFrame:
    g = res.groupby(["scenario", "policy"])
    s = g.agg(units_demanded=("units_demanded", "sum"), units_sold=("units_sold", "sum"),
              units_lost=("units_lost", "sum"), cycles_ok=("cycles_ok", "sum"),
              cycles_evaluated=("cycles_evaluated", "sum"), stockout_days=("stockout_days", "sum"),
              n_orders=("n_orders", "sum"), median_orders=("n_orders", "median"),
              avg_inventory_value=("avg_inventory_value", "sum"),
              holding_cost=("holding_cost", "sum"), order_cost=("order_cost", "sum"),
              lost_sales_value=("lost_sales_value", "sum"), lost_margin=("lost_margin", "sum"),
              total_cost=("total_cost", "sum"), revenue=("revenue", "sum"), n_series=("series_idx", "nunique")
              ).reset_index()
    s["fill_rate"] = s.units_sold / s.units_demanded
    s["cycle_service_level"] = s.cycles_ok / s.cycles_evaluated
    s["cost_per_unit_sold"] = s.total_cost / s.units_sold
    s["order_cost_share"] = s.order_cost / s.total_cost
    for ref, col in [("P0_naive", "cost_delta_vs_naive"), ("P1_static", "cost_delta_vs_static")]:
        base = s[s.policy == ref].set_index("scenario")["total_cost"]
        s[col] = s.total_cost / s.scenario.map(base) - 1
    return s


def main() -> None:
    cfg = load_config()
    w = windows(cfg)
    con = connect(cfg)
    sample, Y, P, fcs = load_inputs(con, cfg, w)
    sc = scenarios(cfg)
    jobs = [(row._asdict(), sample, Y, P, fcs, cfg, w) for row in sc.itertuples(index=False)]
    with ProcessPoolExecutor() as ex:
        outs = list(ex.map(run_scenario, jobs))
    res = pd.concat([o[0] for o in outs], ignore_index=True)
    ptab = pd.concat([o[1] for o in outs], ignore_index=True)
    res = res.merge(sample[["series_idx", "item_id", "store_id", "cat_id", "abc", "xyz", "cell"]], on="series_idx")

    assert res.fill_rate.dropna().between(0, 1).all(), "fill rate outside [0, 1]"
    assert (res.min_on_hand >= 0).all(), "negative inventory"
    summ = summarize(res)
    for name, df in [("sim_scenarios", sc), ("policy_params", ptab), ("policy_results", res), ("policy_summary", summ)]:
        con.register("tmp_df", df)
        con.execute(f"CREATE OR REPLACE TABLE {name} AS SELECT * FROM tmp_df")
        con.unregister("tmp_df")
    con.close()
    cols = ["scenario", "policy", "fill_rate", "cycle_service_level", "total_cost", "cost_delta_vs_static"]
    print(f"{len(sc)} scenarios")
    print(summ[summ.scenario.str.endswith("_base")][cols].to_string(index=False))


if __name__ == "__main__":
    main()
