#!/usr/bin/env python3
"""Fetch BTC spot price history and save as CSV."""

import requests
import pandas as pd
from datetime import datetime, timedelta, timezone
import os
import sys

def load_existing_data(path='data/latest.csv'):
    """Load the history committed in this repo. Fails if it is missing, so a short file is never published."""
    df = pd.read_csv(path)
    df['date'] = pd.to_datetime(df['date']).dt.date
    print(f"Loaded {len(df)} existing records from {path}")
    return df

def fetch_current_btc_price():
    """Fetch current BTC price from CoinGecko free API (no API key required)."""
    url = "https://api.coingecko.com/api/v3/simple/price"
    params = {
        "ids": "bitcoin",
        "vs_currencies": "usd"
    }

    try:
        print("Fetching current BTC price from CoinGecko free API...")
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        data = response.json()

        price = data['bitcoin']['usd']
        today = datetime.now(timezone.utc).date()

        print(f"Current BTC price: ${price:,.2f}")
        return pd.DataFrame([{'date': today, 'price': price}])

    except requests.exceptions.RequestException as e:
        print(f"Error fetching current price: {e}")
        sys.exit(1)

def fill_missing_days(df, today):
    """Add days missing from the past year, at CoinGecko's 00:00 UTC price. No request if none are missing."""
    have = set(df['date'])
    past_year = [today - timedelta(days=n) for n in range(364, 0, -1)]  # the free API stops at 365 days
    missing = [day for day in past_year if day not in have]
    if not missing:
        return df

    url = "https://api.coingecko.com/api/v3/coins/bitcoin/market_chart"
    params = {
        "vs_currency": "usd",
        "days": (today - missing[0]).days + 1,
        "interval": "daily"
    }

    try:
        print(f"Fetching {len(missing)} missing days since {missing[0]}...")
        response = requests.get(url, params=params, timeout=30)
        response.raise_for_status()
        prices = {datetime.fromtimestamp(ms / 1000, timezone.utc).date(): price for ms, price in response.json()['prices']}
    except (requests.exceptions.RequestException, KeyError, TypeError, ValueError) as e:
        # Today's price still gets saved, and the next run tries these days again.
        print(f"Could not fetch missing days: {e!r}")
        return df

    filled = [{'date': day, 'price': round(prices[day], 2)} for day in missing if prices.get(day)]
    print(f"Filled {len(filled)} of {len(missing)} missing days")
    return pd.concat([df, pd.DataFrame(filled)], ignore_index=True) if filled else df

def save_weekly_json(df, output_dir='data'):
    """Save Monday-weekly aggregated JSON for strategyrainbow live fetch (no republish)."""
    import json
    # weekly bucket to Monday of ISO week, last row wins (same as strategyrainbow)
    tmp = df.copy()
    tmp['date'] = pd.to_datetime(tmp['date'])
    # ISO week -> Monday
    def monday_of(d):
        # d is Timestamp
        iso = d.isocalendar()
        # find Monday of that ISO week
        # use fromisocalendar (py3.8+)
        try:
            mon = datetime.fromisocalendar(iso.year, iso.week, 1).date()
        except AttributeError:
            # fallback: subtract weekday
            mon = (d - pd.Timedelta(days=d.weekday())).date()
        return mon
    tmp['monday'] = tmp['date'].apply(monday_of)
    # keep last per monday
    tmp = tmp.sort_values('date')
    weekly = tmp.groupby('monday', as_index=False).last()
    weekly = weekly.sort_values('monday')
    out = [{"date": str(r.monday), "price": float(r.price)} for _, r in weekly.iterrows()]
    os.makedirs(output_dir, exist_ok=True)
    # latest weekly JSON + versioned
    latest_json = os.path.join(output_dir, 'weekly.json')
    with open(latest_json, 'w') as f:
        json.dump(out, f)
    print(f"Weekly JSON saved to {latest_json} ({len(out)} weeks)")
    # also save latest.json (same shape, convenient alias)
    with open(os.path.join(output_dir, 'latest.json'), 'w') as f:
        json.dump([{"date": str(r.date.date() if hasattr(r.date, 'date') else r.date), "price": float(r.price)} for _, r in df.sort_values('date').iterrows()], f)
    return out

def save_csv(df, output_dir='data'):
    """Save DataFrame to CSV with timestamp in filename."""
    os.makedirs(output_dir, exist_ok=True)

    # Generate filename with current date
    timestamp = datetime.now().strftime('%Y%m%d')
    filename = f"btc_spot_{timestamp}.csv"
    filepath = os.path.join(output_dir, filename)

    # Save to CSV
    df.to_csv(filepath, index=False)
    print(f"Data saved to {filepath}")

    # Also save as latest.csv for easy reference
    latest_path = os.path.join(output_dir, 'latest.csv')
    df.to_csv(latest_path, index=False)
    print(f"Data also saved to {latest_path}")

    return filename

def update_index_html(latest_filename):
    """Update index.html to redirect to the latest CSV file."""
    html_content = f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <meta http-equiv="refresh" content="0; url=data/latest.csv">
    <title>BTC Spot Price Data</title>
</head>
<body>
    <h1>BTC Spot Price Historical Data</h1>
    <p>Redirecting to the latest data...</p>
    <p>If not redirected, <a href="data/latest.csv">click here for the latest data</a></p>
    <p>Latest file: <a href="data/{latest_filename}">{latest_filename}</a></p>
    <p>Source code available on <a href="https://github.com/olddatasets/btc-spot-downloader">GitHub</a></p>
</body>
</html>"""

    with open('index.html', 'w') as f:
        f.write(html_content)
    print(f"Updated index.html to point to {latest_filename}")

def main():
    """Main execution function."""
    # Load existing historical data
    df_existing = load_existing_data()

    # Fetch today's price
    df_today = fetch_current_btc_price()
    today = df_today['date'].iloc[0]

    df_existing = fill_missing_days(df_existing, today)

    # Check if today's data already exists
    if today in df_existing['date'].values:
        print(f"Price for {today} already exists, updating...")
        # Remove existing entry for today
        df_existing = df_existing[df_existing['date'] != today]

    # Append today's price
    df = pd.concat([df_existing, df_today], ignore_index=True)

    # Sort by date
    df = df.sort_values('date').reset_index(drop=True)

    print(f"Total records: {len(df)}")
    print(f"Date range: {df['date'].min()} to {df['date'].max()}")

    # Save to CSV + weekly JSON (for strategyrainbow live fetch)
    filename = save_csv(df)
    save_weekly_json(df)

    # Update index.html
    update_index_html(filename)

    print("Done!")

if __name__ == "__main__":
    main()
