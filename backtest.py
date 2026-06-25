"""
backtest.py

Implements the Kupiec Proportion-of-Failures (POF) test for VaR backtesting.
"""

import numpy as np
import pandas as pd
from scipy.stats import chi2

def kupiec_pof_test(returns: pd.Series, var_daily: float, confidence: float = 0.95):
    """
    Runs the Kupiec POF test on a return series against a VaR threshold.
    
    Args:
        returns (pd.Series): Historical daily returns.
        var_daily (float): The estimated daily VaR (e.g. -0.02 for a 2% VaR).
        confidence (float): The confidence level (e.g., 0.95).
        
    Returns:
        dict: Test statistics and pass/fail result.
    """
    T = len(returns.dropna())
    if T == 0:
        return {"error": "No returns data"}
        
    # Expected proportion of breaches
    p = 1.0 - confidence
    
    # Assuming var_daily is negative or we check against it properly
    # If var_daily is a positive number representing loss, we check returns < -var_daily
    # Let's assume var_daily is negative (which our percentile method gives)
    threshold = var_daily if var_daily < 0 else -var_daily
    
    # Actual breaches
    breaches = returns[returns < threshold]
    N = len(breaches)
    
    # Observed proportion
    p_obs = N / T if T > 0 else 0
    
    # Kupiec LR Statistic
    # LR_POF = -2 * ln( ( (1-p)^(T-N) * p^N ) / ( (1 - N/T)^(T-N) * (N/T)^N ) )
    # Adding a small epsilon to prevent log(0)
    eps = 1e-10
    
    # Numerator
    num_part1 = (1 - p)**(T - N)
    num_part2 = (p)**N
    num = num_part1 * num_part2
    
    # Denominator
    den_p = N / T if T > 0 else 0
    # Guard against 0 or 1 to avoid power of 0 to 0 or similar if N=0 or N=T
    if N == 0:
        # If no breaches, simplified LR
        lr_stat = -2 * np.log(((1 - p)**T) + eps)
    elif N == T:
        lr_stat = -2 * np.log((p**T) + eps)
    else:
        den_part1 = (1 - den_p)**(T - N)
        den_part2 = (den_p)**N
        den = den_part1 * den_part2
        lr_stat = -2 * np.log((num / den) + eps)
        
    # Critical value from Chi-Square distribution with 1 degree of freedom at 95% confidence
    # (checking if model is miscalibrated at 5% significance level)
    critical_value = chi2.ppf(0.95, df=1)
    
    # If LR statistic > critical value, we reject the null hypothesis (the VaR model is bad)
    passed = bool(lr_stat <= critical_value)
    
    result = {
        "expected_breaches": round(p * T, 2),
        "observed_breaches": N,
        "breach_dates": breaches.index.astype(str).tolist(),
        "breach_returns": breaches.tolist(),
        "kupiec_lr_statistic": lr_stat,
        "critical_value": critical_value,
        "passed": passed,
        "p_value": 1 - chi2.cdf(lr_stat, df=1)
    }
    
    print("\n=== PHASE: VaR BACKTESTING (KUPIEC POF) ===")
    print(f"Expected breaches: {result['expected_breaches']}")
    print(f"Observed breaches: {result['observed_breaches']}")
    print(f"Kupiec LR statistic: {result['kupiec_lr_statistic']:.4f}")
    print(f"Result: {'PASS' if passed else 'FAIL'} calibration check.")
    
    return result
