from pathlib import Path
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from rfm_analysis import calculate_rfm
import plotly.express as px

from data_cleaning import load_and_clean
from sales_analysis import (
    build_kpis,
    monthly_sales,
    top_products,
    yearly_sales_comparison,
    comparable_monthly_sales,
)

# ------------------------------------------------------------
# PAGE + THEME
# ------------------------------------------------------------
st.set_page_config(
    page_title="RetailMind AI | Retail Intelligence",
    page_icon="📊",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown("""
<style>
:root {
    --rm-navy: #14243b;
    --rm-blue: #2563eb;
    --rm-muted: #64748b;
    --rm-bg: #f4f7fb;
    --rm-border: #e5eaf2;
}
.stApp { background: var(--rm-bg); }
[data-testid="stHeader"] { background: rgba(244,247,251,.92); }
.block-container { padding-top: 1.35rem; padding-bottom: 2.5rem; max-width: 1500px; }
[data-testid="stSidebar"] { background: #ffffff; border-right: 1px solid var(--rm-border); }
[data-testid="stSidebar"] .block-container { padding-top: 1.7rem; }
.rm-brand { color: var(--rm-navy); font-size: 2rem; font-weight: 800; letter-spacing: -.7px; margin: 0; }
.rm-subtitle { color: var(--rm-muted); font-size: .98rem; margin-top: .25rem; margin-bottom: .7rem; }
.rm-eyebrow { color: var(--rm-blue); text-transform: uppercase; font-size: .72rem; font-weight: 800; letter-spacing: 1.4px; }
.rm-panel {
    background: #fff; border: 1px solid var(--rm-border); border-radius: 15px;
    padding: 17px 19px; box-shadow: 0 3px 14px rgba(20,36,59,.035);
}
.rm-note { color: var(--rm-muted); font-size: .83rem; }
.rm-kpi-label { color: var(--rm-muted); font-size: .82rem; font-weight: 600; }
[data-testid="stMetric"] {
    background: #fff; border: 1px solid var(--rm-border); border-radius: 14px;
    padding: 14px 16px; box-shadow: 0 3px 14px rgba(20,36,59,.035);
}
[data-testid="stMetricLabel"] { color: var(--rm-muted); font-weight: 600; }
[data-testid="stMetricValue"] { color: var(--rm-navy); font-size: clamp(1.2rem, 2vw, 1.85rem); }
h1, h2, h3 { color: var(--rm-navy); letter-spacing: -.35px; }
div[data-testid="stExpander"] { background: #fff; border: 1px solid var(--rm-border); border-radius: 12px; }
.stDownloadButton button { border-radius: 9px; font-weight: 650; }
hr { border-color: var(--rm-border); }
footer { visibility: hidden; }
</style>
""", unsafe_allow_html=True)


def money(value, decimals=2):
    """Compact currency formatting keeps KPI cards readable."""
    value = float(value or 0)
    sign = "-" if value < 0 else ""
    value = abs(value)
    if value >= 1_000_000:
        return f"{sign}£{value / 1_000_000:.2f}M"
    if value >= 1_000:
        return f"{sign}£{value / 1_000:.1f}K"
    return f"{sign}£{value:,.{decimals}f}"


def chart_layout(fig, height=360):
    fig.update_layout(
        height=height,
        margin=dict(l=12, r=18, t=24, b=12),
        paper_bgcolor="white",
        plot_bgcolor="white",
        font=dict(family="Arial, sans-serif", color="#334155", size=12),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="left", x=0),
        hoverlabel=dict(bgcolor="white", font_size=12),
    )
    fig.update_xaxes(showgrid=False, linecolor="#e5eaf2")
    fig.update_yaxes(gridcolor="#edf1f6", zeroline=False)
    return fig


@st.cache_data(show_spinner="Loading and preparing both workbook sheets…")
def get_data(path, modified_time):
    return load_and_clean(path)


# ------------------------------------------------------------
# LOAD DATA
# ------------------------------------------------------------
DATA_PATH = Path(__file__).resolve().parent / "data" / "raw" / "online_retail_II.xlsx"

with st.sidebar:
    st.markdown("## 📊 RetailMind AI")
    st.caption("RETAIL DECISION SUPPORT  ·  PS-08")
    st.divider()

