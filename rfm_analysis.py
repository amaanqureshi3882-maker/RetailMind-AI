import pandas as pd


def calculate_rfm(sales):
    """
    Calculate Recency, Frequency and Monetary values
    for each identified customer.
    """

    data = sales.dropna(subset=["customer_id", "invoice_date"]).copy()

    if data.empty:
        return pd.DataFrame()

    reference_date = data["invoice_date"].max() + pd.Timedelta(days=1)

    rfm = data.groupby("customer_id").agg(
        last_purchase=("invoice_date", "max"),
        frequency=("invoice", "nunique"),
        monetary=("sales_value", "sum")
    ).reset_index()

    rfm["recency"] = (
        reference_date - rfm["last_purchase"]
    ).dt.days

    # Score each RFM metric from 1 to 4.
    # Lower recency is better; higher frequency and monetary are better.
    rfm["R"] = pd.qcut(
        rfm["recency"].rank(method="first"),
        4,
        labels=[4, 3, 2, 1]
    ).astype(int)

    rfm["F"] = pd.qcut(
        rfm["frequency"].rank(method="first"),
        4,
        labels=[1, 2, 3, 4]
    ).astype(int)

    rfm["M"] = pd.qcut(
        rfm["monetary"].rank(method="first"),
        4,
        labels=[1, 2, 3, 4]
    ).astype(int)

    rfm["RFM_Score"] = (
        rfm["R"].astype(str)
        + rfm["F"].astype(str)
        + rfm["M"].astype(str)
    )

    def segment(row):
        r, f, m = row["R"], row["F"], row["M"]

        if r >= 3 and f >= 3 and m >= 3:
            return "Champions"
        elif f >= 3 and r >= 2:
            return "Loyal Customers"
        elif r >= 3 and f <= 2:
            return "Potential Loyalists"
        elif r == 4:
            return "Recent Customers"
        elif r <= 2 and f >= 3 and m >= 3:
            return "At Risk"
        elif r == 1 and f >= 3:
            return "Cannot Lose Them"
        else:
            return "Hibernating"

    rfm["segment"] = rfm.apply(segment, axis=1)

    return rfm.sort_values("monetary", ascending=False)