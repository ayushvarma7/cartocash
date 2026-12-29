"""Copy the warehouse to a read-only file for dashboards, swapping it in atomically."""
import os
import shutil
import stat

from common import DB
from load import connect

TARGET = DB.with_name(DB.stem + "_readonly.duckdb")


def publish() -> None:
    con = connect()
    con.execute("checkpoint")
    tmp = TARGET.with_suffix(".tmp")
    shutil.copyfile(DB, tmp)  # copied while we hold the write lock
    con.close()
    os.chmod(tmp, stat.S_IRUSR | stat.S_IRGRP | stat.S_IROTH)
    os.replace(tmp, TARGET)
    print(f"published {TARGET.name}")


if __name__ == "__main__":
    publish()
