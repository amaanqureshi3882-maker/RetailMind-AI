from pathlib import Path
from datetime import date

import pandas as pd
from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware

from data_cleaning import load_and_clean
from sales_analysis import monthly_sales, top_products

# Create the FastAPI application
app = FastAPI(title="RetailMind AI API")

# Allow the HTML frontend to communicate with Python
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Locate the Excel dataset
BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "raw" / "online_retail_II.xlsx"

# Load and clean the dataset once when the API starts
if not DATA_PATH.exists():
    raise FileNotFoundError(f"Dataset not found: {DATA_PATH}")

df, sales_all, quality = load_and_clean(DATA_PATH)


@app.get("/")
def home():
    return {
        "message": "RetailMind AI API is running successfully!"
    }


@app.get("/api/filters")
def get_filters():
    return {
        "min_date": str(sales_all["invoice_date"].min().date()),
        "max_date": str(sales_all["invoice_date"].max().date()),
        "countries": sorted(
            sales_all["country"].dropna().unique().tolist()
        )
    }


@app.get("/api/dashboard")
def get_dashboard(
    start_date: date,
    end_date: date,
    countries: list[str] = Query(default=[])
):
    # Filter positive sales by date
    sales = sales_all[
        sales_all["invoice_date"].dt.date.between(start_date, end_date)
    ].copy()

    # Apply country filter when countries are selected
    if countries:
        sales = sales[sales["country"].isin(countries)]

    # Filter cancellation and return records using the same dates
    audit = df[
        df["invoice_date"].notna()
        & df["invoice_date"].dt.date.between(start_date, end_date)
    ].copy()

    if countries:
        audit = audit[audit["country"].isin(countries)]

    returns = audit[audit["is_return"]]
    cancellations = audit[audit["is_cancellation"]]

    # Calculate headline KPIs
    gross_sales = float(sales["sales_value"].sum())
    return_value = float(returns["line_value"].abs().sum())

    kpis = {
        "gross_sales": gross_sales,
        "return_value": return_value,
        "net_after_returns": gross_sales - return_value,
        "total_invoices": int(sales["invoice"].nunique()),
        "total_customers": int(sales["customer_id"].nunique()),
        "units_sold": int(sales["quantity"].sum()),
        "cancellation_lines": int(len(cancellations)),
        "cancellation_value": float(
            cancellations["line_value"].abs().sum()
        ),
        "return_lines": int(len(returns))
    }

    # Monthly sales
    monthly = monthly_sales(sales)
    monthly["month"] = monthly["month"].astype(str)

    # Top 10 products
    products = top_products(sales, 10)

    # Country-wise sales
    country_sales = (
        sales.groupby("country")["sales_value"]
        .sum()
        .sort_values(ascending=False)
        .head(10)
        .reset_index()
    )

    return {
        "kpis": kpis,
        "monthly_sales": monthly.to_dict(orient="records"),
        "top_products": products.to_dict(orient="records"),
        "country_sales": country_sales.to_dict(orient="records")
    }


@app.get("/api/quality")
def get_quality():
    result = {}

    for key, value in quality.items():
        if pd.isna(value):
            result[key] = None
        elif isinstance(value, (pd.Timestamp, date)):
            result[key] = str(value)
        else:
            result[key] = value

    return result
# =====================================
# RFM CUSTOMER SEGMENTATION ENDPOINT
# Paste this block at the END of your existing api.py
# =====================================

@app.get("/api/rfm")
def get_rfm(
    start_date: date,
    end_date: date,
    countries: list[str] = Query(default=[])
):
    # Use positive sales only; customers without an ID cannot be segmented.
    filtered = sales_all[
        sales_all["invoice_date"].dt.date.between(start_date, end_date)
        & sales_all["customer_id"].notna()
    ].copy()

    if countries:
        filtered = filtered[filtered["country"].isin(countries)]

    if filtered.empty:
        return {
            "totals": {"customers": 0, "average_recency_days": 0,
                       "average_frequency": 0, "total_monetary": 0},
            "segment_summary": [],
            "customer_sample": []
        }

    # Recency is measured against the day after the latest transaction
    # in the selected filtered period. Frequency = distinct invoices.
    reference_date = filtered["invoice_date"].max().normalize() + pd.Timedelta(days=1)
    rfm = filtered.groupby("customer_id").agg(
        last_purchase=("invoice_date", "max"),
        frequency=("invoice", "nunique"),
        monetary=("sales_value", "sum")
    ).reset_index()

    rfm["recency"] = (reference_date - rfm["last_purchase"].dt.normalize()).dt.days

    # Rank-based 1–5 scores avoid qcut failures when many values are tied.
    rfm["R"] = (1 + (1 - rfm["recency"].rank(method="average", pct=True)) * 4).round().clip(1, 5).astype(int)
    rfm["F"] = (1 + rfm["frequency"].rank(method="average", pct=True) * 4).round().clip(1, 5).astype(int)
    rfm["M"] = (1 + rfm["monetary"].rank(method="average", pct=True) * 4).round().clip(1, 5).astype(int)

    def assign_segment(row):
        r, f, m = row["R"], row["F"], row["M"]
        if r >= 4 and f >= 4 and m >= 4:
            return "Champions"
        if f >= 4 and r >= 3:
            return "Loyal Customers"
        if r >= 4 and f >= 2:
            return "Potential Loyalists"
        if r <= 2 and f >= 3:
            return "At Risk"
        if r <= 2 and f <= 2:
            return "Hibernating"
        return "Needs Attention"

    rfm["segment"] = rfm.apply(assign_segment, axis=1)

    summary = rfm.groupby("segment").agg(
        customers=("customer_id", "count"),
        avg_recency=("recency", "mean"),
        avg_frequency=("frequency", "mean"),
        avg_monetary=("monetary", "mean")
    ).reset_index().sort_values("customers", ascending=False)

    sample = rfm.sort_values("monetary", ascending=False).head(20)
    return {
        "totals": {
            "customers": int(len(rfm)),
            "average_recency_days": float(rfm["recency"].mean()),
            "average_frequency": float(rfm["frequency"].mean()),
            "total_monetary": float(rfm["monetary"].sum())
        },
        "segment_summary": summary.round(2).to_dict(orient="records"),
        "customer_sample": sample[["customer_id", "segment", "recency", "frequency", "monetary"]].round(2).to_dict(orient="records")
    }


