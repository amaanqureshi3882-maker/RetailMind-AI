# RetailMind AI — Retail Decision Support System

A Streamlit dashboard for Synapse 8, Problem Statement PS-08. It analyzes the UCI Online Retail II transaction workbook and supports review of sales movement, product performance, cancellations, returns/adjustments, and data quality.

## Open and run in VS Code (Windows 11)

1. Extract this ZIP to a convenient folder, for example `D:\SYNAPSE\RetailMind_AI_Project`.
2. Open **that extracted folder** in VS Code (`File → Open Folder`).
3. Open the VS Code terminal (`Terminal → New Terminal`).
4. Create a virtual environment:

   ```powershell
   py -m venv .venv
   ```

5. Activate it in PowerShell:

   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, run `Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass` in that terminal, then activate again.

6. Install dependencies:

   ```powershell
   py -m pip install -r requirements.txt
   ```

7. Start the dashboard:

   ```powershell
   py -m streamlit run app.py
   ```

8. Streamlit should open the dashboard in your browser. Keep the terminal running while using it. Press `Ctrl+C` in the terminal to stop the app.

If you already have a working virtual environment with dependencies installed, open the project folder and run only `py -m streamlit run app.py`.

## Project structure

```text
RetailMind_AI_Project/
├── app.py                 # Streamlit dashboard and detailed cancellation intelligence
├── data_cleaning.py       # Loads both workbook sheets, labels transactions, quality checks
├── sales_analysis.py      # KPIs, monthly sales, products and year-on-year aggregations
├── requirements.txt       # Python dependencies
├── data/
│   └── raw/
│       └── online_retail_II.xlsx  # Included dataset; do not move it
├── scripts/               # Original dataset helper script
├── PS.md                  # Challenge problem statement
├── README.md              # Original repository notes
├── START-HERE.md
├── IDEAS.md
├── DEVLOG.md
└── README_RETAILMIND.md   # Analytical definitions and limitations
```

## Dashboard features included so far

- Executive KPIs for positive sales, returns/adjustments, net-after-returns proxy, invoices and identified customers.
- Date-range and country filters.
- Monthly positive-sales trend and top 10 products.
- Like-for-like January–November 2010 vs January–November 2011 comparison.
- Cancellation and return/adjustment overview.
- Detailed cancellation analysis: invoice and line counts, monthly value, product and country breakdowns, invoice summary, and CSV export.
- Product and country performance tables.
- Data-quality checks and duplicate-removal evidence.
- Business review prompts, limitations and filtered positive-sales CSV export.

## Important analytical notes

- Cancellation invoices are identified by invoice IDs beginning with `C`. Their absolute line values are displayed separately and are **not** automatically treated as lost revenue.
- Negative-quantity records on non-C-prefixed invoices are labeled returns/adjustments. The workbook alone does not prove that these are cash refunds.
- Positive sales use non-cancellation rows with positive quantity, positive unit price and a valid invoice date.
- Exact duplicate transaction rows are removed using the transaction fields; similar-looking rows are retained. The source workbook is not modified.
- The dataset does not include inventory on hand, supplier lead times, unit costs, operating expenses, payroll, taxes or bank balances. The dashboard cannot establish profit, cash flow, stockout risk or a safe reorder quantity.

## Source and attribution

Chen, D. (2012). *Online Retail II* [Dataset]. UCI Machine Learning Repository. DOI: `10.24432/C5CG6D`. Licensed under Creative Commons Attribution 4.0 (CC BY 4.0). Retain attribution when redistributing adapted data or outputs.

## Next steps

Continue development by editing `app.py`, `sales_analysis.py` or `data_cleaning.py` in VS Code. Keep the Excel file at `data/raw/online_retail_II.xlsx`. Before presenting results, run the dashboard and verify the displayed metrics against your analysis expectations.
