"""Split web events into daily landing files. Uses real Retailrocket files when present."""
import argparse
import shutil

import duckdb

from common import DATA, RETAILROCKET, WEB_LANDING, sha256, write_manifest

DAY = "cast(make_timestamp(cast(\"timestamp\" as bigint) * 1000) as date)"


def split_web(source, origin: str, folder=WEB_LANDING) -> dict:
    if folder.exists():
        shutil.rmtree(folder)
    folder.mkdir(parents=True)
    con = duckdb.connect()
    events = source / "events.csv"
    items = sorted(source.glob("item_properties*.csv"))
    if not events.exists() or not items:
        raise SystemExit(f"need events.csv and item_properties*.csv in {source}")
    item_list = ", ".join(f"'{p}'" for p in items)
    con.execute(f"create table e as select *, {DAY} d from read_csv('{events}', header=true, "
                "all_varchar=true)")
    con.execute(f"create table i as select *, {DAY} d from read_csv([{item_list}], header=true, "
                "all_varchar=true) where property in ('categoryid', 'available')")
    manifest = {"data_origin": origin, "days": {}}
    days = [r[0] for r in con.execute("select distinct d from e union select distinct d from i "
                                      "order by 1").fetchall()]
    for day in days:
        entry = {}
        for kind, table, order in (("events", "e", '"timestamp", visitorid, event, itemid'),
                                   ("items", "i", '"timestamp", itemid, property, value')):
            path = folder / f"{kind}_{day}.csv"
            con.execute(f"copy (select * exclude (d) from {table} where d = '{day}' "
                        f"order by {order}) to '{path}' (header, delimiter ',')")
            rows = con.execute(f"select count(*) from {table} where d = '{day}'").fetchone()[0]
            entry[kind] = {"file": path.name, "rows": rows, "sha256": sha256(path)}
        manifest["days"][str(day)] = entry
    write_manifest(folder, manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", choices=["auto", "real", "generated"], default="auto")
    choice = parser.parse_args().source
    real = choice == "real" or (choice == "auto" and (RETAILROCKET / "events.csv").exists())
    source = RETAILROCKET if real else DATA / "web_generated"
    origin = "retailrocket" if real else "generated"
    manifest = split_web(source, origin)
    print(f"wrote {len(manifest['days'])} daily files, data_origin={origin}")


if __name__ == "__main__":
    main()
