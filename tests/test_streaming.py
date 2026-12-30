"""The message contract and the idempotent write, without a broker."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ingest"))

from stream_common import BadMessage, connect, parse, write_batch  # noqa: E402

EVENT = {"timestamp": "1430611799158", "visitorid": "1", "event": "view", "itemid": "2",
         "transactionid": ""}


def test_redelivered_events_are_stored_once(tmp_path):
    con = connect(tmp_path / "s.duckdb")
    rows = [parse(json.dumps(EVENT).encode())]
    write_batch(con, rows)
    write_batch(con, rows + rows)
    assert con.execute("select count(*) from stream_events").fetchone()[0] == 1


@pytest.mark.parametrize("raw", [
    b"not json", b'{"event": "view"}', json.dumps({**EVENT, "event": "refund"}).encode(),
    json.dumps({**EVENT, "visitorid": "abc"}).encode(), b"[1, 2]",
])
def test_bad_messages_are_rejected_not_crashed(raw):
    with pytest.raises(BadMessage):
        parse(raw)
