"""
risk_forecast.py

Value-at-Risk (VaR) forecasting module.
Calculates historical VaR, Expected Shortfall (CVaR), and rolling metrics for a given portfolio of trades.
"""

import pandas as pd
import numpy as np

def calculate_var(returns: pd.Series, confidence: float = 0.95, method: str = 'historical') -> dict:
    """
    Calculates Value at Risk (VaR) and Conditional VaR (Expected Shortfall).
    
    Args:
        returns (pd.Series): Daily returns series.
        confidence (float): Confidence level (e.g., 0.95 for 95%).
        method (str): Calculation method. Currently supports 'historical'.
        
    Returns:
        dict: Dictionary containing var_daily, var_annualized, cvar, and confidence.
    """
    if method != 'historical':
        raise ValueError("Only 'historical' method is supported currently.")
        
    if returns.empty:
        return {'var_daily': 0.0, 'var_annualized': 0.0, 'cvar': 0.0, 'confidence': confidence}

    # For historical VaR, we find the percentile corresponding to 1 - confidence
    # e.g., 95% confidence means we look at the 5th percentile (0.05)
    alpha = 1.0 - confidence
    
    # Calculate daily VaR (usually expressed as a positive number or negative return)
    # Using numpy percentile
    var_daily = np.percentile(returns.dropna(), alpha * 100)
    
    # Annualized VaR assumes 252 trading days
    var_annualized = var_daily * np.sqrt(252)
    
    # Conditional VaR (Expected Shortfall): average of returns worse than the VaR threshold
    cvar = returns[returns <= var_daily].mean()
    
    # Handle case where no returns are worse than VaR
    if pd.isna(cvar):
        cvar = var_daily
        
    return {
        'var_daily': var_daily,
        'var_annualized': var_annualized,
        'cvar': cvar,
        'confidence': confidence
    }

def calculate_portfolio_var(trades_df: pd.DataFrame, confidence: float = 0.95) -> dict:
    """
    Calculates portfolio VaR directly from a DataFrame of trades.
    Extracts simulated 'returns' from the price history.
    """
    if trades_df.empty or 'price' not in trades_df.columns:
        return {'var_daily': 0.0, 'var_annualized': 0.0, 'cvar': 0.0, 'confidence': confidence}
        
    # We simulate daily returns simply using the percentage change in the price column
    # Sorting by date to ensure chronological returns
    # Group by trade_date to form a chronological daily price series
    if 'trade_date' in trades_df.columns:
        daily_prices = trades_df.groupby('trade_date')['price'].mean()
    else:
        daily_prices = trades_df['price']
        
    returns = daily_prices.pct_change().dropna()
    
    return calculate_var(returns, confidence=confidence, method='historical')

def rolling_var(returns: pd.Series, window: int = 30, confidence: float = 0.95) -> pd.Series:
    """
    Calculates a rolling VaR over a specified window.
    """
    alpha = 1.0 - confidence
    # Apply rolling percentile to the series
    roll_var = returns.rolling(window=window).apply(lambda x: np.percentile(x.dropna(), alpha * 100) if len(x.dropna()) > 0 else np.nan, raw=False)
    return roll_var

def generate_var_report(var_metrics: dict, filename: str = 'VaR_Report.xlsx'):
    """
    Generates an Excel output containing VaR metrics.
    Note: A robust version would write out the rolling series and distribution arrays.
    """
    try:
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:
            # Summary Sheet
            summary_df = pd.DataFrame([var_metrics])
            summary_df.to_excel(writer, sheet_name='VaR Summary', index=False)
            
            # Additional sheets can be added here if rolling series arrays are passed
            # e.g. pd.DataFrame({'Rolling VaR': rolling_series}).to_excel(...)
        print(f"Generated VaR report: {filename}")
    except Exception as e:
        print(f"Error generating VaR report: {e}")
