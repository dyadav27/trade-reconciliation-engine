# Trade Reconciliation & Exception Management Engine

A complete, production-ready Python simulation of a Trade Reconciliation engine.

## Why I Built This
This project was built to simulate the daily operational risk and trade reconciliation workflows performed by J.P. Morgan's Middle Office and Risk Controllers. It demonstrates a deep understanding of data validation, synthetic data generation grounded in real market trends, exception management (breaks), severity classification, and automated reporting.

## Architecture
The project is modularized for clarity, maintainability, and scalability:
- `data_generator.py`: Downloads real market data from Yahoo Finance, generates 1,000 baseline "Front Office" trades (System A), and deterministically mutates them to create "Back Office" trades (System B) with controlled breaks.
- `reconciler.py`: Field-by-field reconciliation engine that matches trades between systems, identifies breaks (Missing, Price, Quantity, Timing, Unauthorized), and assigns severity based on risk thresholds (e.g., 5% price variance = HIGH).
- `reporter.py`: Generates the outputs for stakeholders. Includes a multi-sheet Excel workbook using `openpyxl` with dynamic column widths, and a 4-panel `matplotlib` visual dashboard.
- `main.py`: The main orchestrator script that runs all phases in sequence.

## What It Does
- Downloads historical adjusted close prices for 5 Indian large-cap equities using `yfinance`.
- Generates 1,000 synthetic trades for System A, grounded in real market data with realistic intraday noise applied.
- Modifies System A trades to create System B, intentionally injecting EXACT amounts of specific breaks (Missing Trades, Price Mismatches, Quantity Mismatches, Timing Differences).
- Reconciles System A vs System B, identifying all matches and classifying breaks.
- Generates a comprehensive Excel Report and a Visual Dashboard summarization.

## Key Features
- **Real Market Grounding:** Synthetic prices are derived from actual NSE historical data (yfinance).
- **Comprehensive Validation:** Strict asserts ensure data integrity (no negative prices, accurate notional calculations).
- **Rule-Based Severity:** Automatically assigns severity (LOW, MEDIUM, HIGH, CRITICAL) to exceptions based on variance tolerances.
- **Detailed Audit Trail:** Exception logs capture exact variances and aging.
- **Modular & Extensible:** The reconciliation logic is fully decoupled from data generation and reporting.

## Tech Stack
- **Python 3.10+**
- **Pandas** (Data manipulation and reconciliation)
- **NumPy** (Volatility and statistical calculations)
- **yfinance** (Real market data ingestion)
- **Matplotlib** (Visual dashboard generation)
- **OpenPyXL** (Multi-sheet Excel report generation)

## How to Run
1. Install requirements:
   ```bash
   pip install pandas numpy yfinance matplotlib openpyxl
   ```
2. Run the main orchestration script:
   ```bash
   python main.py
   ```

## Sample Output
Running the script generates two key artifacts in the current directory:
1. `Daily_Reconciliation_Pack_YYYYMMDD_HHMMSS.xlsx`: A multi-sheet Excel file containing Summary Metrics, Exception Logs, Breakdown by Category, Matched Trades, and Market Context.
2. `Risk_Dashboard_YYYYMMDD_HHMMSS.png`: A 2x2 visual dashboard containing a horizontal bar chart of severity, a pie chart of break types, a histogram of price variances, and a line chart of real market price trends.

## Interactive Dashboard
You can run the Streamlit frontend to interact with the reconciliation engine visually:
```bash
streamlit run app.py
```
This dashboard allows Risk Controllers to:
1. Upload Front Office and Back Office trade logs.
2. View real-time exception analytics (Break Type pie charts, Variance histograms).
3. Download the structured Excel report.

## Risk Forecasting
A standalone Value-at-Risk (VaR) module calculates the predictive market risk exposure for the reconciled (clean) portfolio:
- Calculates 95% Historical VaR and Expected Shortfall (CVaR).
- Tracks a 30-day rolling VaR window to show exposure changes over time.
- Integrated directly into the Streamlit dashboard under the "Risk Forecast" tab.

## API Documentation
A FastAPI server exposes the reconciliation logic as a microservice.
Start the server:
```bash
uvicorn api:app --reload
```
Endpoints:
- `GET /health` : Health check.
- `POST /upload-and-reconcile` : Upload `system_a` and `system_b` CSVs. Returns JSON metrics and a downloadable report link.
- `GET /download-report/{report_id}` : Downloads the generated Excel report.
- `POST /calculate-var` : Upload a CSV of trades to compute portfolio VaR.

## Architecture Diagram
```text
trade-reconciliation-engine/
├── data_generator.py               # Ingests market data and generates synthetic trades
├── reconciler.py                   # Core reconciliation logic and rules engine
├── reporter.py                     # Excel and Matplotlib generation
├── main.py                         # CLI orchestration script
├── risk_forecast.py                # Value-at-Risk (VaR) predictive analytics
├── app.py                          # Streamlit interactive dashboard frontend
├── api.py                          # FastAPI REST API backend
├── requirements.txt                # Project dependencies
├── README.md                       # Documentation
└── data/
    ├── system_a_trades.csv         # Front Office log
    └── system_b_trades.csv         # Back Office log
```

## Future Enhancements
- **Database Integration:** Store trades and break history in a SQL database (PostgreSQL) instead of in-memory DataFrames to allow historical aging analysis.
- **Machine Learning Break Resolution:** Train a classifier on historical break resolutions to automatically suggest actions (e.g., "Auto-match with tolerance", "Escalate to Front Office").
