import pandas as pd
import numpy as np
import yfinance as yf
from datetime import timedelta
import random
import json
import os

TICKERS = ['RELIANCE.NS', 'TCS.NS', 'INFY.NS', 'HDFCBANK.NS', 'ICICIBANK.NS']
MAPPED_TICKERS = [t.replace('.NS', '') for t in TICKERS]
COUNTERPARTIES = ['CITI', 'GS', 'JPM', 'MS', 'DB']
START_DATE = '2024-01-01'
END_DATE = '2025-06-24'

def download_real_market_data():
    """
    Phase 1: Downloads historical adjusted close prices for selected tickers.
    Returns a pandas DataFrame and prints required statistics.
    """
    print("=== PHASE 1: REAL MARKET DATA DOWNLOAD ===")
    try:
        # Try to download data using yfinance
        df = yf.download(TICKERS, start=START_DATE, end=END_DATE)['Close']
        
        # yf.download may sort column names alphabetically. Use dictionary to map safely.
        rename_map = {t: t.replace('.NS', '') for t in TICKERS}
        df = df.rename(columns=rename_map)
        
        # Clean data robustly: drop failed columns entirely
        df = df.dropna(axis=1, how='all')
        # Drop rows where all tickers are missing
        df = df.dropna(axis=0, how='all')
        # Forward fill any intermittent NaNs (holidays, etc)
        df = df.ffill().bfill()
        
        if df.empty:
            raise ValueError("Dataframe is empty after downloading market data.")
            
        # Cache the successful download for future fallbacks
        df.to_csv('market_data_cache.csv')

    except Exception as e:
        print(f"Error downloading market data: {e}")
        print("Attempting to load from local cache 'market_data_cache.csv'...")
        if os.path.exists('market_data_cache.csv'):
            df = pd.read_csv('market_data_cache.csv', index_col=0, parse_dates=True)
            print("Successfully loaded from local cache.")
        else:
            print("No local cache found. Fatal error.")
            return pd.DataFrame()

    # Calculate metrics
    num_days = len(df)
    first_date = df.index.min().strftime('%Y-%m-%d')
    last_date = df.index.max().strftime('%Y-%m-%d')
    
    print(f"Loaded {num_days} trading days from {first_date} to {last_date}.")
    
    for ticker in MAPPED_TICKERS:
        # Skip if ticker isn't in downloaded columns for some reason
        if ticker not in df.columns: continue 
        min_px = df[ticker].min()
        max_px = df[ticker].max()
        mean_px = df[ticker].mean()
        # Calculate daily returns
        returns = df[ticker].pct_change().dropna()
        # Calculate annualized volatility
        ann_vol = returns.std() * np.sqrt(252)
        print(f"[{ticker}] Min: {min_px:.2f}, Max: {max_px:.2f}, Mean: {mean_px:.2f}, Ann. Vol: {ann_vol:.2%}")
        
    return df

def generate_system_a_trades(real_price_data: pd.DataFrame, num_trades: int = 1000):
    """
    Phase 2: Generates baseline Front Office trades (System A).
    """
    print("\n=== PHASE 2: HYBRID SYNTHETIC TRADE GENERATION ===")
    trades = []
    dates = real_price_data.index
    
    for i in range(1, num_trades + 1):
        # 1-3. Select random ticker, date, and get real price
        available_tickers = list(real_price_data.columns)
        ticker = random.choice(available_tickers)
        trade_date = random.choice(dates)
        real_price = real_price_data.loc[trade_date, ticker]
        
        # 4-5. Apply intraday noise (+/- 1.5%) and round to 2 decimals
        noise_factor = random.uniform(0.985, 1.015)
        price = round(float(real_price) * noise_factor, 2)
        
        # 6. Random quantity between 100 and 10000
        quantity = random.randint(100, 10000)
        
        # 7. Calculate notional
        notional = round(quantity * price, 2)
        
        # 8. Random counterparty
        counterparty = random.choice(COUNTERPARTIES)
        
        # 9. Format zero-padded trade_id
        trade_id = f"TRD{i:06d}"
        
        trades.append({
            'trade_id': trade_id,
            'trade_date': trade_date.strftime('%Y-%m-%d'),
            'ticker': ticker,
            'quantity': quantity,
            'price': price,
            'counterparty': counterparty,
            'notional': notional
        })
        
    df_a = pd.DataFrame(trades)
    
    # Perform strict validation checks
    valid_notional = all(abs(df_a['quantity'] * df_a['price'] - df_a['notional']) <= 0.01)
    valid_positive = all((df_a['price'] >= 0) & (df_a['quantity'] >= 0) & (df_a['notional'] >= 0))
    # Note: formatting dates to string for matching check
    valid_dates = all(df_a['trade_date'].isin(dates.strftime('%Y-%m-%d')))
    valid_tickers = all(df_a['ticker'].isin(list(real_price_data.columns)))
    valid_counterparties = all(df_a['counterparty'].isin(COUNTERPARTIES))
    
    # Print requested metrics
    print(f"Total trades generated: {len(df_a)}")
    print(f"Price range: Min={df_a['price'].min()}, Max={df_a['price'].max()}, Mean={df_a['price'].mean():.2f}")
    print(f"Notional range: Min={df_a['notional'].min()}, Max={df_a['notional'].max()}, Mean={df_a['notional'].mean():.2f}")
    print("Validation checks:")
    print(f" - Notional match: {'PASS' if valid_notional else 'FAIL'}")
    print(f" - Positive values: {'PASS' if valid_positive else 'FAIL'}")
    print(f" - Valid dates: {'PASS' if valid_dates else 'FAIL'}")
    print(f" - Valid tickers/CPTYs: {'PASS' if valid_tickers and valid_counterparties else 'FAIL'}")
    
    try:
        # Save to csv
        df_a.to_csv('system_a_trades.csv', index=False)
        print("Saved to system_a_trades.csv")
    except Exception as e:
        print(f"Error saving system_a_trades.csv: {e}")
        
    return df_a