if not DATA_PATH.exists():
    st.error(
        f"Dataset not found: `{DATA_PATH}`. Place `online_retail_II.xlsx` "
        "inside the `data/raw/` folder."
    )
    st.stop()

try:
    df, sales_all, quality = get_data(str(DATA_PATH), DATA_PATH.stat().st_mtime)
except Exception as exc:
    st.error("The dataset could not be loaded. Check that the workbook is valid.")
    st.exception(exc)
    st.stop()

if sales_all.empty:
    st.warning("No usable positive-sale transactions were found in the workbook.")
    st.stop()

# ------------------------------------------------------------
# SIDEBAR FILTERS
# ------------------------------------------------------------
min_date = sales_all["invoice_date"].min().date()
max_date = sales_all["invoice_date"].max().date()
countries = sorted(sales_all["country"].dropna().astype(str).unique().tolist())

with st.sidebar:
    st.subheader("Explore transactions")
    date_range = st.date_input(
        "Invoice date range",
        value=(min_date, max_date),
        min_value=min_date,
        max_value=max_date,
        help="The same date range is applied to sales, cancellations and returns.",
    )
    selected_countries = st.multiselect(
        "Countries",
        options=countries,
        default=[],
        placeholder="All countries",
    )
    st.caption("Leave countries unselected to include every country.")
    st.divider()
    st.markdown("**Dataset**")
    st.write(f"📅 {min_date:%d %b %Y} – {max_date:%d %b %Y}")
    st.write(f"🌍 {len(countries):,} countries")
    st.write(f"🧾 {quality['raw_rows']:,} raw invoice lines")
    st.divider()
    st.caption("Source: Chen (2012), UCI Online Retail II. CC BY 4.0.")

if isinstance(date_range, (tuple, list)) and len(date_range) == 2:
    start_date, end_date = date_range
else:
    start_date, end_date = min_date, max_date

if start_date > end_date:
    st.error("The start date must be earlier than or equal to the end date.")
    st.stop()

sales_mask = sales_all["invoice_date"].dt.date.between(start_date, end_date)
if selected_countries:
    sales_mask &= sales_all["country"].isin(selected_countries)
sales = sales_all.loc[sales_mask].copy()

aud_mask = (
    df["invoice_date"].notna()
    & df["invoice_date"].dt.date.between(start_date, end_date)
)
if selected_countries:
    aud_mask &= df["country"].isin(selected_countries)
audit = df.loc[aud_mask].copy()
returns = audit[audit["is_return"]].copy()
cancellations = audit[audit["is_cancellation"]].copy()

gross_sales = float(sales["sales_value"].sum())
return_value = float(returns["line_value"].abs().sum())
net_after_returns = gross_sales - return_value
cancel_value = float(cancellations["line_value"].abs().sum())
invoice_count = int(sales["invoice"].nunique())
customer_count = int(sales["customer_id"].nunique())

# ------------------------------------------------------------
# HEADER
# ------------------------------------------------------------
st.markdown('<div class="rm-eyebrow">Retail intelligence dashboard</div>', unsafe_allow_html=True)
st.markdown('<p class="rm-brand">RetailMind AI</p>', unsafe_allow_html=True)
st.markdown(
    '<p class="rm-subtitle">Turn transaction data into clearer decisions about sales movement, '
    'product demand, cancellations and returns.</p>',
    unsafe_allow_html=True,
)
st.caption(
    f"Showing {start_date:%d %b %Y} – {end_date:%d %b %Y}"
    + (f"  ·  {len(selected_countries)} selected countries" if selected_countries else "  ·  All countries")
)
st.divider()

# ------------------------------------------------------------
# EXECUTIVE OVERVIEW
# ------------------------------------------------------------
st.subheader("Executive overview")
k1, k2, k3, k4, k5 = st.columns(5)
k1.metric("Gross positive sales", money(gross_sales))
k2.metric("Returns / adjustments", money(return_value))
k3.metric("Net after returns", money(net_after_returns))
k4.metric("Distinct invoices", f"{invoice_count:,}")
k5.metric("Identified customers", f"{customer_count:,}")
st.caption(
    "Net after returns = positive sales less the absolute value of negative-quantity, "
    "non-cancellation records. Cancellation invoice values are reported separately."
)

