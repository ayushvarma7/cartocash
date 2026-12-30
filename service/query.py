"""The only way the API and the agent reach data: a validated MetricFlow query.

No SQL and no free-text filters are accepted. Metric and dimension names come from an allow list,
filter values are checked against the data, and queries run on a private copy of the warehouse.
"""
from __future__ import annotations

import csv
import os
import shutil
import subprocess
import sys
import tempfile
import threading
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import duckdb

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "dbt"))

from write_semantic import METRICS  # noqa: E402

CATALOG = {m["name"]: m["description"] for m in METRICS}

TIME = {"year", "month", "day"}
ORDER_LINE = {"gross_revenue", "cancelled_value", "net_revenue", "orders", "average_order_value",
              "active_customers"}
CUSTOMER = {"new_customers", "repeat_customers", "repeat_purchase_rate"}
COHORT = {"retained_customers", "cohort_customers", "retention_rate"}
WEB = set(CATALOG) - ORDER_LINE - CUSTOMER - COHORT

# family -> public dimension name -> MetricFlow dimension
FAMILIES = [
    (ORDER_LINE, {"country": "order_line__country"}),
    (CUSTOMER, {"acquisition_country": "customer__acquisition_country"}),
    (COHORT, {"months_since_first": "cohort_cell__months_since_first"}),
    (WEB, {"category": "web_session__first_view_category",
           "hour": "web_session__start_hour_utc"}),
]
MAX_METRICS, MAX_GROUPS, MAX_ROWS = 4, 2, 1000


class InvalidQuery(ValueError):
    """The request is outside what the semantic layer offers."""


@dataclass
class QuerySpec:
    metrics: list[str]
    group_by: list[str] = field(default_factory=list)
    start: date | None = None
    end: date | None = None
    country: str | None = None
    months_since_first: int | None = None
    order: str | None = None
    limit: int | None = None

    def dimensions(self) -> dict[str, str]:
        """Check the request and return the public-to-MetricFlow dimension map for it."""
        if not 1 <= len(self.metrics) <= MAX_METRICS:
            raise InvalidQuery(f"ask for 1 to {MAX_METRICS} metrics")
        if not all(isinstance(m, str) for m in self.metrics):
            raise InvalidQuery("metric names must be text")
        if len(set(self.metrics)) != len(self.metrics):
            raise InvalidQuery("ask for each metric once")
        unknown = [m for m in self.metrics if m not in CATALOG]
        if unknown:
            raise InvalidQuery(f"unknown metric: {', '.join(map(str, unknown))}")
        families = [dims for names, dims in FAMILIES if set(self.metrics) <= names]
        if not families:
            raise InvalidQuery("these metrics cannot be combined in one query")
        dims = families[0]
        if len(self.group_by) > MAX_GROUPS or len(set(self.group_by)) != len(self.group_by):
            raise InvalidQuery(f"group by at most {MAX_GROUPS} different dimensions")
        for name in self.group_by:
            if name not in TIME and name not in dims:
                raise InvalidQuery(f"{name} is not a dimension of {', '.join(self.metrics)}")
        if len(TIME & set(self.group_by)) > 1:
            raise InvalidQuery("group by one time grain only")
        if self.country is not None and not isinstance(self.country, str):
            raise InvalidQuery("country must be a single name")
        if self.country is not None and "country" not in dims and "acquisition_country" not in dims:
            raise InvalidQuery("these metrics have no country")
        if self.months_since_first is not None:
            if "months_since_first" not in dims:
                raise InvalidQuery("months_since_first applies to retention metrics only")
            if not 0 <= self.months_since_first <= 24:
                raise InvalidQuery("months_since_first must be 0 to 24")
        if (set(self.metrics) & COHORT and self.months_since_first is None
                and "months_since_first" not in self.group_by):
            raise InvalidQuery("retention needs months_since_first as a filter or a group")
        if self.start and self.end and self.start > self.end:
            raise InvalidQuery("start is after end")
        if self.order not in (None, "asc", "desc"):
            raise InvalidQuery("order must be asc or desc")
        if self.limit is not None and not 1 <= self.limit <= MAX_ROWS:
            raise InvalidQuery(f"limit must be 1 to {MAX_ROWS}")
        return dims


