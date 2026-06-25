"""
app.py

Streamlit Interactive Dashboard for Risk Controllers.
Provides a front-end interface for Trade Reconciliation, Risk Forecasting, and Analytics.
"""

import streamlit as st
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import os
import glob

# Import from core modules
from reconciler import reconcile
from reporter import generate_report
from risk_forecast import calculate_portfolio_var, rolling_var
from data_generator import download_real_market_data
from validation import evaluate_engine_accuracy
from backtest import kupiec_pof_test
from aging_simulation import simulate_aging_and_slas

st.set_page_config(
    page_title="Risk Controllers: Trade Reconciliation & Exception Management",
    layout="wide"
)

if 'reconciled' not in st.session_state:
    st.session_state['reconciled'] = False
if 'matched_ids' not in st.session_state:
    st.session_state['matched_ids'] = []
if 'breaks' not in st.session_state:
    st.session_state['breaks'] = []
if 'rate' not in st.session_state:
    st.session_state['rate'] = 0.0
if 'sys_a_df' not in st.session_state:
    st.session_state['sys_a_df'] = None
if 'sys_b_df' not in st.session_state:
    st.session_state['sys_b_df'] = None
if 'report_file' not in st.session_state:
    st.session_state['report_file'] = None
if 'accuracy' not in st.session_state:
    st.session_state['accuracy'] = None
if 'aging_df' not in st.session_state:
    st.session_state['aging_df'] = None
if 'backtest' not in st.session_state:
    st.session_state['backtest'] = None

st.sidebar.title("Navigation")
page = st.sidebar.radio("Go to", ["Upload & Reconcile", "Exception Analytics", "Risk Forecast"])

def run_reconciliation(file_a, file_b):
    """Executes the reconciliation engine and saves results to session state."""
    with st.spinner("Reconciling trades..."):
        try:
            sys_a = pd.read_csv(file_a)
            sys_b = pd.read_csv(file_b)
            
            st.session_state['sys_a_df'] = sys_a
            st.session_state['sys_b_df'] = sys_b
            
            # Phase 4: Reconciliation Engine
            matched, breaks, rate = reconcile(sys_a, sys_b)
            
            # Phase 4.1: Validation
            accuracy_metrics = evaluate_engine_accuracy(breaks, 'ground_truth_breaks.json')
            st.session_state['accuracy'] = accuracy_metrics
            
            # Phase 4.2: Aging and SLAs
            breaks, aging_trend_df = simulate_aging_and_slas(breaks)
            st.session_state['aging_df'] = aging_trend_df
            
            # Phase 4.3: Backtesting prep
            backtest_metrics = None
            if matched:
                clean_portfolio = sys_a[sys_a['trade_id'].isin(matched)].copy()
                clean_portfolio = clean_portfolio.sort_values(by='trade_date')
                if not clean_portfolio.empty:
                    var_metrics = calculate_portfolio_var(clean_portfolio, confidence=0.95)
                    var_daily = var_metrics.get('var_daily', 0)
                    returns_series = clean_portfolio['price'].pct_change().dropna()
                    if not returns_series.empty:
                        backtest_metrics = kupiec_pof_test(returns_series, var_daily, confidence=0.95)
            st.session_state['backtest'] = backtest_metrics
            
            real_data = download_real_market_data()
            report_file = generate_report(matched, breaks, rate, real_data, len(sys_a), len(sys_b), accuracy_metrics, backtest_metrics, aging_trend_df)
            st.session_state['report_file'] = report_file
            
            st.session_state['matched_ids'] = matched
            st.session_state['breaks'] = breaks
            st.session_state['rate'] = rate
            st.session_state['reconciled'] = True
            
            st.success("Reconciliation completed successfully!")
        except Exception as e:
            st.error(f"Error during reconciliation: {e}")

if page == "Upload & Reconcile":
    st.markdown("## Upload & Reconcile")
    st.write("Upload Front Office and Back Office trades for daily batch reconciliation.")
    
    col1, col2 = st.columns(2)
    with col1:
        file_a = st.file_uploader("System A (Front Office) CSV", type=["csv"])
    with col2:
        file_b = st.file_uploader("System B (Back Office) CSV", type=["csv"])
        
    if file_a and file_b:
        if st.button("Run Reconciliation", type="primary"):
            run_reconciliation(file_a, file_b)
            
    if st.session_state['reconciled']:
        st.markdown("### Reconciliation Summary")
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Reconciliation Rate", f"{st.session_state['rate']:.2f}%")
        m2.metric("Matched Trades", len(st.session_state['matched_ids']))
        m3.metric("Total Breaks", len(st.session_state['breaks']))
        
        break_df = pd.DataFrame(st.session_state['breaks'])
        auto_res = int(break_df['auto_resolvable'].sum()) if not break_df.empty and 'auto_resolvable' in break_df.columns else 0
        esc = int(break_df['escalation_flag'].sum()) if not break_df.empty and 'escalation_flag' in break_df.columns else 0
        
        m4.metric("Auto-Resolvable %", f"{(auto_res/len(st.session_state['breaks'])*100):.1f}%" if len(st.session_state['breaks']) > 0 else "0%")
        m5.metric("Active Escalations", esc)
        
        if st.session_state['report_file'] and os.path.exists(st.session_state['report_file']):
            with open(st.session_state['report_file'], "rb") as f:
                st.download_button(
                    label="Download Excel Report",
                    data=f,
                    file_name=os.path.basename(st.session_state['report_file']),
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
                )
        
        st.markdown("### Exception Log Preview")
        if not break_df.empty:
            st.dataframe(break_df.head(10))
        else:
            st.success("No breaks detected! Clean reconciliation.")

