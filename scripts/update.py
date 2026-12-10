#!/usr/bin/env python3
"""
Fetch latest Global Carbon Project fossil CO2 data and update data/global.csv and data/fuel-breakdown.csv.

Source: Global Carbon Budget (Zenodo)
  Andrew, R. M., & Peters, G. P. The Global Carbon Project's fossil CO2
  emissions dataset. Zenodo concept: https://doi.org/10.5281/zenodo.5569234

Units:
  data/global.csv   — million metric tonnes of Carbon (MtC)
  fuel-breakdown.csv — million metric tonnes of CO2 (MtCO2)
"""

import argparse
import csv
import hashlib
import json
import math
import re
from datetime import date
import io
import sys
import urllib.request
from pathlib import Path

# Stable concept record resolves the newest published release; never guess a yearly filename
GCP_RECORD_URL = "https://zenodo.org/api/records/5569234"

# CO2 → C conversion factor (12/44)
CO2_TO_C = 12 / 44

REPO_ROOT = Path(__file__).parent.parent
GLOBAL_CSV = REPO_ROOT / "data" / "global.csv"
FUEL_BREAKDOWN_CSV = REPO_ROOT / "data" / "fuel-breakdown.csv"

# Fuel columns in GCP → display names used in fuel-breakdown.csv
FUEL_COLS = {
    "Coal":    "Solid Fuel",
    "Oil":     "Liquid Fuel",
    "Gas":     "Gas Fuel",
    "Cement":  "Cement",
    "Flaring": "Gas Flaring",
    "Other":   "Other",
}


def resolve_release(record):
    """Select the absolute fossil-CO2 CSV from the primary concept record."""
    if str(record.get("conceptrecid")) != "5569234":
        raise ValueError("Unexpected Zenodo dataset concept")
    metadata = record["metadata"]
    files = [f for f in record["files"] if f["key"].endswith("_MtCO2_flat.csv")]
    if len(files) != 1:
        raise ValueError("Expected exactly one absolute MtCO2 CSV")
    source = files[0]
    checksum = source["checksum"]
    if not checksum.startswith("md5:") or len(checksum) != 36:
        raise ValueError("Unexpected source checksum")
    url = source["links"]["self"]
    if not url.startswith("https://zenodo.org/"):
        raise ValueError("Unexpected download host")
    return {
        "record_id": record["id"], "doi": record["doi"],
        "version": metadata["version"], "published": metadata["publication_date"],
        "license": metadata["license"]["id"], "url": url,
        "file": source["key"], "checksum": checksum,
    }


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "datasets/co2-fossil-global"})
    with urllib.request.urlopen(request, timeout=60) as response:
        return response.read()


def verify_download(raw, release):
    if "md5:" + hashlib.md5(raw).hexdigest() != release["checksum"]:
        raise ValueError("Downloaded source does not match Zenodo checksum")
    return raw.decode("utf-8-sig")


def fetch_gcp():
    release = resolve_release(json.loads(download(GCP_RECORD_URL)))
    print(f"Fetching GCP {release['version']} ({release['doi']})")
    raw = download(release["url"])
    text = verify_download(raw, release)
    release["sha256"] = hashlib.sha256(raw).hexdigest()
    return text, release


def parse_global_rows(raw_csv):
    reader = csv.DictReader(io.StringIO(raw_csv))
    required = {"Country", "Year", "Total", "Coal", "Oil", "Gas", "Cement", "Flaring", "Other", "Per Capita"}
    if not required.issubset(reader.fieldnames or []):
        raise ValueError("Missing expected GCP source columns")
    rows = []
    seen = set()
    for row in reader:
        if row["Country"] != "Global":
            continue
        year = int(row["Year"])
        if year in seen:
            raise ValueError(f"Duplicate Global year {year}")
        seen.add(year)

        def val(col):
            v = row.get(col, "").strip()
            number = float(v) if v else None
            if number is not None and (not math.isfinite(number) or number < 0):
                raise ValueError(f"Invalid {col} for {year}")
            if col == "Total" and number is None:
                raise ValueError(f"Missing Global total for {year}")
            return number

        rows.append({
            "Year":        year,
            "Total_MtCO2": val("Total"),
            "Coal_MtCO2":  val("Coal"),
            "Oil_MtCO2":   val("Oil"),
            "Gas_MtCO2":   val("Gas"),
            "Cement_MtCO2":  val("Cement"),
            "Flaring_MtCO2": val("Flaring"),
            "Other_MtCO2":   val("Other"),
            "PerCapita_tCO2": val("Per Capita"),
        })
    rows.sort(key=lambda r: r["Year"])
    if not rows or [r["Year"] for r in rows] != list(range(1750, rows[-1]["Year"] + 1)):
        raise ValueError("Global source must have complete annual history from 1750")
    if rows[-1]["Year"] > date.today().year:
        raise ValueError("Future Global observation year")
    return rows