class Runner:
    """Runs validated queries with the `mf` command on a snapshot taken at start."""

    def __init__(self, database: str | os.PathLike | None = None):
        self._lock = threading.Lock()  # DuckDB allows one process on the file at a time
        default = ROOT / "data/warehouse/cartocash.duckdb"
        source = Path(database or os.environ.get("CARTOCASH_DB") or default)
        published = source.with_name(f"{source.stem}_readonly.duckdb")
        if published.exists():
            source = published
        if not source.exists():
            raise FileNotFoundError(f"no warehouse at {source}; run `make all` first")
        self._tmp = tempfile.TemporaryDirectory(prefix="cartocash-query-")
        work = Path(self._tmp.name)
        # DuckDB names the catalog after the file, and the models refer to it by that name.
        self.db = work / f"{source.stem.removesuffix('_readonly')}.duckdb"
        shutil.copyfile(source, self.db)
        # mf reads the compiled manifest from the project folder, so use a private copy of the
        # project: another build (tests, a different database) cannot change what we query.
        self.project = work / "dbt"
        shutil.copytree(ROOT / "dbt", self.project,
                        ignore=shutil.ignore_patterns("target", "logs", ".user.yml"))
        self.env = {**os.environ, "CARTOCASH_DB": str(self.db), "DBT_PROFILES_DIR": "."}
        self.env.pop("DBT_TARGET_PATH", None)
        self._run("dbt", "parse")
        with duckdb.connect(str(self.db), read_only=True) as con:
            self.countries = {r[0] for r in
                              con.execute("select country_name from marts.dim_country").fetchall()}

    def _run(self, tool: str, *args: str) -> None:
        done = subprocess.run([str(Path(sys.executable).parent / tool), *args], cwd=self.project,
                              env=self.env, capture_output=True, text=True, timeout=120)
        if done.returncode != 0:
            raise RuntimeError(f"{tool} failed: {(done.stdout + done.stderr)[-1500:]}")

    def run(self, spec: QuerySpec) -> list[dict]:
        dims = spec.dimensions()
        group = [f"metric_time__{g}" if g in TIME else dims[g] for g in spec.group_by]
        where = []
        if spec.country is not None:
            if spec.country not in self.countries:
                raise InvalidQuery(f"unknown country: {spec.country}")
            key = dims.get("country") or dims["acquisition_country"]
            value = spec.country.replace("'", "''")
            where.append(f"{{{{ Dimension('{key}') }}}} = '{value}'")
        if spec.months_since_first is not None:
            where.append("{{ Dimension('cohort_cell__months_since_first') }} = "
                         f"{int(spec.months_since_first)}")
        out = Path(self._tmp.name) / f"result_{os.urandom(6).hex()}.csv"
        args = ["query", "--metrics", ",".join(spec.metrics), "--csv", str(out)]
        if group:
            args += ["--group-by", ",".join(group)]
        if spec.start:
            args += ["--start-time", spec.start.isoformat()]
        if spec.end:
            args += ["--end-time", spec.end.isoformat()]
        for clause in where:
            args += ["--where", clause]
        if spec.order:
            args += ["--order", ("-" if spec.order == "desc" else "") + spec.metrics[0]]
        elif group:
            args += ["--order", ",".join(group)]
        args += ["--limit", str(spec.limit or MAX_ROWS)]
        with self._lock:
            self._run("mf", *args)
        if not out.exists():
            return []
        names = {v: k for k, v in dims.items()} | {f"metric_time__{t}": t for t in TIME}
        with out.open() as fh:
            rows = [{names.get(k, k): _value(v) for k, v in row.items()}
                    for row in csv.DictReader(fh)]
        out.unlink()
        return rows


def _value(text: str):
    if text == "":
        return None
    try:
        return int(text)
    except ValueError:
        pass
    try:
        return float(text)
    except ValueError:
        return text.removesuffix(" 00:00:00")
