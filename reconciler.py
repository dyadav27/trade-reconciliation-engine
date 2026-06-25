"""
reconciler.py

Responsible for matching Front Office and Back Office trades field-by-field,
detecting breaks, assigning severity, and calculating reconciliation metrics.
Includes Auto-Resolution logic and Audit Trails.
"""

import pandas as pd
import json
from datetime import timedelta

def reconcile(system_a: pd.DataFrame, system_b: pd.DataFrame):
    """
    Phase 4: Field-by-field reconciliation engine.
    Returns matched trades list, breaks list, and reconciliation rate.
    """
    print("\n=== PHASE 4: RECONCILIATION ENGINE ===")
    
    # Convert DataFrames to dictionary for fast O(1) lookup by trade_id
    a_dict = system_a.set_index('trade_id').to_dict('index')
    b_dict = system_b.set_index('trade_id').to_dict('index')
    
    matched = []
    breaks = []
    
    # Helper for T+1 check
    def is_t_plus_one(date_a, date_b):
        try:
            da = pd.to_datetime(date_a)
            db = pd.to_datetime(date_b)
            return (db - da) == timedelta(days=1)
        except:
            return False

    # Iterate through System A (Source of Truth) to check against System B
    for trade_id, a_data in a_dict.items():
        if trade_id not in b_dict:
            # 1. MISSING_TRADE break creation
            audit = {"condition": "trade_id not in system_b"}
            breaks.append({
                'trade_id': trade_id,
                'break_type': 'MISSING_TRADE',
                'severity': 'HIGH',
                'field': 'trade_id',
                'system_a_value': 'PRESENT',
                'system_b_value': 'MISSING',
                'variance': 'N/A',
                'status': 'OPEN',
                'auto_resolvable': False,
                'suggested_resolution': 'Needs manual review',
                'computation_audit': json.dumps(audit)
            })
            continue
            
        b_data = b_dict[trade_id]
        is_match = True
        
        # Check T+1 condition globally for this trade to use in auto-resolution
        t_plus_1 = is_t_plus_one(a_data['trade_date'], b_data['trade_date'])
        
        # Compare PRICE field
        if abs(float(a_data['price']) - float(b_data['price'])) > 0.01:
            is_match = False
            variance_pct = abs(a_data['price'] - b_data['price']) / a_data['price'] * 100
            
            # Boundary fix: >= 5.0 is HIGH
            severity = 'HIGH' if variance_pct >= 5.0 else 'MEDIUM'
            
            # Auto-Resolution check
            auto_resolvable = False
            suggested_resolution = 'Needs manual review'
            if variance_pct < 1.0 and t_plus_1:
                auto_resolvable = True
                suggested_resolution = 'Settlement timing lag'
                
            audit = {
                "front_price": float(a_data['price']),
                "back_price": float(b_data['price']),
                "pct_diff": float(variance_pct),
                "threshold": 5.0,
                "t_plus_1_check": t_plus_1,
                "classification": severity
            }
                
            breaks.append({
                'trade_id': trade_id,
                'break_type': 'PRICE_MISMATCH',
                'severity': severity,
                'field': 'price',
                'system_a_value': a_data['price'],
                'system_b_value': b_data['price'],
                'variance': f"{variance_pct:.2f}%",
                'status': 'OPEN',
                'auto_resolvable': auto_resolvable,
                'suggested_resolution': suggested_resolution,
                'computation_audit': json.dumps(audit)
            })
            
        # Compare QUANTITY field
        if int(a_data['quantity']) != int(b_data['quantity']):
            is_match = False
            variance = abs(a_data['quantity'] - b_data['quantity'])
            
            qa = int(a_data['quantity'])
            qb = int(b_data['quantity'])
            
            auto_resolvable = False
            suggested_resolution = 'Needs manual review'
            if qa == qb * 10 or qb == qa * 10:
                auto_resolvable = True
                suggested_resolution = 'Likely fat-finger error, flag for confirmation'
                
            audit = {
                "front_qty": qa,
                "back_qty": qb,
                "diff": variance,
                "is_10x": (qa == qb * 10 or qb == qa * 10),
                "classification": "MEDIUM"
            }
                
            breaks.append({
                'trade_id': trade_id,
                'break_type': 'QUANTITY_MISMATCH',
                'severity': 'MEDIUM',
                'field': 'quantity',
                'system_a_value': a_data['quantity'],
                'system_b_value': b_data['quantity'],
                'variance': str(variance),
                'status': 'OPEN',
                'auto_resolvable': auto_resolvable,
                'suggested_resolution': suggested_resolution,
                'computation_audit': json.dumps(audit)
            })
            
        # Compare TRADE_DATE field
        if str(a_data['trade_date']).strip() != str(b_data['trade_date']).strip():
            is_match = False
            
            auto_resolvable = False
            suggested_resolution = 'Needs manual review'
            if t_plus_1:
                # If there's also a minor price mismatch, the price check handles it, but we can also auto-resolve the timing difference itself.
                # Actually, any T+1 could be auto-resolvable if we consider T+1 a normal lag, but prompt specifically said:
                # "Price mismatch under 1% AND trade date is exactly T+1 -> auto-resolve as 'Settlement timing lag'".
                # Let's say pure T+1 is also auto-resolvable? The prompt doesn't say. Let's strictly follow: "Everything else -> Needs manual review".
                pass
                
            audit = {
                "front_date": str(a_data['trade_date']),
                "back_date": str(b_data['trade_date']),
                "is_t_plus_1": t_plus_1,
                "classification": "LOW"
            }
            
            breaks.append({
                'trade_id': trade_id,
                'break_type': 'TIMING_DIFFERENCE',
                'severity': 'LOW',
                'field': 'trade_date',
                'system_a_value': a_data['trade_date'],
                'system_b_value': b_data['trade_date'],
                'variance': 'T+1' if t_plus_1 else 'Date Diff',
                'status': 'OPEN',
                'auto_resolvable': auto_resolvable,
                'suggested_resolution': suggested_resolution,
                'computation_audit': json.dumps(audit)
            })
            
        # Compare COUNTERPARTY field
        if str(a_data['counterparty']).strip() != str(b_data['counterparty']).strip():
            is_match = False
            
            audit = {
                "front_cpty": str(a_data['counterparty']),
                "back_cpty": str(b_data['counterparty']),
                "classification": "MEDIUM"
            }
            breaks.append({
                'trade_id': trade_id,
                'break_type': 'COUNTERPARTY_MISMATCH',
                'severity': 'MEDIUM',
                'field': 'counterparty',
                'system_a_value': a_data['counterparty'],
                'system_b_value': b_data['counterparty'],
                'variance': f"{a_data['counterparty']} vs {b_data['counterparty']}",
                'status': 'OPEN',
                'auto_resolvable': False,
                'suggested_resolution': 'Needs manual review',
                'computation_audit': json.dumps(audit)
            })
            
        # If no discrepancies are found across tested fields, it's a match
        if is_match:
            matched.append(trade_id)
            
    # Check for trades in System B but not in System A
    for trade_id, b_data in b_dict.items():
        if trade_id not in a_dict:
            # UNAUTHORIZED_TRADE break creation
            audit = {"condition": "trade_id not in system_a"}
            breaks.append({
                'trade_id': trade_id,
                'break_type': 'UNAUTHORIZED_TRADE',
                'severity': 'CRITICAL',
                'field': 'trade_id',
                'system_a_value': 'MISSING',
                'system_b_value': 'PRESENT',
                'variance': 'N/A',
                'status': 'ESCALATE',
                'auto_resolvable': False,
                'suggested_resolution': 'Needs manual review',
                'computation_audit': json.dumps(audit)
            })
            
    # Calculate required final metrics
    total_a = len(system_a)
    total_b = len(system_b)
    matched_count = len(matched)
    break_count = len(breaks)
    recon_rate = (matched_count / total_a) * 100 if total_a > 0 else 0.0
    
    # Categorize breaks for the print summary
    break_df = pd.DataFrame(breaks) if breaks else pd.DataFrame(columns=['severity', 'break_type', 'auto_resolvable'])
    severity_counts = break_df['severity'].value_counts() if not break_df.empty else {}
    type_counts = break_df['break_type'].value_counts() if not break_df.empty else {}
    
    auto_resolvable_count = break_df['auto_resolvable'].sum() if not break_df.empty and 'auto_resolvable' in break_df.columns else 0
    auto_res_pct = (auto_resolvable_count / break_count * 100) if break_count > 0 else 0.0
    
    # Print metrics as requested
    print(f"Total trades in A: {total_a}")
    print(f"Total trades in B: {total_b}")
    print(f"Matched count: {matched_count}")
    print(f"Break count: {break_count}")
    print(f"Reconciliation rate: {recon_rate:.2f}%")
    print(f"Auto-resolvable breaks: {auto_resolvable_count} ({auto_res_pct:.1f}%)")
    
    print("\nBreaks by Severity:")
    for sev in ['CRITICAL', 'HIGH', 'MEDIUM', 'LOW']:
        print(f" - {sev}: {severity_counts.get(sev, 0)}")
        
    print("\nBreaks by Type:")
    break_types_to_print = ['MISSING_TRADE', 'PRICE_MISMATCH', 'QUANTITY_MISMATCH', 
                            'TIMING_DIFFERENCE', 'UNAUTHORIZED_TRADE', 'COUNTERPARTY_MISMATCH']
    for btype in break_types_to_print:
        print(f" - {btype}: {type_counts.get(btype, 0)}")
        
    return matched, breaks, recon_rate