def fmt(v, decimals=0):
    """Format number or empty string."""
    if v is None:
        return ""
    if decimals == 0:
        return str(round(v))
    return f"{v:.{decimals}f}".rstrip("0").rstrip(".")


def write_global_csv(rows):
    with open(GLOBAL_CSV, "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["Year", "Total", "Gas Fuel", "Liquid Fuel", "Solid Fuel",
                         "Cement", "Gas Flaring", "Per Capita"])
        for r in rows:
            def c(v):
                return None if v is None else v * CO2_TO_C

            year = r["Year"]
            total    = fmt(c(r["Total_MtCO2"]))
            gas_fuel = fmt(c(r["Gas_MtCO2"]))
            liq_fuel = fmt(c(r["Oil_MtCO2"]))
            sol_fuel = fmt(c(r["Coal_MtCO2"]))
            cement   = fmt(c(r["Cement_MtCO2"]))
            flaring  = fmt(c(r["Flaring_MtCO2"]))
            # Per capita: tCO2/person → tC/person, 2 decimal places
            pc = r["PerCapita_tCO2"]
            per_cap = fmt(pc * CO2_TO_C, 2) if pc is not None else ""
            writer.writerow([year, total, gas_fuel, liq_fuel, sol_fuel, cement, flaring, per_cap])
    print(f"Wrote {GLOBAL_CSV} ({len(rows)} rows, {rows[0]['Year']}–{rows[-1]['Year']})")


def write_fuel_breakdown_csv(rows):
    with open(FUEL_BREAKDOWN_CSV, "w", newline="") as f:
        writer = csv.writer(f, lineterminator="\n")
        writer.writerow(["year", "fuel", "emissions_mt"])
        for r in rows:
            for gcp_col, label in FUEL_COLS.items():
                key = f"{gcp_col}_MtCO2"
                v = r.get(key)
                if v is not None:
                    writer.writerow([r["Year"], label, round(v, 1)])
    print(f"Wrote {FUEL_BREAKDOWN_CSV}")


def global_snapshot(raw_csv):
    """Keep the source's Global rows, unchanged, for offline reproduction."""
    reader = csv.DictReader(io.StringIO(raw_csv))
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=reader.fieldnames, lineterminator="\n")
    writer.writeheader()
    writer.writerows(r for r in reader if r["Country"] == "Global")
    return output.getvalue()


def update_metadata(release, rows):
    path = REPO_ROOT / "datapackage.json"
    package = json.loads(path.read_text())
    package["sources"] = [{
        "name": "Global Carbon Project",
        "path": "https://doi.org/" + release["doi"],
        "title": "The Global Carbon Project's fossil CO2 emissions dataset (" + release["version"] + ")",
    }]
    path.write_text(json.dumps(package, ensure_ascii=False, indent=2) + "\n")
    latest, previous = rows[-1], rows[-2]
    change = (latest["Total_MtCO2"] / previous["Total_MtCO2"] - 1) * 100
    direction = "up" if change >= 0 else "down"
    fact = (f"In {latest['Year']}, global fossil CO2 emissions were about "
            f"{latest['Total_MtCO2'] / 1000:.1f} billion tonnes, {direction} {abs(change):.1f}% "
            f"from {previous['Year']} in GCP’s {release['version']} release. This is fossil CO2, "
            "including cement and other industrial sources; it excludes land-use change and other greenhouse gases.")
    readme = REPO_ROOT / "README.md"
    text, count = re.subn(r"(?s)(## What stands out\n\n).*?(\n\n## Data)", lambda m: m[1]+fact+m[2], readme.read_text())
    if count != 1:
        raise ValueError("Missing README summary section")
    readme.write_text(text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Rebuild only from the checked-in Global snapshot; do not fetch")
    args = parser.parse_args()
    archive = REPO_ROOT / "archive"
    if args.offline:
        raw = (archive / "global-source.csv").read_text()
        release = json.loads((archive / "source.json").read_text())
        if hashlib.sha256(raw.encode()).hexdigest() != release["global_snapshot_sha256"]:
            raise ValueError("Offline Global snapshot fingerprint mismatch")
    else:
        raw, release = fetch_gcp()
    # Parse the complete source before changing any output. An unavailable or
    # malformed source raises an error and leaves published data untouched.
    rows = parse_global_rows(raw)
    snapshot = global_snapshot(raw)
    print(f"Found {len(rows)} Global rows ({rows[0]['Year']}–{rows[-1]['Year']})")
    write_global_csv(rows)
    write_fuel_breakdown_csv(rows)
    if not args.offline:
        archive.mkdir(exist_ok=True)
        (archive / "global-source.csv").write_text(snapshot)
        release["retrieved"] = date.today().isoformat()
        release["global_snapshot_sha256"] = hashlib.sha256(snapshot.encode()).hexdigest()
        (archive / "source.json").write_text(json.dumps(release, indent=2) + "\n")
    update_metadata(release, rows)
    print("Done.")


if __name__ == "__main__":
    main()
