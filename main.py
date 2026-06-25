"""
main.py

Orchestrates the entire Trade Reconciliation workflow.
"""

import pandas as pd
from datetime import datetime
from data_generator import download_real_market_data, generate_system_a_trades, create_system_b_trades
from reconciler import reconcile
from reporter import generate_report, generate_dashboard
from validation import evaluate_engine_accuracy
from risk_forecast import calculate_portfolio_var
from backtest import kupiec_pof_test
from aging_simulation import simulate_aging_and_slas
import os

def main():
    print("==========================================================")
    print("      TRADE RECONCILIATION & EXCEPTION MANAGEMENT ENGINE   ")
    print("==========================================================")
    
    # Phase 1: Real Market Data Download
    real_data = download_real_market_data()
    if real_data.empty:
        print("Fatal: Market data download failed. Cannot proceed.")
        return
        
    # Phase 2: Hybrid Synthetic Trade Generation (Front Office)
    system_a = generate_system_a_trades(real_data)
    
    # Phase 3: Controlled Break Introduction (Back Office)
    system_b = create_system_b_trades(system_a, real_data)
    
    # Phase 4: Reconciliation Engine
    matched, breaks, rate = reconcile(system_a, system_b)
    
    # Phase 4.1: Validation
    accuracy_metrics = evaluate_engine_accuracy(breaks, 'ground_truth_breaks.json')
    
    # Phase 4.2: Aging and SLAs
    breaks, aging_trend_df = simulate_aging_and_slas(breaks)
    
    # Phase 4.3: VaR & Backtesting
    backtest_metrics = None
    returns_series = None
    var_daily = None
    if matched:
        clean_portfolio = system_a[system_a['trade_id'].isin(matched)].copy()
        clean_portfolio = clean_portfolio.sort_values(by='trade_date')
        if not clean_portfolio.empty:
            var_metrics = calculate_portfolio_var(clean_portfolio, confidence=0.95)
            var_daily = var_metrics.get('var_daily', 0)
            daily_prices = clean_portfolio.groupby('trade_date')['price'].mean()
            returns_series = daily_prices.pct_change().dropna()
            if not returns_series.empty:
                backtest_metrics = kupiec_pof_test(returns_series, var_daily, confidence=0.95)
                
    # Phase 5: Excel Report Generation
    generate_report(matched, breaks, rate, real_data, len(system_a), len(system_b), 
                    accuracy_metrics, backtest_metrics, aging_trend_df)
    
    # Phase 6: Visualization Dashboard Generation
    generate_dashboard(matched, breaks, rate, real_data, aging_trend_df, backtest_metrics, returns_series, var_daily)
    
    print("\n==========================================================")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    print(f"Workflow completed successfully at {timestamp}.")
    print("==========================================================")

if __name__ == '__main__':
    main()
