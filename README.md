# STEAPA Radar — market observations

Scheduled scan of public Binance USDT-M perpetual pairs, including contracts without spot listings. No account connection, API key, orders, trading or leverage. Scans only finalized 1-minute candles. EARLY_VOLUME and FAST_MOVE are separate alerts; futures-only alerts have stricter volume/pressure filters. Signals can be late, wrong, or after the peak. Not a trading strategy.

`python3 -m unittest -v` runs tests; `python3 radar.py` fetches current public data. The workflow runs every five minutes on a best-effort basis; GitHub may delay or drop scheduled jobs. Results appear in Actions logs and the job summary (no paid artifact storage). In case of access restrictions or rate limiting, it stops — no proxies or bypasses. No personal data or credentials are stored in the repo. Do not enable paid runners.

Data: https://developers.binance.com/docs/derivatives/usds-margined-futures/market-data/rest-api/Kline-Candlestick-Data ; https://developers.binance.com/docs/binance-spot-api-docs/rest-api/market-data-endpoints
