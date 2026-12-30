# Metrics API

`make api`, then open http://127.0.0.1:8000/docs. It listens on this machine only and has no login,
so do not expose it.

| Route | Does |
|---|---|
| `GET /metrics` | the metric names and definitions |
| `POST /query` | one validated MetricFlow query |

```bash
curl -s http://127.0.0.1:8000/query -H 'content-type: application/json' -d '{"metrics": ["net_revenue"], "group_by": ["year"]}'
```

**What keeps it read-only:** there is no SQL input; metric and dimension names come from an allow
list; a country filter must match a country in the data; unknown fields are rejected; and queries
run on a private copy of the warehouse taken at start. Restart it to see newly loaded data.
