# Metrics agent

Plain-English questions, answered only through the metric definitions.

```bash
AGENT_PROVIDER=ollama AGENT_MODEL=<model> PYTHONPATH=. .venv/bin/python -m service.agent "net revenue by country in 2010"
```

**How it works:** the model sees the metric catalog and returns either a JSON request or a refusal.
The request goes through the same validation as the [metrics API](metrics-api.md). The model never
writes SQL in this mode, so it cannot change data or invent a new definition of revenue.

**Evaluation:** [30 questions](../service/questions.py), 22 with a reference answer and 8 that
should be refused. It is compared with free text-to-SQL, which runs a single SELECT on a read-only
connection with file and network access off.

| Check | Result |
|---|---|
| Gold metric requests equal reference SQL (no model) | 22 of 22 (`results/agent_gold_check.json`) |
| Agent accuracy, metrics mode | pending a model run |
| Agent accuracy, text-to-SQL mode | pending a model run |

**Outcomes scored:** correct, wrong answer, false refusal, rejected request, correct refusal,
answered an unanswerable question.

**Limits:** the questions were written by the same person who wrote the metrics, so they favour
what the layer can express. A request that is valid but means the wrong thing is still possible.
