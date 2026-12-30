"""Read-only metrics API. Start with `make api`; it listens on this machine only."""
from __future__ import annotations

from datetime import date
from functools import lru_cache

from fastapi import Depends, FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field

from service.query import CATALOG, MAX_METRICS, MAX_ROWS, InvalidQuery, QuerySpec, Runner

app = FastAPI(title="CartToCash metrics", description="Read-only access to the defined metrics.")


class QueryBody(BaseModel):
    model_config = ConfigDict(extra="forbid")  # an unexpected field such as "sql" is an error

    metrics: list[str] = Field(min_length=1, max_length=MAX_METRICS)
    group_by: list[str] = Field(default_factory=list, max_length=2)
    start: date | None = None
    end: date | None = None
    country: str | None = Field(default=None, max_length=60)
    months_since_first: int | None = None
    order: str | None = None
    limit: int | None = Field(default=None, ge=1, le=MAX_ROWS)


@lru_cache(maxsize=1)
def runner() -> Runner:
    return Runner()


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/metrics")
def metrics() -> dict:
    return CATALOG


@app.post("/query")
def query(body: QueryBody, run: Runner = Depends(runner)) -> dict:
    try:
        return {"rows": run.run(QuerySpec(**body.model_dump()))}
    except InvalidQuery as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