def create_system_b_trades(df_a: pd.DataFrame, real_price_data: pd.DataFrame):
    """
    Phase 3: Creates Back Office trades (System B) with controlled breaks.
    """
    print("\n=== PHASE 3: CONTROLLED BREAK INTRODUCTION ===")
    # Copy source of truth to mutate
    df_b = df_a.copy()
    
    # 1. MISSING_TRADE (Delete exactly 15 random rows)
    missing_indices = random.sample(list(df_b.index), 15)
    
    # Dictionary to track injected breaks
    ground_truth = {}
    for idx in missing_indices:
        ground_truth[df_b.at[idx, 'trade_id']] = 'MISSING_TRADE'
        
    df_b = df_b.drop(missing_indices)
    
    # Allocate distinct indices for the remaining mutations
    available_indices = list(df_b.index)
    break_indices = random.sample(available_indices, 35) # 20 price + 10 qty + 5 timing
    price_idx = break_indices[:20]
    qty_idx = break_indices[20:30]
    time_idx = break_indices[30:35]
    
    # Cache valid dates
    dates = list(real_price_data.index)
    
    # 2. PRICE_MISMATCH (Modify exactly 20 random rows)
    for idx in price_idx:
        ground_truth[df_b.at[idx, 'trade_id']] = 'PRICE_MISMATCH'
        ticker = df_b.at[idx, 'ticker']
        curr_date_str = df_b.at[idx, 'trade_date']
        curr_date = pd.to_datetime(curr_date_str)
        
        try:
            # Find the index of the trade date
            date_loc = dates.index(curr_date)
            if date_loc + 1 < len(dates):
                # Next day exists in our data
                next_date = dates[date_loc + 1]
                new_price = round(float(real_price_data.loc[next_date, ticker]), 2)
            else:
                # Last date in data: apply random noise
                noise = random.uniform(0.97, 1.03)
                new_price = round(df_b.at[idx, 'price'] * noise, 2)
        except ValueError:
            # Fallback if date is somehow not in list
            new_price = round(df_b.at[idx, 'price'] * random.uniform(0.97, 1.03), 2)
            
        # Update price and notional
        df_b.at[idx, 'price'] = new_price
        df_b.at[idx, 'notional'] = round(df_b.at[idx, 'quantity'] * new_price, 2)

    # 3. QUANTITY_MISMATCH (Modify exactly 10 random rows)
    for i, idx in enumerate(qty_idx):
        ground_truth[df_b.at[idx, 'trade_id']] = 'QUANTITY_MISMATCH'
        if i == 0:
            df_b.at[idx, 'quantity'] = df_b.at[idx, 'quantity'] * 10
        else:
            df_b.at[idx, 'quantity'] += random.randint(1, 50)
        # Recalculate notional
        df_b.at[idx, 'notional'] = round(df_b.at[idx, 'quantity'] * df_b.at[idx, 'price'], 2)
        
    # 4. TIMING_DIFFERENCE (Modify exactly 5 random rows)
    for i, idx in enumerate(time_idx):
        ground_truth[df_b.at[idx, 'trade_id']] = 'TIMING_DIFFERENCE'
        curr_date = pd.to_datetime(df_b.at[idx, 'trade_date'])
        # Increment by 1 calendar day
        new_date = curr_date + timedelta(days=1)
        df_b.at[idx, 'trade_date'] = new_date.strftime('%Y-%m-%d')
        if i == 0:
            df_b.at[idx, 'price'] = round(df_b.at[idx, 'price'] * 1.005, 2)
        
    # Validation on System B
    valid_notional = all(abs(df_b['quantity'] * df_b['price'] - df_b['notional']) <= 0.01)
    no_duplicates = len(df_b['trade_id'].unique()) == len(df_b)
    
    print(f"System B row count: {len(df_b)}")
    print("Break summary: 15 MISSING, 20 PRICE, 10 QUANTITY, 5 TIMING")
    print("Validation checks:")
    print(f" - Notional match: {'PASS' if valid_notional else 'FAIL'}")
    print(f" - No duplicates: {'PASS' if no_duplicates else 'FAIL'}")
    
    try:
        # Save mutated file
        df_b.to_csv('system_b_trades.csv', index=False)
        print("Saved to system_b_trades.csv")
        
        with open('ground_truth_breaks.json', 'w') as f:
            json.dump(ground_truth, f, indent=4)
        print("Saved to ground_truth_breaks.json")
    except Exception as e:
        print(f"Error saving files: {e}")
        
    return df_b
