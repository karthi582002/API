# Fake Orders API (Python FastAPI)

A tiny API that produces 1 to 3 fake orders **every minute, 24/7**
(about 1,400 orders every 12 hours).
Azure Data Factory fetches the new orders every 12 hours, saves them to ADLS, and transforms them.

Each minute's orders are worked out from the clock (the minute is the random seed),
so the same minute always gives the same orders. No database is needed, and nothing is
lost if a free host puts the app to sleep or restarts it.

## Architecture

```
Fake Orders API (FastAPI on Render)     1-3 new orders every minute
        |
        |  GET /orders?since=<12 hours ago>&until=<now>   + header x-api-key
        v
ADF pipeline (schedule trigger: 12:00 AM and 12:00 PM IST)
   1. Copy activity  ->  ADLS  bronze/orders/orders_<date-time>.json   (raw)
   2. Data flow      ->  ADLS  silver/orders/                          (cleaned)
```

## 1. Run it on your computer

```bash
pip install -r requirements.txt
uvicorn main:app --reload
```

Open in the browser:
- http://127.0.0.1:8000/orders - orders from the last 60 minutes
- http://127.0.0.1:8000/orders?since=2026-12-13T00:00:00Z - orders from that time until now
- http://127.0.0.1:8000/orders?since=2026-12-13T00:00:00Z&until=2026-12-13T12:00:00Z - one window
- http://127.0.0.1:8000/docs - test page

Times are in UTC, like `2026-12-13T00:00:00Z`. You can go back up to 7 days.

## API key

| Request | What you get |
|---|---|
| No key, or a wrong key | Masked data: `customer_name: "D****"`, `phone: "98******27"`, `email: "d****@****.com"` |
| Header `x-api-key: demo-key-123` | Full data: real names, phones and emails |

```bash
curl http://127.0.0.1:8000/orders                                   # masked
curl -H "x-api-key: demo-key-123" http://127.0.0.1:8000/orders      # full
```

Use your own key instead of the practice one by setting the `API_KEY` environment variable.
Never put the real key in GitHub.

## 2. Put it online (Render, free)

1. Push this folder to a GitHub repo.
2. On render.com: **New → Web Service**, pick the repo.
3. Build command: `pip install -r requirements.txt`
4. Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
5. Environment variable: `API_KEY` = your secret key
6. Deploy. You get a URL like `https://fake-orders-api.onrender.com`.

The free tier sleeps when idle, and the first request can take up to a minute to wake it.
Data isn't lost, because it comes from the clock. Just set **Retry = 3** on the ADF Copy activity.

## 3. ADF setup

**Linked service:** HTTP, base URL `https://fake-orders-api.onrender.com/`, authentication Anonymous.

**Source dataset:** HTTP, format **JSON**, with two parameters, `since` and `until`.
Relative URL:
```
@concat('orders?since=', dataset().since, '&until=', dataset().until)
```

**Copy activity**
- Source: the dataset above
  - `since` = `@formatDateTime(addHours(pipeline().TriggerTime, -12), 'yyyy-MM-ddTHH:mm:ssZ')`
  - `until` = `@formatDateTime(pipeline().TriggerTime, 'yyyy-MM-ddTHH:mm:ssZ')`
- Source → **Additional headers**: `x-api-key: <your key>`
  (without it you still get data, but masked)
- Sink: ADLS JSON dataset in folder `bronze/orders`, file name
  `@concat('orders_', formatDateTime(pipeline().TriggerTime, 'yyyyMMdd_HHmm'), '.json')`
- General → **Retry**: 3

**Data flow (basic transformations)**
- Source: `bronze/orders/*.json`, Document form = **Array of documents**
- Derived column: `city = upper(city)`
- Aggregate: group by `category`, `total_sales = sum(total_amount)`
- Sink: `silver/orders` (Parquet or CSV)

**Trigger:** Schedule, every 12 hours, time zone **India Standard Time**, start at 12:00 AM.
Then **Publish all**.

Because each run asks for exactly the 12 hours before its trigger time, runs never overlap
or miss orders, and re-running a failed run gives the same data.
