# BTC Spot Price History

Daily Bitcoin prices in US dollars since April 2013, from CoinGecko, published at [dailysatprice.com](https://dailysatprice.com).

| File | Contents |
|---|---|
| [`data/latest.csv`](https://dailysatprice.com/data/latest.csv) | Daily prices: `date,price` |
| [`data/latest.json`](https://dailysatprice.com/data/latest.json) | The same, as JSON |
| [`data/weekly.json`](https://dailysatprice.com/data/weekly.json) | One price per week, dated by its Monday |

## How it works

A GitHub Actions workflow runs `fetch_btc_data.py` once a day. It adds today's price to `data/latest.csv`, rebuilds the JSON files, commits the CSV and deploys to GitHub Pages.

If days are missing from the past year, the next run fills them in at their 00:00 UTC price. CoinGecko's free API doesn't go back further.

## Run it locally

Needs Python 3.9 or later and nothing else:

```bash
python3 fetch_btc_data.py
```

To host your own copy, set Source to "GitHub Actions" in Settings → Pages. A custom domain is set there too.
