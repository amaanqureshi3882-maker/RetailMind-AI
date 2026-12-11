"""Load and clean UCI Online Retail II without modifying the raw workbook."""
from pathlib import Path
import pandas as pd

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_FILE = BASE_DIR / "data" / "raw" / "online_retail_II.xlsx"

RENAME = {
    "Invoice": "invoice",
    "StockCode": "stock_code",
    "Description": "description",
    "Quantity": "quantity",
    "InvoiceDate": "invoice_date",
    "Price": "unit_price",
    "Customer ID": "customer_id",
    "Country": "country",
}

TRANSACTION_COLUMNS = [
    "invoice", "stock_code", "description", "quantity", "invoice_date",
    "unit_price", "customer_id", "country",
]


def load_and_clean(file_path=DEFAULT_FILE):
    """
    Load both workbook sheets, normalize transaction fields, remove exact
    repeated transaction rows, and retain cancellation/return rows with labels.
    """
    file_path = Path(file_path)
    if not file_path.exists():
        raise FileNotFoundError(
            f"Dataset not found: {file_path}. Put online_retail_II.xlsx in data/raw/."
        )

    sheets = pd.read_excel(file_path, sheet_name=None, engine="openpyxl")
    frames = []
    for sheet_name, frame in sheets.items():
        frame = frame.rename(columns=RENAME)
        frame["source_sheet"] = sheet_name
        frames.append(frame)

    raw = pd.concat(frames, ignore_index=True)
    raw_rows = len(raw)
    raw_missing_customer = int(raw["customer_id"].isna().sum())
    raw_missing_description = int(raw["description"].isna().sum())

    # Normalize before duplicate detection so equivalent values are compared consistently.
    raw["invoice"] = raw["invoice"].astype("string").str.strip()
    raw["stock_code"] = raw["stock_code"].astype("string").str.strip()
    raw["description"] = raw["description"].astype("string").str.strip()
    raw["country"] = raw["country"].astype("string").str.strip()
    raw["quantity"] = pd.to_numeric(raw["quantity"], errors="coerce")
    raw["unit_price"] = pd.to_numeric(raw["unit_price"], errors="coerce")
    raw["invoice_date"] = pd.to_datetime(raw["invoice_date"], errors="coerce")
    raw["customer_id"] = pd.to_numeric(raw["customer_id"], errors="coerce")

    # source_sheet is provenance, not part of transaction identity.
    # The count and removal use the exact same set of transaction fields.
    exact_duplicates = int(raw.duplicated(subset=TRANSACTION_COLUMNS).sum())
    raw_invoice_text = raw["invoice"].astype("string").str.strip()
    raw_q = pd.to_numeric(raw["quantity"], errors="coerce")
    raw_p = pd.to_numeric(raw["unit_price"], errors="coerce")
    raw_positive_mask = (
        ~raw_invoice_text.str.upper().str.startswith("C", na=False)
        & (raw_q > 0)
        & (raw_p > 0)
        & raw["invoice_date"].notna()
    )
    raw_positive_value = float((raw_q[raw_positive_mask] * raw_p[raw_positive_mask]).sum())

    df = raw.drop_duplicates(subset=TRANSACTION_COLUMNS).copy()
    df["line_value"] = df["quantity"] * df["unit_price"]
    df["is_cancellation"] = df["invoice"].str.upper().str.startswith("C", na=False)
    df["is_return"] = (
        (~df["is_cancellation"])
        & (df["quantity"] < 0)
        & (df["unit_price"] > 0)
    )
    df["is_positive_sale"] = (
        (~df["is_cancellation"])
        & (df["quantity"] > 0)
        & (df["unit_price"] > 0)
    )
    df["is_invalid_price"] = df["unit_price"].isna() | (df["unit_price"] <= 0)
    df["is_invalid_quantity"] = df["quantity"].isna() | (df["quantity"] == 0)
    df["is_valid_date"] = df["invoice_date"].notna()

    sales = df[df["is_positive_sale"] & df["is_valid_date"]].copy()
    sales["sales_value"] = sales["line_value"]

    quality = {
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "exact_duplicates_removed": exact_duplicates,
        "missing_customer_ids": raw_missing_customer,
        "missing_descriptions": raw_missing_description,
        "cancellation_lines": int(df["is_cancellation"].sum()),
        "return_lines": int(df["is_return"].sum()),
        "invalid_price_lines": int(df["is_invalid_price"].sum()),
        "invalid_quantity_lines": int(df["is_invalid_quantity"].sum()),
        "invalid_date_lines": int((~df["is_valid_date"]).sum()),
        "positive_sales_lines": len(sales),
        "date_min": df["invoice_date"].min(),
        "date_max": df["invoice_date"].max(),
        "raw_positive_sales_value_including_exact_duplicates": raw_positive_value,
        "clean_positive_sales_value": float(sales["sales_value"].sum()),
    }
    return df, sales, quality
