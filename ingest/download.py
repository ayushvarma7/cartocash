"""Download UCI Online Retail II (CC BY 4.0, no login). Retailrocket needs a Kaggle login."""
import urllib.request
import zipfile

from common import DATA, RETAIL_XLSX

URL = "https://archive.ics.uci.edu/static/public/502/online+retail+ii.zip"


def main() -> None:
    if RETAIL_XLSX.exists():
        print(f"already present: {RETAIL_XLSX}")
        return
    DATA.mkdir(parents=True, exist_ok=True)
    archive = DATA / "online_retail_ii.zip"
    urllib.request.urlretrieve(URL, archive)
    with zipfile.ZipFile(archive) as handle:
        handle.extract("online_retail_II.xlsx", DATA)
    print(f"downloaded: {RETAIL_XLSX}")


if __name__ == "__main__":
    main()
