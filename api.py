"""
api.py

FastAPI REST API for Trade Reconciliation & Exception Management.
Provides endpoints for health checks, uploading/reconciling trades, downloading reports, and calculating VaR.
"""

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
import pandas as pd
import io
import os
import uuid
from typing import Dict

# Import from our existing modules
from reconciler import reconcile
from reporter import generate_report
from risk_forecast import calculate_portfolio_var
from data_generator import download_real_market_data
from validation import evaluate_engine_accuracy
from backtest import kupiec_pof_test
from aging_simulation import simulate_aging_and_slas

api = FastAPI(title="Trade Reconciliation API")

# Enable CORS for frontend access
api.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# In-memory dictionary to map report IDs to file paths
REPORT_STORAGE: Dict[str, str] = {}

@api.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "ok", "service": "trade-reconciliation-api"}

@api.post("/upload-and-reconcile")
async def upload_and_reconcile(system_a: UploadFile = File(...), system_b: UploadFile = File(...)):
    """
    Accepts Front Office (System A) and Back Office (System B) trades.
    Runs reconciliation and generates a downloadable Excel report.
    """
    try:
        # Read uploaded CSV files into pandas DataFrames
        df_a = pd.read_csv(io.StringIO(str(await system_a.read(), 'utf-8')))
        df_b = pd.read_csv(io.StringIO(str(await system_b.read(), 'utf-8')))
        
        # Ensure 'trade_id' exists as it's the primary key
        if 'trade_id' not in df_a.columns or 'trade_id' not in df_b.columns:
            raise HTTPException(status_code=400, detail="Uploaded files must contain a 'trade_id' column.")
            
        # Run reconciliation using existing core engine logic
        matched, breaks, rate = reconcile(df_a, df_b)
        
        accuracy_metrics = evaluate_engine_accuracy(breaks, 'ground_truth_breaks.json')
        breaks, aging_trend_df = simulate_aging_and_slas(breaks)
        
        # Calculate break metrics
        break_df = pd.DataFrame(breaks) if breaks else pd.DataFrame(columns=['severity', 'break_type', 'auto_resolvable', 'escalation_flag'])
        severity_counts = break_df['severity'].value_counts().to_dict() if not break_df.empty else {}
        type_counts = break_df['break_type'].value_counts().to_dict() if not break_df.empty else {}
        
        auto_resolvable = int(break_df['auto_resolvable'].sum()) if not break_df.empty and 'auto_resolvable' in break_df.columns else 0
        escalations = int(break_df['escalation_flag'].sum()) if not break_df.empty and 'escalation_flag' in break_df.columns else 0
        
        # Download real data (required for the report context)
        real_data = download_real_market_data()
        
        backtest_metrics = None
        if matched and not real_data.empty:
            clean_portfolio = df_a[df_a['trade_id'].isin(matched)].copy()
            clean_portfolio = clean_portfolio.sort_values(by='trade_date')
            if not clean_portfolio.empty:
                var_metrics = calculate_portfolio_var(clean_portfolio, confidence=0.95)
                var_daily = var_metrics.get('var_daily', 0)
                daily_prices = clean_portfolio.groupby('trade_date')['price'].mean()
                returns_series = daily_prices.pct_change().dropna()
                if not returns_series.empty:
                    backtest_metrics = kupiec_pof_test(returns_series, var_daily, confidence=0.95)
                    
        import glob
        # Run generation
        generate_report(matched, breaks, rate, real_data, len(df_a), len(df_b), accuracy_metrics, backtest_metrics, aging_trend_df)
        
        # Find the latest generated Excel file
        list_of_files = glob.glob('Daily_Reconciliation_Pack_*.xlsx')
        if not list_of_files:
            raise Exception("Report generation failed to produce a file.")
        latest_file = max(list_of_files, key=os.path.getctime)
        
        report_id = str(uuid.uuid4())
        REPORT_STORAGE[report_id] = os.path.abspath(latest_file)
        
        return {
            "reconciliation_rate": round(rate, 2),
            "matched_count": len(matched),
            "break_count": len(breaks),
            "auto_resolvable_count": auto_resolvable,
            "escalation_count": escalations,
            "accuracy_metrics": accuracy_metrics,
            "backtest_metrics": {k:v for k,v in backtest_metrics.items() if k not in ['breach_dates', 'breach_returns']} if backtest_metrics else None,
            "breaks_by_severity": {
                "HIGH": severity_counts.get("HIGH", 0),
                "MEDIUM": severity_counts.get("MEDIUM", 0),
                "LOW": severity_counts.get("LOW", 0),
                "CRITICAL": severity_counts.get("CRITICAL", 0)
            },
            "breaks_by_type": type_counts,
            "download_url": f"/download-report/{report_id}"
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@api.get("/download-report/{report_id}")
async def download_report(report_id: str):
    """
    Downloads the generated Excel report.
    """
    if report_id not in REPORT_STORAGE:
        raise HTTPException(status_code=404, detail="Report not found")
        
    file_path = REPORT_STORAGE[report_id]
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="File no longer exists on server")
        
    return FileResponse(path=file_path, filename=os.path.basename(file_path), media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

@api.post("/calculate-var")
async def calculate_var_endpoint(trades_file: UploadFile = File(...)):
    """
    Calculates Value at Risk (VaR) from an uploaded CSV file of matched trades.
    """
    try:
        df = pd.read_csv(io.StringIO(str(await trades_file.read(), 'utf-8')))
        if 'price' not in df.columns:
            raise HTTPException(status_code=400, detail="Trades file must contain a 'price' column.")
            
        metrics = calculate_portfolio_var(df, confidence=0.95)
        return metrics
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))
