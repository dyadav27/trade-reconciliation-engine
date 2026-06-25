"""
reporter.py

Generates outputs for stakeholders: an Excel workbook with reconciliation metrics and logs,
and a visual Dashboard summarizing the breaks and underlying market data.
"""

import pandas as pd
import numpy as np
from datetime import datetime
import matplotlib.pyplot as plt
import openpyxl

def generate_report(matched: list, breaks: list, rate: float, real_data: pd.DataFrame, 
                    sys_a_count: int, sys_b_count: int, accuracy_metrics: dict = None, 
                    backtest_metrics: dict = None, aging_trend_df: pd.DataFrame = None):
    """
    Phase 5: Generates a multi-sheet Excel report.
    """
    print("\n=== PHASE 5: EXCEL REPORT GENERATION ===")
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"Daily_Reconciliation_Pack_{timestamp}.xlsx"
    
    try:
        with pd.ExcelWriter(filename, engine='openpyxl') as writer:
            break_df = pd.DataFrame(breaks) if breaks else pd.DataFrame()
            sev_counts = break_df['severity'].value_counts() if not break_df.empty and 'severity' in break_df.columns else {}
            escalated_count = break_df['escalation_flag'].sum() if not break_df.empty and 'escalation_flag' in break_df.columns else 0
            auto_res_count = break_df['auto_resolvable'].sum() if not break_df.empty and 'auto_resolvable' in break_df.columns else 0
            
            # --- Sheet 1: Summary Metrics ---
            summary_data = {
                'Metric': [
                    'Total Trades (System A)',
                    'Total Trades (System B)',
                    'Matched Trades',
                    'Total Breaks',
                    'Reconciliation Rate (%)',
                    'Auto-Resolvable Breaks',
                    'Active Escalations',
                    'High Severity Breaks',
                    'Medium Severity Breaks',
                    'Low Severity Breaks',
                    'Critical Severity Breaks'
                ],
                'Value': [
                    sys_a_count,
                    sys_b_count,
                    len(matched),
                    len(breaks),
                    round(rate, 2),
                    auto_res_count,
                    escalated_count,
                    sev_counts.get('HIGH', 0),
                    sev_counts.get('MEDIUM', 0),
                    sev_counts.get('LOW', 0),
                    sev_counts.get('CRITICAL', 0)
                ]
            }
            pd.DataFrame(summary_data).to_excel(writer, sheet_name='Summary Metrics', index=False)
            
            # --- Sheet 2: Exception Log ---
            if not break_df.empty:
                cols = ['trade_id', 'break_type', 'severity', 'field', 'system_a_value', 'system_b_value', 'variance', 
                        'status', 'auto_resolvable', 'suggested_resolution', 'discovered_date', 'resolved_date', 
                        'aging_days', 'escalation_flag', 'computation_audit']
                # Ensure all columns exist
                for c in cols:
                    if c not in break_df.columns:
                        break_df[c] = ''
                break_df[cols].to_excel(writer, sheet_name='Exception Log', index=False)
            else:
                pd.DataFrame().to_excel(writer, sheet_name='Exception Log', index=False)
                
            # --- Sheet 3: Breakdown by Category ---
            if not break_df.empty:
                cat_breakdown = break_df['break_type'].value_counts().reset_index()
                cat_breakdown.columns = ['Break Type', 'Count']
                cat_breakdown.to_excel(writer, sheet_name='Breakdown by Category', index=False)
            else:
                pd.DataFrame(columns=['Break Type', 'Count']).to_excel(writer, sheet_name='Breakdown by Category', index=False)
                
            # --- Sheet 4: Engine Accuracy ---
            if accuracy_metrics:
                pd.DataFrame([accuracy_metrics]).to_excel(writer, sheet_name='Engine Accuracy', index=False)
            else:
                pd.DataFrame(columns=['Status']).to_excel(writer, sheet_name='Engine Accuracy', index=False)
                
            # --- Sheet 5: VaR Backtest ---
            if backtest_metrics and "error" not in backtest_metrics:
                bt_df = pd.DataFrame([{
                    "Expected Breaches": backtest_metrics.get("expected_breaches"),
                    "Observed Breaches": backtest_metrics.get("observed_breaches"),
                    "Kupiec LR Statistic": backtest_metrics.get("kupiec_lr_statistic"),
                    "Critical Value": backtest_metrics.get("critical_value"),
                    "Passed": backtest_metrics.get("passed")
                }])
                bt_df.to_excel(writer, sheet_name='VaR Backtest', index=False)
            else:
                pd.DataFrame(columns=['Status']).to_excel(writer, sheet_name='VaR Backtest', index=False)
                
            # --- Sheet 6: Break Aging ---
            if aging_trend_df is not None and not aging_trend_df.empty:
                aging_trend_df.to_excel(writer, sheet_name='Break Aging', index=False)
            else:
                pd.DataFrame(columns=['Status']).to_excel(writer, sheet_name='Break Aging', index=False)
                
            # --- Sheet 7: Market Context ---
            if not real_data.empty:
                market_context = []
                for ticker in real_data.columns:
                    series = real_data[ticker]
                    ann_vol = series.pct_change().std() * np.sqrt(252)
                    market_context.append({
                        'Ticker': ticker,
                        'Min_Price': round(series.min(), 2),
                        'Max_Price': round(series.max(), 2),
                        'Avg_Volatility': round(ann_vol, 4)
                    })
                pd.DataFrame(market_context).to_excel(writer, sheet_name='Market Context', index=False)

        # Reopen workbook to auto-adjust column widths
        wb = openpyxl.load_workbook(filename)
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            for col in ws.columns:
                max_length = 0
                column = col[0].column_letter
                for cell in col:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(str(cell.value))
                    except:
                        pass
                ws.column_dimensions[column].width = (max_length + 2)
        wb.save(filename)
        
        print(f"Generated Excel report: {filename}")
        return filename
    except Exception as e:
        print(f"Error generating report: {e}")
        return None

