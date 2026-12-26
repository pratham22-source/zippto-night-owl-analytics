"""Zippto Night Owl (v1.1) — Interactive Streamlit Analytics Dashboard.

Reads precomputed verified aggregates from results/dashboard_data.json so the
app deploys instantaneously on Streamlit Community Cloud without shipping raw CSVs.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

st.set_page_config(
    page_title="Zippto Night Owl — Analytics Dashboard",
    page_icon="🦉",
    layout="wide",
    initial_sidebar_state="expanded",
)

ROOT = Path(__file__).resolve().parent
DATA_PATH = ROOT / "results" / "dashboard_data.json"
REPO_URL = "https://github.com/pratham22-source/zippto-night-owl-analytics"
REPORT_URL = "https://pratham22-source.github.io/zippto-night-owl-analytics/report/Zippto_Night_Owl_Report.pdf"

CITY_CANON = {
    "bengaluru": "Bengaluru",
    "bangalore": "Bengaluru",
    "blr": "Bengaluru",
    "mumbai": "Mumbai",
    "bombay": "Mumbai",
    "mum": "Mumbai",
    "gurugram": "Gurugram",
    "gurgaon": "Gurugram",
    "ggn": "Gurugram",
    "hyderabad": "Hyderabad",
    "hyd": "Hyderabad",
}

Q12_ROWS = [
    ("Q1", "Delivered orders after cleaning (all 16 weeks)", "316,981"),
    (
        "Q2",
        "Net GMV by city since launch (ranked)",
        "1. Bengaluru ₹3.21 Cr · 2. Mumbai ₹2.92 Cr · 3. Gurugram ₹1.70 Cr · 4. Hyderabad ₹1.68 Cr",
    ),
    ("Q3", "Share of orders since launch that are night orders", "16.89% (29,343 / 173,726)"),
    ("Q4", "Average order value (GMV) since launch", "Night ₹475.08 · Day ₹575.30"),
    ("Q5", "On-time % (delivered ≤ promised minutes)", "Night 80.31% · Day 66.58%"),
    ("Q6", "Contribution margin per order since launch", "Night −₹21.52 · Day ₹97.17"),
    ("Q7", "City with most negative CM per night order", "Hyderabad (−₹52.14 / order)"),
    ("Q8", "Night repeat rate (2+ night orders since launch)", "85.72% (7,687 / 8,968 users)"),
    ("Q9", "Refund rate (refunded GMV % of GMV)", "Night 2.72% · Day 1.81%"),
    ("Q10", "Duplicate order rows removed", "3,702 (340,249 raw − 336,547 unique)"),
    ("Q11", "Raw rows stamped in UTC", "102,224 (legacy_pos, ISO Z)"),
    ("Q12", "Experiment: night orders/user & % lift", "Free delivery 0.7467 vs Control 0.6501 (+14.85%)"),
]


@st.cache_data
def load_data() -> dict:
    with open(DATA_PATH, encoding="utf-8") as f:
        return json.load(f)


def fmt_inr(val: float, dp: int = 0) -> str:
    sign = "−" if val < 0 else ""
    return f"{sign}₹{abs(val):,.{dp}f}"


def fmt_cr(val: float) -> str:
    sign = "−" if val < 0 else ""
    a = abs(val)
    if a >= 1e7:
        return f"{sign}₹{a / 1e7:.2f} Cr"
    if a >= 1e5:
        return f"{sign}₹{a / 1e5:.2f} L"
    return f"{sign}₹{a:,.0f}"


def agg_period(city_period: list[dict], city: str, period: str) -> dict:
    rows = [
        r
        for r in city_period
        if (city == "All Cities" or r["city"] == city) and r["period"] == period
    ]
    total = lambda k: sum(r[k] for r in rows)
    orders = total("orders")
    gross_gmv = total("gross_gmv")
    refund_gmv = total("refund_gmv")
    net_gmv = total("net_gmv")
    discount = total("discount")
    delivery_fee = total("delivery_fee")
    net_rev = total("net_rev")
    rider_cost = total("rider_cost")
    pkg_cost = total("pkg_cost")
    store_cost = total("store_cost")
    total_cm = total("total_cm")
    refunded_orders = total("refunded_orders")
    on_time_pct = sum(r["on_time_pct"] * r["orders"] for r in rows) / orders
    return {
        "orders": orders,
        "gross_gmv": gross_gmv,
        "refund_gmv": refund_gmv,
        "net_gmv": net_gmv,
        "aov": gross_gmv / orders,
        "discount": discount,
        "delivery_fee": delivery_fee,
        "net_rev": net_rev,
        "rider_cost": rider_cost,
        "pkg_cost": pkg_cost,
        "store_cost": store_cost,
        "total_cm": total_cm,
        "cm_per_order": total_cm / orders,
        "on_time_pct": on_time_pct,
        "refund_rate_pct": abs(refund_gmv) / gross_gmv * 100.0,
        "refunded_orders": refunded_orders,
    }


DATA = load_data()

# Sidebar
with st.sidebar:
    st.title("Zippto Night Owl")
    st.caption("Weeks 1–16 · Launch: 28 Sep 2026 IST\nNight window: 00:00–03:59 IST")
    city = st.radio(
        "Filter by City",
        ["All Cities", "Bengaluru", "Mumbai", "Gurugram", "Hyderabad"],
        index=0,
    )
    st.divider()
    st.markdown(
        f"**Links**\n- [GitHub Repository]({REPO_URL})\n- [PDF Report & CFO Memo]({REPORT_URL})"
    )
    st.caption("All metrics verified against SQLite SQL pipeline (`sql/01_business_questions.sql`).")

# Header
st.markdown("### 🦉 Zippto Night Owl — Data Analytics Dashboard")
st.caption(
    "Cleaned data: **316,981** delivered orders · **16** night-enabled stores · **56** operating nights (28 Sep – 22 Nov 2026 IST)"
)

tab_ov, tab_econ, tab_growth, tab_exp, tab_dq = st.tabs(
    ["Overview", "Unit Economics", "Growth & Retention", "A/B Experiment", "Data Quality"]
)

night_agg = agg_period(DATA["city_period"], city, "night")
day_agg = agg_period(DATA["city_period"], city, "day")

# ---------------------------------------------------------------------------
# TAB 1: OVERVIEW
# ---------------------------------------------------------------------------
with tab_ov:
    tot_orders = night_agg["orders"] + day_agg["orders"]
    tot_net_gmv = night_agg["net_gmv"] + day_agg["net_gmv"]
    night_share = 100.0 * night_agg["orders"] / tot_orders

    k1, k2, k3, k4, k5, k6 = st.columns(6)
    k1.metric(
        "Delivered (16 Wks)" if city == "All Cities" else "Delivered (Wks 9–16)",
        "316,981" if city == "All Cities" else f"{tot_orders:,}",
    )
    k2.metric("Net GMV (Launch+)", fmt_cr(tot_net_gmv))
    k3.metric("Night Order Share", f"{night_share:.2f}%", f"{night_agg['orders']:,} orders")
    k4.metric(
        "Night On-Time %",
        f"{night_agg['on_time_pct']:.2f}%",
        f"{night_agg['on_time_pct'] - day_agg['on_time_pct']:+.2f} pp vs day",
    )
    k5.metric("Night CM / Order", fmt_inr(night_agg["cm_per_order"], 2), fmt_cr(night_agg["total_cm"]))
    k6.metric("Night Repeat Rate", "85.72%", "7,687 / 8,968 users (overall)")

    c1, c2 = st.columns([3, 2])
    with c1:
        wk_df = pd.DataFrame(DATA["weekly"])
        fig_wk = go.Figure()
        fig_wk.add_bar(
            x=[f"W{w}" for w in wk_df["week_num"]],
            y=wk_df["day_orders"],
            name="Day",
            marker_color="#3b82f6",
        )
        fig_wk.add_bar(
            x=[f"W{w}" for w in wk_df["week_num"]],
            y=wk_df["night_orders"],
            name="Night",
            marker_color="#8b5cf6",
        )
        fig_wk.add_vline(
            x=7.5,
            line_dash="dash",
            line_color="#d97706",
            annotation_text="Launch (W9)",
            annotation_position="top right",
        )
        fig_wk.update_layout(
            title="Weekly Delivered Orders (All 16 Weeks)",
            barmode="stack",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            yaxis_title="Orders",
        )
        st.plotly_chart(fig_wk, use_container_width=True)

    with c2:
        city_rows = []
        for c_name in ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]:
            n = agg_period(DATA["city_period"], c_name, "night")
            d = agg_period(DATA["city_period"], c_name, "day")
            city_rows.append(
                {
                    "City": c_name,
                    "Day Net GMV": d["net_gmv"],
                    "Night Net GMV": n["net_gmv"],
                    "Total Net GMV": d["net_gmv"] + n["net_gmv"],
                    "Night Orders": n["orders"],
                    "Night Share %": 100.0 * n["orders"] / (n["orders"] + d["orders"]),
                    "Night On-Time %": n["on_time_pct"],
                    "Night Refund %": n["refund_rate_pct"],
                    "Night CM/Order": n["cm_per_order"],
                }
            )
        cdf = pd.DataFrame(city_rows).sort_values("Total Net GMV", ascending=True)
        fig_city = go.Figure()
        fig_city.add_bar(
            y=cdf["City"],
            x=cdf["Day Net GMV"] / 1e7,
            name="Day",
            orientation="h",
            marker_color="#3b82f6",
        )
        fig_city.add_bar(
            y=cdf["City"],
            x=cdf["Night Net GMV"] / 1e7,
            name="Night",
            orientation="h",
            marker_color="#8b5cf6",
        )
        fig_city.update_layout(
            title="Net GMV by City Since Launch (₹ Cr)",
            barmode="stack",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
            xaxis_title="Net GMV (₹ Cr)",
        )
        st.plotly_chart(fig_city, use_container_width=True)

    st.subheader("City Performance Snapshot (Since Launch)")
    snap = cdf.sort_values("Total Net GMV", ascending=False).copy()
    snap.insert(0, "Rank", range(1, len(snap) + 1))
    st.dataframe(
        snap[
            [
                "Rank",
                "City",
                "Total Net GMV",
                "Night Orders",
                "Night Share %",
                "Night On-Time %",
                "Night Refund %",
                "Night CM/Order",
            ]
        ].style.format(
            {
                "Total Net GMV": "₹{:,.2f}",
                "Night Orders": "{:,}",
                "Night Share %": "{:.2f}%",
                "Night On-Time %": "{:.2f}%",
                "Night Refund %": "{:.2f}%",
                "Night CM/Order": "₹{:,.2f}",
            }
        ),
        hide_index=True,
        use_container_width=True,
    )

    st.info(
        "**CFO Recommendation — Keep & Restructure:** Night Owl shows strong demand (**16.89% share**, **85.72% repeat**) "
        "but loses **−₹21.52/order** due to fixed store costs and blanket free delivery. Restoring the **₹25 fee** "
        "(free only above **₹650 MOV**) drops break-even density from **47.2 → 37.1 orders/store-night** (making Bengaluru & Mumbai profitable), "
        "and consolidating **Hyderabad & Gurugram (4 → 2 stores each)** saves **₹5.15 L / 56 nights (~₹33.6 L/yr)**."
    )

    with st.expander("All 12 Business Questions — Quick Reference", expanded=True):
        st.dataframe(
            pd.DataFrame(Q12_ROWS, columns=["#", "Business Question", "Verified Answer"]),
            hide_index=True,
            use_container_width=True,
        )

# ---------------------------------------------------------------------------
# TAB 2: UNIT ECONOMICS
# ---------------------------------------------------------------------------
with tab_econ:
    left, right = st.columns([3, 2])
    with left:
        cm_period = st.radio("Bridge Period", ["Night", "Day"], horizontal=True)
        p_key = cm_period.lower()
        pa = agg_period(DATA["city_period"], city, p_key)
        goods_margin = (0.22 * (pa["gross_gmv"] - pa["discount"])) / pa["orders"]
        fee_avg = pa["delivery_fee"] / pa["orders"]
        rider_avg = -pa["rider_cost"] / pa["orders"]
        pkg_avg = -pa["pkg_cost"] / pa["orders"]
        store_avg = -pa["store_cost"] / pa["orders"]

        labels = ["Goods Margin (22%)", "Delivery Fee", "Rider Cost", "Packaging"]
        vals = [goods_margin, fee_avg, rider_avg, pkg_avg]
        measures = ["relative", "relative", "relative", "relative"]
        if p_key == "night":
            labels.append("Fixed Store Cost")
            vals.append(store_avg)
            measures.append("relative")
        labels.append("Net CM / Order")
        vals.append(pa["cm_per_order"])
        measures.append("total")

        fig_wf = go.Figure(
            go.Waterfall(
                orientation="v",
                measure=measures,
                x=labels,
                y=vals,
                text=[f"₹{v:+.2f}" if m == "relative" else f"₹{v:.2f}" for v, m in zip(vals, measures)],
                textposition="outside",
                increasing=dict(marker=dict(color="#16a34a")),
                decreasing=dict(marker=dict(color="#dc2626")),
                totals=dict(marker=dict(color="#16a34a" if pa["cm_per_order"] >= 0 else "#dc2626")),
            )
        )
        fig_wf.update_layout(
            title=f"Contribution Margin Bridge — {city} ({cm_period})",
            height=360,
            margin=dict(l=20, r=20, t=45, b=20),
            yaxis_title="₹ per Order",
        )
        st.plotly_chart(fig_wf, use_container_width=True)

    with right:
        st.markdown("#### Night Store Break-Even Simulator")
        st.caption(f"Calibrated to **{city}** actual night goods margin (₹{(0.22 * (night_agg['gross_gmv'] - night_agg['discount'])) / night_agg['orders']:.2f}/order) & ₹2,300/store-night cost.")
        sim_vol = st.slider("Orders / Store / Night", 15, 80, 33, 1)
        sim_fee = st.slider("Average Night Delivery Fee (₹)", 0, 45, 25, 1)
        sim_rider = st.slider("Night Rider Cost / Order (₹)", 34, 75, 58, 1)
        base_gm = (0.22 * (night_agg["gross_gmv"] - night_agg["discount"])) / night_agg["orders"]
        var_cm = base_gm + sim_fee - sim_rider - 7.0
        store_per_ord = 2300.0 / sim_vol
        net_cm = var_cm - store_per_ord
        be_vol = f"{int(-(-2300.0 // var_cm))}/night" if var_cm > 0 else "Never"

        s1, s2, s3 = st.columns(3)
        s1.metric("Store Cost / Ord", fmt_inr(store_per_ord, 1))
        s2.metric("Simulated CM/Ord", fmt_inr(net_cm, 2), "Profitable" if net_cm >= 0 else "Loss-making")
        s3.metric("Break-Even Vol", be_vol)

    st.subheader("Hourly Order Volume & Rider Cost (Since Launch, IST)")
    hdf = pd.DataFrame(DATA["hourly"])
    fig_hr = go.Figure(
        go.Bar(
            x=[f"{h:02d}:00" for h in hdf["hour"]],
            y=hdf["orders"],
            marker_color=["#8b5cf6" if n else "#3b82f6" for n in hdf["is_night"]],
            customdata=hdf["rider_cost"],
            hovertemplate="%{x} IST<br>Orders: %{y:,}<br>Rider cost: ₹%{customdata}/order<extra></extra>",
        )
    )
    fig_hr.update_layout(
        height=300,
        margin=dict(l=20, r=20, t=20, b=20),
        yaxis_title="Delivered Orders",
    )
    st.plotly_chart(fig_hr, use_container_width=True)

    st.subheader("Store-Level Night Profitability (16 Night-Enabled Stores)")
    sdf = pd.DataFrame(DATA["stores_night"])
    if city != "All Cities":
        sdf = sdf[sdf["city"] == city]
    st.dataframe(
        sdf[
            [
                "store_id",
                "city",
                "night_orders",
                "orders_per_night",
                "aov",
                "on_time_pct",
                "refund_rate_pct",
                "total_cm",
                "cm_per_order",
            ]
        ].style.format(
            {
                "night_orders": "{:,}",
                "orders_per_night": "{:.1f}",
                "aov": "₹{:.2f}",
                "on_time_pct": "{:.1f}%",
                "refund_rate_pct": "{:.2f}%",
                "total_cm": "₹{:,.0f}",
                "cm_per_order": "₹{:.2f}",
            }
        ),
        hide_index=True,
        use_container_width=True,
    )

# ---------------------------------------------------------------------------
# TAB 3: GROWTH & RETENTION
# ---------------------------------------------------------------------------
with tab_growth:
    g1, g2 = st.columns(2)
    with g1:
        rdf = pd.DataFrame(DATA["repeat_dist"])
        rdf["share_pct"] = 100.0 * rdf["customers"] / rdf["customers"].sum()
        fig_rep = go.Figure(
            go.Bar(
                x=[f"{b} order{'s' if b != '1' else ''}" for b in rdf["bucket"]],
                y=rdf["customers"],
                text=[f"{c:,} ({s:.1f}%)" for c, s in zip(rdf["customers"], rdf["share_pct"])],
                textposition="outside",
                marker_color=["#64748b" if b == "1" else "#8b5cf6" for b in rdf["bucket"]],
            )
        )
        fig_rep.update_layout(
            title="Night Order Frequency per Customer (Q8: 85.72% Repeat)",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
            yaxis_title="Customers",
        )
        st.plotly_chart(fig_rep, use_container_width=True)

    with g2:
        cities_list = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
        day_aov = [agg_period(DATA["city_period"], c, "day")["aov"] for c in cities_list]
        night_aov = [agg_period(DATA["city_period"], c, "night")["aov"] for c in cities_list]
        fig_aov = go.Figure()
        fig_aov.add_bar(x=cities_list, y=day_aov, name="Day AOV", marker_color="#3b82f6", text=[f"₹{v:.0f}" for v in day_aov], textposition="outside")
        fig_aov.add_bar(x=cities_list, y=night_aov, name="Night AOV", marker_color="#8b5cf6", text=[f"₹{v:.0f}" for v in night_aov], textposition="outside")
        fig_aov.update_layout(
            title="Average Order Value by City (Q4: Night ₹475.08 vs Day ₹575.30)",
            barmode="group",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
            yaxis_range=[0, 680],
            yaxis_title="AOV (₹)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_aov, use_container_width=True)

    wk_df = pd.DataFrame(DATA["weekly"])
    fig_sla = go.Figure()
    fig_sla.add_scatter(
        x=[f"W{w}" for w in wk_df["week_num"]],
        y=wk_df["day_on_time_pct"],
        name="Day (10-min SLA)",
        mode="lines+markers",
        line=dict(color="#3b82f6", width=2.5),
    )
    fig_sla.add_scatter(
        x=[f"W{w}" for w in wk_df["week_num"]],
        y=wk_df["night_on_time_pct"],
        name="Night (15-min SLA)",
        mode="lines+markers",
        line=dict(color="#8b5cf6", width=2.5),
    )
    fig_sla.update_layout(
        title="Weekly On-Time Delivery % (Q5: Night 80.31% vs Day 66.58%)",
        height=310,
        margin=dict(l=20, r=20, t=45, b=20),
        yaxis_range=[60, 88],
        yaxis_title="On-Time %",
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    st.plotly_chart(fig_sla, use_container_width=True)

# ---------------------------------------------------------------------------
# TAB 4: A/B EXPERIMENT
# ---------------------------------------------------------------------------
with tab_exp:
    fd = next(r for r in DATA["exp_overall"] if r["experiment_group"] == "free_delivery")
    ct = next(r for r in DATA["exp_overall"] if r["experiment_group"] == "control")
    lift_pct = (fd["orders_per_user"] / ct["orders_per_user"] - 1.0) * 100.0
    cm_diff = fd["cm_per_user_pre_store"] - ct["cm_per_user_pre_store"]

    e1, e2, e3, e4 = st.columns(4)
    e1.metric("Free Delivery Orders/User", f"{fd['orders_per_user']:.4f}", f"{fd['night_orders']:,} / {fd['assigned_users']:,} users")
    e2.metric("Control Orders/User", f"{ct['orders_per_user']:.4f}", f"{ct['night_orders']:,} / {ct['assigned_users']:,} users")
    e3.metric("Volume Lift (Q12)", f"+{lift_pct:.2f}%", "SRM χ² = 0.91 (balanced)")
    e4.metric("CM / User Impact", fmt_inr(cm_diff, 2), f"₹{fd['cm_per_user_pre_store']:.2f} vs ₹{ct['cm_per_user_pre_store']:.2f} pre-store")

    el, er = st.columns([3, 2])
    with el:
        exp_metric = st.radio(
            "City Comparison Metric",
            ["Orders / User", "CM / User Pre-Store (₹)"],
            horizontal=True,
        )
        m_col = "orders_per_user" if exp_metric == "Orders / User" else "cm_per_user_pre_store"
        edf = pd.DataFrame(DATA["exp_by_city"])
        c_order = ["Bengaluru", "Mumbai", "Gurugram", "Hyderabad"]
        ct_vals = [edf[(edf["city"] == c) & (edf["experiment_group"] == "control")][m_col].iloc[0] for c in c_order]
        fd_vals = [edf[(edf["city"] == c) & (edf["experiment_group"] == "free_delivery")][m_col].iloc[0] for c in c_order]

        fig_exp = go.Figure()
        fig_exp.add_bar(
            x=c_order,
            y=ct_vals,
            name="Control (₹25 fee)",
            marker_color="#3b82f6",
            text=[f"₹{v:.0f}" if "CM" in exp_metric else f"{v:.2f}" for v in ct_vals],
            textposition="outside",
        )
        fig_exp.add_bar(
            x=c_order,
            y=fd_vals,
            name="Free Delivery (₹0 fee)",
            marker_color="#8b5cf6",
            text=[f"₹{v:.0f}" if "CM" in exp_metric else f"{v:.2f}" for v in fd_vals],
            textposition="outside",
        )
        fig_exp.update_layout(
            title=f"Experiment Impact by City — {exp_metric}",
            barmode="group",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_exp, use_container_width=True)

    with er:
        st.markdown("#### Side-by-Side Comparison")
        comp_df = pd.DataFrame(
            [
                ("Assigned Users", f"{ct['assigned_users']:,}", f"{fd['assigned_users']:,}"),
                ("Active Night Users", f"{ct['active_night_users']:,} ({ct['conversion_pct']}%)", f"{fd['active_night_users']:,} ({fd['conversion_pct']}%)"),
                ("Night Orders", f"{ct['night_orders']:,}", f"{fd['night_orders']:,}"),
                ("Orders / User", f"{ct['orders_per_user']:.4f}", f"{fd['orders_per_user']:.4f}"),
                ("Avg Delivery Fee", fmt_inr(ct["avg_fee"]), fmt_inr(fd["avg_fee"])),
                ("Avg Night AOV", fmt_inr(ct["aov"], 2), fmt_inr(fd["aov"], 2)),
                ("CM / Order (pre-store)", fmt_inr(ct["cm_per_order_pre_store"], 2), fmt_inr(fd["cm_per_order_pre_store"], 2)),
                ("CM / User (pre-store)", fmt_inr(ct["cm_per_user_pre_store"], 2), fmt_inr(fd["cm_per_user_pre_store"], 2)),
            ],
            columns=["Metric", "Control", "Free Delivery"],
        )
        st.dataframe(comp_df, hide_index=True, use_container_width=True)
        st.warning(
            "**Verdict:** Do not ship blanket free delivery. It lifted order volume **+14.85%** but left AOV flat, "
            "destroying **₹12.48 CM/user**. Offer free delivery only above **₹650 MOV**."
        )

# ---------------------------------------------------------------------------
# TAB 5: DATA QUALITY
# ---------------------------------------------------------------------------
with tab_dq:
    cl = DATA["cleaning"]
    q1, q2, q3, q4 = st.columns(4)
    q1.metric("Raw Rows (orders.csv)", f"{cl['raw_rows']:,}")
    q2.metric("Duplicates Removed (Q10)", f"{cl['duplicates_removed']:,}", "1,133 exact + 2,569 diff")
    q3.metric("UTC Raw Rows (Q11)", f"{cl['utc_raw_rows']:,}", "30.0% (legacy_pos)")
    q4.metric("Clean Delivered (Q1)", f"{cl['delivered_clean']:,}", "Excl. 900 test orders")

    d1, d2 = st.columns(2)
    with d1:
        fig_fn = go.Figure(
            go.Funnel(
                y=[
                    "Raw orders.csv rows",
                    "After dedupe (−3,702)",
                    "Excl. test orders (−900)",
                    "Excl. refund rows (−10,005)",
                    "Delivered only (−8,661 cancelled)",
                ],
                x=[
                    cl["raw_rows"],
                    cl["unique_order_ids"],
                    cl["unique_order_ids"] - cl["test_unique_orders"],
                    cl["delivered_clean"] + cl["cancelled_clean"],
                    cl["delivered_clean"],
                ],
                textinfo="value+percent initial",
                marker=dict(color=["#3b82f6", "#06b6d4", "#f59e0b", "#8b5cf6", "#16a34a"]),
            )
        )
        fig_fn.update_layout(title="Cleaning Pipeline Funnel", height=340, margin=dict(l=10, r=20, t=45, b=10))
        st.plotly_chart(fig_fn, use_container_width=True)

    with d2:
        rt = DATA["refund_trap"]
        fig_rt = go.Figure()
        fig_rt.add_bar(
            x=["Night", "Day"],
            y=[rt["linked"][0]["refund_rate_pct"], rt["linked"][1]["refund_rate_pct"]],
            name="Correct (linked by order_id)",
            marker_color="#16a34a",
            text=[f"{rt['linked'][0]['refund_rate_pct']:.2f}%", f"{rt['linked'][1]['refund_rate_pct']:.2f}%"],
            textposition="outside",
        )
        fig_rt.add_bar(
            x=["Night", "Day"],
            y=[rt["naive"][0]["refund_rate_pct"], rt["naive"][1]["refund_rate_pct"]],
            name="Naive (refund row timestamp)",
            marker_color="#dc2626",
            text=[f"{rt['naive'][0]['refund_rate_pct']:.2f}%", f"{rt['naive'][1]['refund_rate_pct']:.2f}%"],
            textposition="outside",
        )
        fig_rt.update_layout(
            title="Refund-Timestamp Trap (Q9)",
            barmode="group",
            height=340,
            margin=dict(l=20, r=20, t=45, b=20),
            yaxis_range=[0, 4.6],
            yaxis_title="Refund Rate (% of GMV)",
            legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
        )
        st.plotly_chart(fig_rt, use_container_width=True)

    st.caption(
        "**Why the gap?** All **1,357** night-order refunds (₹3.79 L) were stamped in the daytime, while **2,946** "
        "day-order refunds (₹10.12 L) spilled past midnight — inflating naive night refund rate by **+0.99 pp**."
    )

    st.subheader("City Spelling Normalization (13 Raw Variants → 4 Canonical Cities)")
    vdf = pd.DataFrame(cl["city_variants_raw"])
    vdf["normalized_to"] = vdf["city"].str.strip().str.lower().map(CITY_CANON)
    vdf["pct_of_raw"] = 100.0 * vdf["raw_rows"] / cl["raw_rows"]
    st.dataframe(
        vdf.rename(columns={"city": "Raw Spelling", "normalized_to": "Normalized To", "raw_rows": "Raw Rows", "pct_of_raw": "% of Raw"}).style.format(
            {"Raw Rows": "{:,}", "% of Raw": "{:.1f}%"}
        ),
        hide_index=True,
        use_container_width=True,
    )