# ------------------------------------------------------------
# SALES MOVEMENT + PRODUCT LEADERS
# ------------------------------------------------------------
st.divider()
left, right = st.columns([1.35, 1], gap="large")

with left:
    st.subheader("Monthly sales trend")
    monthly = monthly_sales(sales)
    if not monthly.empty:
        fig = px.area(
            monthly, x="month", y="sales",
            labels={"month": "Invoice month", "sales": "Positive sales (£)"},
            markers=True,
        )
        fig.update_traces(
            line=dict(color="#2563eb", width=2.8),
            fillcolor="rgba(37,99,235,0.16)",
            marker=dict(size=5, color="#2563eb"),
            hovertemplate="%{x|%b %Y}<br>Sales: £%{y:,.2f}<extra></extra>",
        )
        fig = chart_layout(fig, 370)
        st.plotly_chart(fig, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No monthly sales are available for the selected filters.")

with right:
    st.subheader("Top 10 products by sales")
    products = top_products(sales, 10)
    if not products.empty:
        products["label"] = (
            products["stock_code"].astype(str)
            + " · "
            + products["description"].fillna("Unknown").astype(str).str.slice(0, 38)
        )
        product_chart = products.sort_values("sales", ascending=True)
        figp = px.bar(
            product_chart, x="sales", y="label", orientation="h",
            labels={"sales": "Positive sales (£)", "label": ""},
            text=product_chart["sales"].map(lambda x: f"£{x:,.0f}"),
        )
        figp.update_traces(
            marker_color="#3b82f6",
            textposition="none",
            hovertemplate="%{y}<br>Sales: £%{x:,.2f}<extra></extra>",
        )
        figp = chart_layout(figp, 370)
        figp.update_layout(yaxis=dict(tickfont=dict(size=10)))
        st.plotly_chart(figp, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No product sales are available for the selected filters.")

# ------------------------------------------------------------
# YEAR-ON-YEAR INTELLIGENCE
# ------------------------------------------------------------
st.divider()
st.subheader("Year-on-year sales intelligence")
st.caption(
    "Like-for-like comparison uses January–November 2010 against January–November 2011, "
    "the common complete month range available in both years."
)

comparison = comparable_monthly_sales(sales)
if not comparison.empty and {2010, 2011}.issubset(set(comparison["year"].unique())):
    totals = comparison.groupby("year")["sales"].sum()
    total_2010 = float(totals.get(2010, 0))
    total_2011 = float(totals.get(2011, 0))
    growth = ((total_2011 - total_2010) / total_2010 * 100) if total_2010 else None

    y1, y2, y3 = st.columns(3)
    y1.metric("Jan–Nov 2010 sales", money(total_2010))
    y2.metric("Jan–Nov 2011 sales", money(total_2011))
    y3.metric("Like-for-like change", f"{growth:+.1f}%" if growth is not None else "N/A")

    pivot = (
        comparison.pivot(index="month", columns="year", values="sales")
        .reindex(range(1, 12), fill_value=0)
        .fillna(0)
    )
    month_labels = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov"]
    pivot.index = month_labels
    monthly_chart_data = pivot.reset_index(names="Month").melt(
        id_vars="Month", var_name="Year", value_name="Sales (£)"
    )
    fig_yoy = px.bar(
        monthly_chart_data, x="Month", y="Sales (£)", color="Year",
        barmode="group", color_discrete_sequence=["#94a3b8", "#2563eb"],
        labels={"Sales (£)": "Positive sales (£)"},
    )
    fig_yoy = chart_layout(fig_yoy, 330)
    st.plotly_chart(fig_yoy, use_container_width=True, config={"displayModeBar": False})

    monthly_growth = pivot.copy()
    monthly_growth["Change (%)"] = monthly_growth.apply(
        lambda row: ((row.get(2011, 0) - row.get(2010, 0)) / row.get(2010, 0) * 100)
        if row.get(2010, 0) else None,
        axis=1,
    )
    display_growth = monthly_growth[["Change (%)"]].reset_index(names="Month")
    display_growth["Change (%)"] = display_growth["Change (%)"].map(
        lambda x: "N/A" if pd.isna(x) else f"{x:+.1f}%"
    )
    with st.expander("View month-by-month growth"):
        st.dataframe(display_growth, use_container_width=True, hide_index=True)

    if growth is not None:
        if growth > 0:
            st.success(f"Positive sales were {growth:.1f}% higher in Jan–Nov 2011 than in Jan–Nov 2010.")
        elif growth < 0:
            st.warning(f"Positive sales were {abs(growth):.1f}% lower in Jan–Nov 2011 than in Jan–Nov 2010.")
        else:
            st.info("Positive sales were unchanged across the two comparable periods.")
else:
    st.info(
        "Year-on-year comparison needs both 2010 and 2011 data in the selected filters. "
        "Expand the date range or country selection to include both years."
    )

# ------------------------------------------------------------
# CANCELLATIONS + RETURNS
# ------------------------------------------------------------
st.divider()
st.subheader("Cancellations and returns")
ca, cb, cc, cd = st.columns(4)
ca.metric("Cancellation lines", f"{len(cancellations):,}")
cb.metric("Cancellation value", money(cancel_value))
cc.metric("Return / adjustment lines", f"{len(returns):,}")
cd.metric("Return / adjustment value", money(return_value))
st.caption(
    "Cancellation lines have invoice IDs beginning with C. Negative-quantity records on "
    "non-C invoices are classified separately as returns/adjustments; they are not "
    "automatically confirmed cash refunds."
)

cancel_left, cancel_right = st.columns(2, gap="large")
with cancel_left:
    st.markdown("**Monthly cancellation and return lines**")
    audit_monthly = audit.copy()
    audit_monthly["month"] = audit_monthly["invoice_date"].dt.to_period("M").dt.to_timestamp()
    if not audit_monthly.empty:
        trend = (
            audit_monthly[audit_monthly["is_cancellation"] | audit_monthly["is_return"]]
            .groupby(["month", "is_cancellation"])
            .size().reset_index(name="lines")
        )
        if not trend.empty:
            trend["Type"] = trend["is_cancellation"].map(
                {True: "Cancellations", False: "Returns / adjustments"}
            )
            fig_a = px.line(
                trend, x="month", y="lines", color="Type", markers=True,
                color_discrete_sequence=["#f97316", "#8b5cf6"],
                labels={"month": "Month", "lines": "Number of lines"},
            )
            fig_a = chart_layout(fig_a, 300)
            st.plotly_chart(fig_a, use_container_width=True, config={"displayModeBar": False})
        else:
            st.info("No cancellation or return lines in this filtered period.")
with cancel_right:
    st.markdown("**Largest cancellation / return product lines**")
    issue_rows = audit[audit["is_cancellation"] | audit["is_return"]].copy()
    if not issue_rows.empty:
        issue_rows["issue_value"] = issue_rows["line_value"].abs()
        issue_products = (
            issue_rows.groupby("description", dropna=False)["issue_value"]
            .sum().sort_values(ascending=False).head(8).reset_index()
        )
        issue_products["description"] = issue_products["description"].fillna("Unknown").astype(str).str.slice(0, 42)
        fig_issue = px.bar(
            issue_products.sort_values("issue_value"), x="issue_value", y="description",
            orientation="h", labels={"issue_value": "Absolute line value (£)", "description": ""},
            color_discrete_sequence=["#f97316"],
        )
        fig_issue = chart_layout(fig_issue, 300)
        st.plotly_chart(fig_issue, use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No cancellation or return records in this filtered period.")

# ------------------------------------------------------------
# DETAIL TABLES
# ------------------------------------------------------------
st.divider()
st.subheader("Explore the underlying performance")
tab_products, tab_countries, tab_audit = st.tabs(
    ["Product performance", "Country performance", "Cancellation / return records"]
)
with tab_products:
    if not products.empty:
        product_table = products.copy()
        product_table["sales"] = product_table["sales"].map(lambda x: f"£{x:,.2f}")
        st.dataframe(product_table, use_container_width=True, hide_index=True)
    else:
        st.info("No product data for this selection.")
with tab_countries:
    if not sales.empty:
        country_table = (
            sales.groupby("country", dropna=False)
            .agg(
                sales=("sales_value", "sum"),
                units=("quantity", "sum"),
                invoices=("invoice", "nunique"),
                customers=("customer_id", "nunique"),
            )
            .sort_values("sales", ascending=False).reset_index()
        )
        country_display = country_table.copy()
        country_display["sales"] = country_display["sales"].map(lambda x: f"£{x:,.2f}")
        st.dataframe(country_display, use_container_width=True, hide_index=True)
    else:
        st.info("No country data for this selection.")
with tab_audit:
    audit_display = audit[audit["is_cancellation"] | audit["is_return"]].copy()
    if not audit_display.empty:
        cols = ["invoice", "stock_code", "description", "quantity", "invoice_date", "unit_price", "country", "line_value", "is_cancellation", "is_return"]
        st.dataframe(audit_display[cols], use_container_width=True, hide_index=True)
    else:
        st.info("No cancellation or return records for this selection.")

# ------------------------------------------------------------
# DATA QUALITY + CLEANING EVIDENCE
# ------------------------------------------------------------
st.divider()
st.subheader("Data quality and cleaning evidence")
q1, q2, q3, q4 = st.columns(4)
q1.metric("Raw invoice lines", f"{quality['raw_rows']:,}")
q2.metric("Exact duplicates removed", f"{quality['exact_duplicates_removed']:,}")
q3.metric("Missing customer IDs", f"{quality['missing_customer_ids']:,}")
q4.metric("Missing descriptions", f"{quality['missing_descriptions']:,}")

quality_rows = [
    ("Cancellation lines (C-prefixed invoice)", quality["cancellation_lines"]),
    ("Negative-quantity non-cancellation lines", quality["return_lines"]),
    ("Invalid / non-positive price lines", quality["invalid_price_lines"]),
    ("Missing / zero quantity lines", quality["invalid_quantity_lines"]),
    ("Invalid invoice dates", quality["invalid_date_lines"]),
    ("Usable positive-sale lines", quality["positive_sales_lines"]),
]
st.dataframe(
    pd.DataFrame(quality_rows, columns=["Quality check", "Rows"]),
    use_container_width=True, hide_index=True,
)

raw_sales = quality["raw_positive_sales_value_including_exact_duplicates"]
clean_sales = quality["clean_positive_sales_value"]
difference = raw_sales - clean_sales
with st.container(border=True):
    st.markdown("**Cleaning example: effect of exact duplicate removal**")
    e1, e2, e3 = st.columns(3)
    e1.metric("Before deduplication", money(raw_sales))
    e2.metric("After deduplication", money(clean_sales))
    e3.metric("Difference", money(difference))
    st.caption(
        "The comparison measures the change in positive-sales value after removing rows "
        "that match across the transaction fields. Similar-looking rows are retained; "
        "no fuzzy matching is performed."
    )

with st.expander("What the cleaning rules mean"):
    st.markdown(
        """
        - **Cancellations:** invoice IDs beginning with `C` are labelled separately.
        - **Returns / adjustments:** negative quantities on non-cancellation invoices are kept separate.
        - **Positive sales:** positive quantity, positive unit price and a valid invoice date.
        - **Missing customer IDs:** transactions remain in the dataset; customer-level counts use identified IDs only.
        - **Invalid values:** non-positive prices, zero/missing quantities and invalid dates are flagged for audit.
        - **Duplicates:** only exact repeated transaction rows are removed; similar rows are not automatically merged.
        """
    )
# ------------------------------------------------------------
# RFM CUSTOMER SEGMENTATION
# ------------------------------------------------------------

st.divider()
st.subheader("RFM Customer Segmentation")

st.caption(
    "Understand customer behaviour using Recency, Frequency and Monetary value."
)

rfm = calculate_rfm(sales)

if not rfm.empty:

    # KPI CARDS
    total_customers = rfm["customer_id"].nunique()
    champions = (rfm["segment"] == "Champions").sum()
    at_risk = (rfm["segment"] == "At Risk").sum()
    average_value = rfm["monetary"].mean()

    c1, c2, c3, c4 = st.columns(4)

    c1.metric("Total Customers", f"{total_customers:,}")
    c2.metric("Champions", f"{champions:,}")
    c3.metric("At-Risk Customers", f"{at_risk:,}")
    c4.metric("Average Customer Value", f"£{average_value:,.2f}")

    st.divider()

    # SEGMENT DISTRIBUTION
    left, right = st.columns(2)

    with left:
        st.markdown("**Customer Segment Distribution**")

        segment_counts = (
            rfm["segment"]
            .value_counts()
            .reset_index()
        )

        segment_counts.columns = ["Segment", "Customers"]

        fig = px.pie(
            segment_counts,
            names="Segment",
            values="Customers",
            hole=0.45
        )

        st.plotly_chart(fig, use_container_width=True)

    with right:
        st.markdown("**Customer Value vs Frequency**")

        fig = px.scatter(
            rfm,
            x="frequency",
            y="monetary",
            color="segment",
            hover_data=["customer_id", "recency", "RFM_Score"],
            labels={
                "frequency": "Number of Invoices",
                "monetary": "Total Sales (£)"
            }
        )

        st.plotly_chart(fig, use_container_width=True)

    # REVENUE BY SEGMENT
    st.markdown("**Revenue Contribution by Segment**")

    revenue = (
        rfm.groupby("segment")["monetary"]
        .sum()
        .sort_values(ascending=False)
        .reset_index()
    )

    fig = px.bar(
        revenue,
        x="segment",
        y="monetary",
        color="segment",
        labels={
            "segment": "Customer Segment",
            "monetary": "Revenue (£)"
        }
    )

    st.plotly_chart(fig, use_container_width=True)

    # CUSTOMER TABLE
    st.markdown("**Customer-Level RFM Analysis**")

    st.dataframe(
        rfm[
            [
                "customer_id",
                "recency",
                "frequency",
                "monetary",
                "R",
                "F",
                "M",
                "RFM_Score",
                "segment"
            ]
        ],
        use_container_width=True,
        hide_index=True
    )

    # DOWNLOAD
    csv = rfm.to_csv(index=False).encode("utf-8")

    st.download_button(
        "Download RFM Customer Report",
        data=csv,
        file_name="RetailMind_AI_RFM_Report.csv",
        mime="text/csv"
    )

else:
    st.info("No identified customers available for RFM analysis.")
    
# ------------------------------------------------------------
# BUSINESS ACTIONS + LIMITATIONS
# ------------------------------------------------------------
st.divider()
st.subheader("Business recommendations")
recommendations = []
if not products.empty:
    best = products.iloc[0]
    recommendations.append(
        f"Review **{best['description']}** (stock code {best['stock_code']}) first. "
        f"It has the highest positive sales value in this filtered period ({money(best['sales'])}). "
        "Confirm stock on hand and margin before making a purchasing decision."
    )
if return_value > 0:
    recommendations.append(
        f"Investigate the products and periods associated with {money(return_value)} "
        "in negative-quantity return/adjustment records. Validate against the retailer's "
        "returns system before treating this as refunded cash."
    )
if len(cancellations) > 0:
    recommendations.append(
        f"Review the reasons behind {len(cancellations):,} C-prefixed cancellation lines "
        f"({money(cancel_value)} absolute line value) before changing product or customer policy."
    )
recommendations.append(
    "Use the monthly trend and like-for-like comparison to identify periods that deserve "
    "discussion at the next sales meeting."
)
for i, item in enumerate(recommendations, start=1):
    st.markdown(f"**{i}.** {item}")

# ------------------------------------------------------------
# AUTOMATED BUSINESS INSIGHTS
# ------------------------------------------------------------
st.divider()
st.subheader("🤖 AI Business Insights")
st.caption("Automatically generated observations from the currently selected transaction data.")

insights = []
if len(monthly) >= 2:
    latest_month = monthly.iloc[-1]
    previous_month = monthly.iloc[-2]
    if previous_month["sales"] > 0:
        change_pct = (latest_month["sales"] - previous_month["sales"]) / previous_month["sales"] * 100
        direction = "increased" if change_pct >= 0 else "decreased"
        insights.append(
            f"Monthly positive sales {direction} by **{abs(change_pct):.1f}%** "
            f"from {previous_month['month']:%b %Y} to {latest_month['month']:%b %Y}."
        )

if not products.empty:
    best_product = products.iloc[0]
    insights.append(
        f"**{str(best_product['description'])[:70]}** (stock code {best_product['stock_code']}) "
        f"is the top product by sales, generating **{money(best_product['sales'])}**."
    )

if not sales.empty:
    country_totals = sales.groupby("country")["sales_value"].sum().sort_values(ascending=False)
    if len(country_totals):
        top_country = country_totals.index[0]
        share = country_totals.iloc[0] / gross_sales * 100 if gross_sales else 0
        insights.append(
            f"**{top_country}** is the leading market, contributing **{share:.1f}%** "
            "of positive sales in the selected period."
        )

if return_value > 0 and gross_sales > 0:
    return_ratio = return_value / gross_sales * 100
    insights.append(
        f"Return/adjustment line value is **{return_ratio:.1f}%** of positive sales. "
        "Review the affected products and invoices before treating these records as confirmed refunds."
    )

if insights:
    for insight in insights:
        st.markdown(f"- {insight}")
else:
    st.info("Select a wider date range to generate more business insights.")

# ------------------------------------------------------------
# 30-DAY SALES FORECAST
# ------------------------------------------------------------
st.divider()
st.subheader("📈 30-Day Sales Forecast")
st.caption(
    "A baseline linear-trend projection using the latest 90 days of daily positive sales. "
    "This is a statistical estimate, not a guaranteed outcome."
)

forecast, daily_history = forecast_next_30_days(sales)
if not forecast.empty:
    forecast_total = float(forecast["forecast"].sum())
    avg_daily = float(forecast["forecast"].mean())
    f1, f2, f3 = st.columns(3)
    f1.metric("Predicted next 30-day sales", money(forecast_total))
    f2.metric("Predicted daily average", money(avg_daily))
    f3.metric("Forecast horizon", "30 days")

    history_plot = daily_history.tail(90).rename(columns={"sales": "Actual sales"})
    forecast_plot = forecast.rename(columns={"forecast": "Forecast sales"})
    fig_forecast = go.Figure()
    fig_forecast.add_trace(go.Scatter(
        x=history_plot["date"], y=history_plot["Actual sales"],
        mode="lines", name="Actual daily sales"
    ))
    fig_forecast.add_trace(go.Scatter(
        x=forecast_plot["date"], y=forecast_plot["Forecast sales"],
        mode="lines", name="30-day forecast", line=dict(dash="dash")
    ))
    fig_forecast = chart_layout(fig_forecast, 370)
    fig_forecast.update_layout(yaxis_title="Sales (£)", xaxis_title="Date")
    st.plotly_chart(fig_forecast, use_container_width=True, config={"displayModeBar": False})

    forecast_csv = forecast.to_csv(index=False).encode("utf-8")
    st.download_button(
        "Download 30-day sales forecast (CSV)",
        data=forecast_csv,
        file_name="retailmind_30_day_sales_forecast.csv",
        mime="text/csv"
    )
else:
    st.warning(
        "At least 30 calendar days of sales history are needed for this forecast. "
        "Expand the selected date range and try again."
    )

with st.expander("Important limitations"):
    st.write(
        "This dataset represents one UK-based non-store retailer, not the whole retail market. "
        "It contains transaction records only. It does not provide stock on hand, inventory "
        "receipts, supplier lead times, unit costs, operating expenses, payroll, taxes or bank "
        "balances. Therefore, this dashboard cannot establish profit, cash flow, stockout risk "
        "or a safe reorder quantity. Customer analysis is limited to rows with an identified "
        "Customer ID. Return/adjustment lines are not necessarily confirmed refunds."
    )

# ------------------------------------------------------------
# EXPORTS + FOOTER
# ------------------------------------------------------------
st.divider()
st.subheader("Export filtered data")
export_cols = [
    "invoice", "stock_code", "description", "quantity", "invoice_date",
    "unit_price", "customer_id", "country", "sales_value",
]
csv_data = sales[export_cols].to_csv(index=False).encode("utf-8")
st.download_button(
    "⬇ Download filtered positive sales (CSV)",
    data=csv_data,
    file_name="retailmind_filtered_sales.csv",
    mime="text/csv",
)
st.markdown(
    '<p class="rm-note">RetailMind AI · PS-08 · Built using UCI Online Retail II transaction data. '
    'Dataset attribution: Chen (2012), UCI Machine Learning Repository, CC BY 4.0.</p>',
    unsafe_allow_html=True,
)