elif page == "Exception Analytics":
    if not st.session_state['reconciled']:
        st.warning("Please run reconciliation first in the 'Upload & Reconcile' tab.")
    else:
        st.markdown("## Exception Analytics")
        breaks = st.session_state['breaks']
        break_df = pd.DataFrame(breaks) if breaks else pd.DataFrame()
        
        acc = st.session_state['accuracy']
        if acc:
            st.markdown("### Engine Accuracy Validation")
            a1, a2, a3 = st.columns(3)
            a1.metric("Precision", f"{acc['precision']*100:.2f}%")
            a2.metric("Recall", f"{acc['recall']*100:.2f}%")
            a3.metric("F1 Score", f"{acc['f1_score']*100:.2f}%")
            
        if break_df.empty:
            st.success("No breaks to analyze.")
        else:
            c1, c2 = st.columns(2)
            with c1:
                st.markdown("#### Breaks by Severity")
                sev_counts = break_df['severity'].value_counts()
                for s in ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']:
                    if s not in sev_counts:
                        sev_counts[s] = 0
                sev_counts = sev_counts[['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']]
                fig, ax = plt.subplots(figsize=(6,4))
                ax.bar(sev_counts.index, sev_counts.values, color=['#9467bd', '#d62728', '#ff7f0e', '#1f77b4'])
                st.pyplot(fig)
                
            with c2:
                st.markdown("#### Breaks by Type")
                type_counts = break_df['break_type'].value_counts()
                fig2, ax2 = plt.subplots(figsize=(6,4))
                ax2.pie(type_counts.values, labels=type_counts.index, autopct='%1.1f%%', startangle=90)
                st.pyplot(fig2)
                
            st.markdown("### Full Exception Log")
            st.dataframe(break_df)
            
            if st.session_state['aging_df'] is not None:
                st.markdown("### Break Aging & Backlog Trend")
                adf = st.session_state['aging_df']
                fig3, ax3 = plt.subplots(figsize=(12, 4))
                ax3.plot(adf['date'], adf['opened'], marker='o', color='red', label='Opened')
                ax3.plot(adf['date'], adf['closed'], marker='s', color='green', label='Closed')
                ax3.plot(adf['date'], adf['net_open_backlog'], marker='^', color='orange', label='Backlog')
                ax3.set_ylabel("Number of Breaks")
                ax3.tick_params(axis='x', rotation=45)
                ax3.legend()
                st.pyplot(fig3)

elif page == "Risk Forecast":
    if not st.session_state['reconciled']:
        st.warning("Please run reconciliation first in the 'Upload & Reconcile' tab.")
    else:
        st.markdown("## Risk Forecast")
        sys_a = st.session_state['sys_a_df']
        matched_ids = st.session_state['matched_ids']
        
        if not matched_ids or sys_a is None:
            st.error("No matched trades available for forecasting.")
        else:
            clean_portfolio = sys_a[sys_a['trade_id'].isin(matched_ids)].copy()
            var_metrics = calculate_portfolio_var(clean_portfolio, confidence=0.95)
            
            v1, v2 = st.columns(2)
            v1.metric("Portfolio VaR (95%)", f"{abs(var_metrics['var_daily']) * 100:.2f}%")
            v2.metric("Expected Shortfall (CVaR)", f"{abs(var_metrics['cvar']) * 100:.2f}%")
            
            bt = st.session_state['backtest']
            if bt:
                st.markdown("### Kupiec Proportion-of-Failures Backtest")
                b1, b2, b3, b4 = st.columns(4)
                b1.metric("Expected Breaches", bt['expected_breaches'])
                b2.metric("Observed Breaches", bt['observed_breaches'])
                b3.metric("Kupiec LR Statistic", f"{bt['kupiec_lr_statistic']:.4f}")
                b4.metric("Calibration Status", "PASS" if bt['passed'] else "FAIL")
            
            # Group by trade_date to create a proper daily time-series of the portfolio's average price
            daily_prices = clean_portfolio.groupby('trade_date')['price'].mean()
            returns = daily_prices.pct_change().dropna()
            
            if not returns.empty and len(returns) >= 30:
                roll_v = rolling_var(returns, window=30)
                st.markdown("### 30-Day Rolling VaR (95%)")
                fig4, ax4 = plt.subplots(figsize=(12, 4))
                ax4.plot(returns.index[29:], abs(roll_v.dropna()) * 100, color='red')
                ax4.set_ylabel("VaR (%)")
                ax4.tick_params(axis='x', rotation=45)
                st.pyplot(fig4)