# =====================================
# AUTOMATED BUSINESS INSIGHTS ENDPOINT
# =====================================

@app.get("/api/insights")
def get_insights(
    start_date: date,
    end_date: date,
    countries: list[str] = Query(default=[])
):
    filtered = sales_all[
        sales_all["invoice_date"].dt.date.between(start_date, end_date)
    ].copy()
    audit = df[
        df["invoice_date"].notna()
        & df["invoice_date"].dt.date.between(start_date, end_date)
    ].copy()
    if countries:
        filtered = filtered[filtered["country"].isin(countries)]
        audit = audit[audit["country"].isin(countries)]

    insights = []
    if filtered.empty:
        return {"insights": []}

    monthly = filtered.assign(
        month=filtered["invoice_date"].dt.to_period("M")
    ).groupby("month")["sales_value"].sum().sort_index()
    if len(monthly) >= 2:
        previous, latest = float(monthly.iloc[-2]), float(monthly.iloc[-1])
        change = ((latest - previous) / previous * 100) if previous else None
        if change is not None:
            direction = "increased" if change >= 0 else "decreased"
            insights.append({
                "category": "SALES MOMENTUM",
                "title": f"Monthly sales {direction}",
                "description": f"Sales in the latest available month were {abs(change):.1f}% {direction} compared with the previous month.",
                "action": "Check the products and markets contributing most to this movement before changing targets."
            })

    product = filtered.groupby("description")["sales_value"].sum().sort_values(ascending=False)
    if not product.empty:
        insights.append({
            "category": "PRODUCT PERFORMANCE",
            "title": "Top revenue-generating product",
            "description": f"{str(product.index[0])} generated {float(product.iloc[0]):.2f} in positive sales value in this selection.",
            "action": "Check availability and gross margin before prioritising this product."
        })

    market = filtered.groupby("country")["sales_value"].sum().sort_values(ascending=False)
    if not market.empty:
        total = float(market.sum())
        share = float(market.iloc[0] / total * 100) if total else 0
        insights.append({
            "category": "MARKET MIX",
            "title": "Leading sales market",
            "description": f"{str(market.index[0])} contributes {share:.1f}% of positive sales in the selected period.",
            "action": "Compare customer concentration and product mix before expanding or reducing market investment."
        })

    returns = audit[audit["is_return"]]
    return_value = float(returns["line_value"].abs().sum())
    gross = float(filtered["sales_value"].sum())
    if return_value > 0 and gross > 0:
        insights.append({
            "category": "RETURNS MONITOR",
            "title": "Return and adjustment records detected",
            "description": f"Negative-quantity return/adjustment records have an absolute line value of {return_value:.2f}, equal to {return_value / gross * 100:.1f}% of positive sales value.",
            "action": "Review the underlying transactions; these records are not necessarily confirmed cash refunds."
        })
    return {"insights": insights}


# =====================================
# 30-DAY SALES FORECAST ENDPOINT
# =====================================

@app.get("/api/forecast")
def get_forecast(
    start_date: date,
    end_date: date,
    countries: list[str] = Query(default=[])
):
    import numpy as np

    filtered = sales_all[
        sales_all["invoice_date"].dt.date.between(start_date, end_date)
    ].copy()
    if countries:
        filtered = filtered[filtered["country"].isin(countries)]

    if filtered.empty:
        return {"history": [], "forecast": [], "message": "No positive sales found for these filters."}

    daily = filtered.assign(
        day=filtered["invoice_date"].dt.floor("D")
    ).groupby("day")["sales_value"].sum().sort_index()
    full_index = pd.date_range(daily.index.min(), daily.index.max(), freq="D")
    daily = daily.reindex(full_index, fill_value=0.0)
    if len(daily) < 30:
        return {
            "history": [{"date": d.strftime("%Y-%m-%d"), "sales": round(float(v), 2)} for d, v in daily.items()],
            "forecast": [],
            "message": f"At least 30 calendar days of selected history are required. Current history: {len(daily)} days."
        }

    history_window = daily.tail(90)
    x = np.arange(len(history_window), dtype=float)
    y = history_window.to_numpy(dtype=float)
    slope, intercept = np.polyfit(x, y, 1)
    future_x = np.arange(len(history_window), len(history_window) + 30, dtype=float)
    predictions = np.maximum(0, slope * future_x + intercept)
    future_dates = pd.date_range(daily.index.max() + pd.Timedelta(days=1), periods=30, freq="D")
    forecast = [
        {"date": d.strftime("%Y-%m-%d"), "predicted_sales": round(float(v), 2)}
        for d, v in zip(future_dates, predictions)
    ]
    history = [
        {"date": d.strftime("%Y-%m-%d"), "sales": round(float(v), 2)}
        for d, v in history_window.items()
    ]
    total = float(predictions.sum())
    return {
        "history": history,
        "forecast": forecast,
        "forecast_total": round(total, 2),
        "daily_average": round(total / 30, 2),
        "method": "Linear trend baseline on the most recent 90 days of daily sales"
    }
