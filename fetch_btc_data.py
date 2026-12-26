#!/usr/bin/env python3
"""Add today's Bitcoin price to data/latest.csv, then rebuild the JSON files from it."""

import csv
import json
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.request import urlopen

API = 'https://api.coingecko.com/api/v3'
DATA = Path(__file__).parent / 'data'


def get(path):
    with urlopen(f'{API}/{path}', timeout=30) as response:
        return json.load(response)


def fetch_current_price():
    return float(get('simple/price?ids=bitcoin&vs_currencies=usd')['bitcoin']['usd'])


def fetch_daily_prices(days):
    """Return 00:00 UTC prices by day, except today's, which is the latest. The free API allows 365 days."""
    points = get(f'coins/bitcoin/market_chart?vs_currency=usd&interval=daily&days={days}')['prices']
    return {datetime.fromtimestamp(ms / 1000, timezone.utc).date(): round(float(price), 2)
            for ms, price in points if price}


def fill_missing_days(history, today):
    """Add the days missing from the past year. Makes no request if there are none."""
    past_year = [today - timedelta(days=n) for n in range(364, 0, -1)]
    missing = [day for day in past_year if day not in history]
    if not missing:
        return
    try:
        prices = fetch_daily_prices((today - missing[0]).days + 1)
    except Exception as error:
        # Never lose today's price over this. The next run tries these days again.
        print(f'Could not fetch missing days: {error!r}')
        return
    found = {day: prices[day] for day in missing if day in prices}
    history.update(found)
    print(f'Filled {len(found)} of {len(missing)} missing days')


def load_history():
    # A missing file is an error: starting from nothing would publish an almost empty history.
    with open(DATA / 'latest.csv', newline='') as file:
        return {date.fromisoformat(row['date']): float(row['price']) for row in csv.DictReader(file)}


def save(history):
    days = sorted(history.items())
    # Each week is dated by its Monday and keeps its last price.
    weeks = {day - timedelta(days=day.weekday()): price for day, price in days}

    (DATA / 'latest.csv').write_text('date,price\n' + ''.join(f'{day},{price}\n' for day, price in days))
    for name, rows in ('latest.json', days), ('weekly.json', weeks.items()):
        (DATA / name).write_text(json.dumps([{'date': str(day), 'price': price} for day, price in rows]))


def main():
    history = load_history()
    price = fetch_current_price()
    today = datetime.now(timezone.utc).date()
    history[today] = price
    fill_missing_days(history, today)
    save(history)
    print(f'{today}: ${price:,.2f}, {len(history)} days since {min(history)}')


if __name__ == '__main__':
    main()
