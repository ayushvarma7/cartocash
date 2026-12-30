# Steps only you can do

Each related check is **pending**, not passed.

## 1. Real web data (Retailrocket)
1. Sign in to Kaggle (free) and download
   https://www.kaggle.com/datasets/retailrocket/ecommerce-dataset (CC BY-NC-SA 4.0).
2. Unzip `events.csv`, `item_properties_part1.csv` and `item_properties_part2.csv` into
   `data/retailrocket/`.
3. Run `make web-real` (Airflow stopped, so nothing else is writing).
4. Then rewrite sections 6 to 8 of `analysis/findings.md` and `docs/experiment-report.md` from the
   new `results/`, and update the README labels. Every web number changes.
The 893 MB of item properties is filtered to category and availability before loading; allow a few
minutes and several GB of free disk.

## 2. Tableau Public
Follow `dashboard/BUILD_GUIDE.md`. Pending: account, CSV check, building, publishing, link.

## 3. Memo reader test
Give `docs/memo.md` (nothing else) to a non-technical person. Ask: "What am I recommending, and
how would we know if it failed?" Write their answer and what confused them in
`results/memo_reader_test.md`.

## 4. GitHub
The repository is private and CI runs on every push.
1. Make it public when you are ready to show it.
2. Make a branch that changes `expr: signed_amount` to `expr: gross_amount` in
   `dbt/write_semantic.py`, run `.venv/bin/python dbt/write_semantic.py`, open a pull request and
   confirm CI fails. Turn on branch protection requiring `ci` so it blocks the merge.

## 5. Demo recording (3 to 5 minutes)
Naive revenue figure (`results/model_checks.json`) and why it is wrong; the revenue bridge; the
retention heatmap; the recommendation; the broken-metric pull request.

## 6. Airflow
`make airflow-up` creates `.env` with random local secrets. Nothing to sign up for.
The UI is at http://localhost:8088 (local only, no login).

## 7. Run the metrics agent with a real model
No model has been run yet, so there is **no accuracy figure**. Pick one option, then `make agent-eval`.

- Local, free: install Ollama, `ollama pull <model>`, then
  `AGENT_PROVIDER=ollama AGENT_MODEL=<model> make agent-eval`
- Anthropic: `export ANTHROPIC_API_KEY=...`, then `AGENT_PROVIDER=anthropic make agent-eval`
- OpenAI or compatible: `export OPENAI_API_KEY=...`, then
  `AGENT_PROVIDER=openai AGENT_MODEL=<model> make agent-eval`

Keys stay in your shell; never write them into a file in the repo. Hosted models may charge. The
results land in `results/agent_eval_*.json`; read the wrong answers before quoting a number.

## 8. Snowflake (optional)
Follow `docs/snowflake.md`. The loader is written but has never touched an account.

## 9. Alerts to chat (optional)
Put `ALERT_WEBHOOK_URL=<incoming webhook URL>` in `.env`, then restart Airflow. Without it, alerts
are written to `data/alerts.jsonl` only.