def generate_dashboard(matched: list, breaks: list, rate: float, real_data: pd.DataFrame, 
                       aging_trend_df: pd.DataFrame = None, backtest_metrics: dict = None, returns_series: pd.Series = None, var_daily: float = None):
    """
    Phase 6: Generates a 3x2 visual Dashboard.
    """
    print("\n=== PHASE 6: VISUALIZATION ===")
    try:
        break_df = pd.DataFrame(breaks) if breaks else pd.DataFrame()
        matched_count = len(matched)
        
        # Setup 3x2 grid
        fig, axs = plt.subplots(3, 2, figsize=(16, 15))
        fig.suptitle('Risk Controllers: Daily Trade Reconciliation Dashboard', fontsize=18, weight='bold')
        fig.subplots_adjust(hspace=0.4)
        
        # Panel 1: Reconciliation Summary
        ax = axs[0, 0]
        if not break_df.empty and 'severity' in break_df.columns:
            sev_counts = break_df['severity'].value_counts()
        else:
            sev_counts = pd.Series(dtype=int)
            
        labels = ['Matched', 'LOW', 'MEDIUM', 'HIGH', 'CRITICAL']
        counts = [
            matched_count,
            sev_counts.get('LOW', 0),
            sev_counts.get('MEDIUM', 0),
            sev_counts.get('HIGH', 0),
            sev_counts.get('CRITICAL', 0)
        ]
        colors = ['#2ca02c', '#1f77b4', '#ff7f0e', '#d62728', '#9467bd']
        ax.barh(labels, counts, color=colors)
        ax.set_title('Reconciliation Summary by Severity')
        for i, v in enumerate(counts):
            ax.text(v + (max(counts)*0.01 if max(counts) > 0 else 0), i, str(v), va='center')
            
        # Panel 2: Break Type Distribution
        ax = axs[0, 1]
        if not break_df.empty and 'break_type' in break_df.columns:
            type_counts = break_df['break_type'].value_counts()
            if not type_counts.empty:
                ax.pie(type_counts, labels=type_counts.index, autopct='%1.1f%%', startangle=90)
            else:
                ax.text(0.5, 0.5, 'No Breaks Detected', ha='center', va='center')
        else:
            ax.text(0.5, 0.5, 'No Breaks Detected', ha='center', va='center')
        ax.set_title('Break Type Distribution')
        
        # Panel 3: Real Price Trends
        ax = axs[1, 0]
        if not real_data.empty and 'RELIANCE' in real_data.columns:
            sample_data = real_data['RELIANCE'].tail(30)
            ax.plot(sample_data.index, sample_data.values, marker='o', linestyle='-', color='teal')
            ax.set_title('Real Price Trends: RELIANCE (Last 30 Days)')
            ax.tick_params(axis='x', rotation=45)
            
        # Panel 4: Price Variance Distribution
        ax = axs[1, 1]
        if not break_df.empty and 'PRICE_MISMATCH' in break_df['break_type'].values:
            price_breaks = break_df[break_df['break_type'] == 'PRICE_MISMATCH'].copy()
            variances = price_breaks['variance'].str.replace('%', '').astype(float)
            if not variances.empty:
                ax.hist(variances, bins=10, color='skyblue', edgecolor='black')
                ax.axvline(5, color='red', linestyle='dashed', linewidth=1.5, label='5% Threshold')
                ax.set_title('Price Variance Distribution')
                ax.legend()
        else:
            ax.text(0.5, 0.5, 'No Price Breaks', ha='center', va='center')
            
        # Panel 5: Break Aging Trend
        ax = axs[2, 0]
        if aging_trend_df is not None and not aging_trend_df.empty:
            ax.plot(aging_trend_df['date'], aging_trend_df['opened'], marker='o', color='red', label='Opened')
            ax.plot(aging_trend_df['date'], aging_trend_df['closed'], marker='s', color='green', label='Closed')
            ax.plot(aging_trend_df['date'], aging_trend_df['net_open_backlog'], marker='^', color='orange', label='Backlog')
            ax.set_title('Break Aging / Backlog Trend (10 Days)')
            ax.tick_params(axis='x', rotation=45)
            ax.legend()
        else:
            ax.text(0.5, 0.5, 'No Aging Data', ha='center', va='center')
            
        # Panel 6: VaR Backtest Breaches
        ax = axs[2, 1]
        if returns_series is not None and var_daily is not None:
            # Positive var_daily typically means loss size. We plot returns vs -var_daily
            threshold = var_daily if var_daily < 0 else -var_daily
            # Align dates to string or index
            ax.plot(returns_series.index, returns_series.values, color='grey', alpha=0.5, label='Daily Returns')
            ax.axhline(threshold, color='red', linestyle='dashed', label='95% VaR Threshold')
            
            # Highlight breaches
            breaches = returns_series[returns_series < threshold]
            if not breaches.empty:
                ax.scatter(breaches.index, breaches.values, color='red', zorder=5, label='Breaches')
                
            ax.set_title('VaR Backtest: Returns vs Threshold')
            ax.tick_params(axis='x', rotation=45)
            ax.legend()
        else:
            ax.text(0.5, 0.5, 'No Backtest Data', ha='center', va='center')
            
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        png_name = f"Risk_Dashboard_{timestamp}.png"
        fig.tight_layout()
        plt.savefig(png_name)
        print(f"Generated Dashboard: {png_name}")
        
    except Exception as e:
        print(f"Error generating dashboard: {e}")
