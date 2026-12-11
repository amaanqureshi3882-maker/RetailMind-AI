"""Reusable retail sales calculations."""
import pandas as pd

def build_kpis(df):
    sales = df[df['is_positive_sale'] & df['is_valid_date']]
    returns = df[df['is_return'] & df['is_valid_date']]
    cancellations = df[df['is_cancellation']]
    return {
        'gross_sales': float(sales['line_value'].sum()),
        'return_value': float(returns['line_value'].abs().sum()),
        'net_after_returns': float(sales['line_value'].sum() - returns['line_value'].abs().sum()),
        'units_sold': int(sales['quantity'].sum()),
        'invoice_count': int(sales['invoice'].nunique()),
        'customer_count': int(sales['customer_id'].nunique()),
        'cancellation_lines': int(len(cancellations)),
        'cancellation_value': float(cancellations['line_value'].abs().sum()),
    }

def monthly_sales(sales):
    if sales.empty:
        return pd.DataFrame(columns=['month', 'sales'])
    out = sales.assign(month=sales['invoice_date'].dt.to_period('M').dt.to_timestamp()).groupby('month', as_index=False)['sales_value'].sum()
    return out.rename(columns={'sales_value':'sales'})

def top_products(sales, n=10):
    # Revenue and units are both aggregated from positive sale rows.
    return (
        sales.groupby(['stock_code', 'description'], dropna=False)
        .agg(
            sales=('sales_value', 'sum'),
            quantity=('quantity', 'sum')
        )
        .sort_values('sales', ascending=False)
        .head(n)
        .reset_index()
    )


def daily_sales(sales):
    """Return daily positive sales, including zero-sales dates between transactions."""
    if sales.empty:
        return pd.DataFrame(columns=["date", "sales"])
    daily = (
        sales.assign(date=sales["invoice_date"].dt.normalize())
        .groupby("date", as_index=False)["sales_value"]
        .sum()
        .rename(columns={"sales_value": "sales"})
    )
    full_dates = pd.date_range(daily["date"].min(), daily["date"].max(), freq="D")
    daily = (
        daily.set_index("date")
        .reindex(full_dates, fill_value=0)
        .rename_axis("date")
        .reset_index()
    )
    return daily


def forecast_next_30_days(sales):
    """Simple linear-trend baseline forecast from the latest 90 days of daily sales."""
    daily = daily_sales(sales)
    if len(daily) < 30:
        return pd.DataFrame(columns=["date", "forecast"]), daily

    recent = daily.tail(min(90, len(daily))).copy()
    x = (recent["date"] - recent["date"].min()).dt.days.to_numpy()
    y = recent["sales"].astype(float).to_numpy()

    # Fit a straight-line trend; clamp negative revenue predictions to zero.
    slope, intercept = __import__("numpy").polyfit(x, y, 1)
    future_dates = pd.date_range(daily["date"].max() + pd.Timedelta(days=1), periods=30, freq="D")
    future_x = (future_dates - recent["date"].min()).days.to_numpy()
    predicted = __import__("numpy").maximum(intercept + slope * future_x, 0)

    forecast = pd.DataFrame({"date": future_dates, "forecast": predicted})
    return forecast, daily
