"""
aging_simulation.py

Simulates the lifecycle of breaks over a 10-business-day window to generate
backlog trends, aging metrics, and SLA escalations.
"""

import pandas as pd
import random
from datetime import timedelta, datetime

def simulate_aging_and_slas(breaks: list, base_date: datetime = None):
    """
    Simulates discovery and resolution dates for a list of breaks.
    Evaluates SLA escalations based on aging rules.
    
    Args:
        breaks (list): List of break dictionaries.
        base_date (datetime): The start of the 10-day window (default is today).
        
    Returns:
        tuple: (updated breaks, backlog trend dataframe)
    """
    if not base_date:
        base_date = datetime.today()
        
    # Generate a 10 business day window
    b_days = pd.bdate_range(end=base_date, periods=10).tolist()
    
    updated_breaks = []
    
    # SLA Rules
    # CRITICAL: > 1 day open
    # HIGH: > 2 days open
    # MEDIUM: > 5 days open
    
    # We will simulate the state as of `base_date` (the last day in the window)
    for b in breaks:
        new_b = b.copy()
        
        # Pick a random discovery date within the first 8 days of the window
        # so things have time to age
        disc_idx = random.randint(0, 7)
        disc_date = b_days[disc_idx]
        
        # 60% chance to be resolved
        is_resolved = random.random() < 0.60
        
        if is_resolved:
            # Pick a resolution date after discovery but <= base_date
            valid_res_dates = [d for d in b_days if d >= disc_date]
            res_date = random.choice(valid_res_dates)
            status = 'CLOSED'
            aging_days = len(pd.bdate_range(start=disc_date, end=res_date)) - 1
        else:
            res_date = None
            status = 'OPEN'
            aging_days = len(pd.bdate_range(start=disc_date, end=base_date)) - 1
            
        # Guarantee no negative aging days
        aging_days = max(0, aging_days)
        
        # SLA Escalation Evaluation
        escalated = False
        sev = new_b.get('severity', 'LOW')
        if status == 'OPEN':
            if sev == 'CRITICAL' and aging_days > 1:
                escalated = True
            elif sev == 'HIGH' and aging_days > 2:
                escalated = True
            elif sev == 'MEDIUM' and aging_days > 5:
                escalated = True
                
        new_b['discovered_date'] = disc_date.strftime('%Y-%m-%d')
        new_b['resolved_date'] = res_date.strftime('%Y-%m-%d') if res_date else None
        new_b['status'] = status
        new_b['aging_days'] = aging_days
        new_b['escalation_flag'] = escalated
        
        updated_breaks.append(new_b)
        
    # Calculate daily backlog trend
    trend_data = []
    for day in b_days:
        # Opened on this day
        opened = sum(1 for b in updated_breaks if b['discovered_date'] == day.strftime('%Y-%m-%d'))
        # Closed on this day
        closed = sum(1 for b in updated_breaks if b['resolved_date'] == day.strftime('%Y-%m-%d'))
        # Total open on this day: discovered <= day AND (not resolved OR resolved > day)
        net_open = sum(1 for b in updated_breaks 
                       if pd.to_datetime(b['discovered_date']) <= day and 
                          (b['resolved_date'] is None or pd.to_datetime(b['resolved_date']) > day))
                          
        trend_data.append({
            'date': day.strftime('%Y-%m-%d'),
            'opened': opened,
            'closed': closed,
            'net_open_backlog': net_open
        })
        
    trend_df = pd.DataFrame(trend_data)
    
    # Console alert for escalations
    escalations = [b for b in updated_breaks if b['escalation_flag']]
    print("\n=== PHASE: SLA ESCALATION ALERTS ===")
    print(f"Total active escalations: {len(escalations)}")
    if escalations:
        print("Writing escalations to escalations_alert.log...")
        with open('escalations_alert.log', 'w') as f:
            for e in escalations:
                f.write(f"ESCALATION: Trade {e['trade_id']} | Sev: {e['severity']} | Aging: {e['aging_days']} days\n")
                
    return updated_breaks, trend_df
