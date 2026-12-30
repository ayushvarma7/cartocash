"""Command line entry point used by the Makefile and the Airflow DAGs."""
import argparse
import sys
import time

from common import RETAIL_LANDING, RETAIL_FILE_COLUMNS, WEB_LANDING, read_manifest
from load import audit, connect, load_retail_month, load_web_day
from validate import ValidationError, retail_row_check, validate_file


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=["init", "land-retail", "land-web", "validate-retail",
                                            "load-retail", "load-web"])
    parser.add_argument("period", nargs="?", help="YYYY-MM for retail, YYYY-MM-DD for web, or all")
    args = parser.parse_args()
    try:
        if args.command == "init":
            connect().close()
        elif args.command == "land-retail":
            entry = read_manifest(RETAIL_LANDING)[args.period]
            assert (RETAIL_LANDING / entry["file"]).exists(), f"{entry['file']} has not landed"
        elif args.command == "land-web":
            read_manifest(WEB_LANDING)["days"][args.period]
        elif args.command == "validate-retail":
            entry = read_manifest(RETAIL_LANDING)[args.period]
            try:
                validate_file(RETAIL_LANDING / entry["file"], RETAIL_FILE_COLUMNS, entry,
                              retail_row_check(args.period))
            except ValidationError as error:
                # a rejected file is a failed load: record it so the health check sees it
                con = connect()
                audit(con, "retail", args.period, entry["file"], "failed", entry["rows"], 0,
                      str(error), time.time())
                con.close()
                raise
        elif args.command == "load-retail":
            months = (sorted(read_manifest(RETAIL_LANDING)) if args.period == "all"
                      else [args.period])
            for month in months:
                print(month, load_retail_month(month))
        else:
            days = (sorted(read_manifest(WEB_LANDING)["days"]) if args.period == "all"
                    else [args.period])
            con = connect()
            total = sum(load_web_day(day, con) for day in days)
            print(f"loaded {len(days)} day(s), {total} rows")
    except ValidationError as error:
        sys.exit(f"VALIDATION FAILED: {error}")


if __name__ == "__main__":
    main()
