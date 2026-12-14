"""Download the Producer Price Index for Roasted Coffee from FRED.

Source: https://fred.stlouisfed.org/series/WPU02630104
Series: WPU02630104 (monthly, not seasonally adjusted)
"""

import csv
from pathlib import Path

import requests

FRED_URL = "https://fred.stlouisfed.org/graph/fredgraph.csv?id=WPU02630104"
EARLIEST_DATE = "2024-01-01"

data_dir = Path(__file__).resolve().parent / "data"
data_dir.mkdir(parents=True, exist_ok=True)
output_path = data_dir / "coffee_ppi.csv"

# Download the full series as CSV text
response = requests.get(FRED_URL, timeout=30)
response.raise_for_status()

# FRED returns two columns: observation_date and the series id (WPU02630104)
lines = response.text.splitlines()
reader = csv.DictReader(lines)

kept_rows = []
skipped_missing = 0
skipped_too_old = 0

for row in reader:
    observation_date = row["observation_date"]
    value = row["WPU02630104"]

    # FRED marks a missing observation with a single "."
    if value == ".":
        skipped_missing += 1
        continue

    if observation_date < EARLIEST_DATE:
        skipped_too_old += 1
        continue

    kept_rows.append({
        "observation_date": observation_date,
        "coffee_ppi": value
    })

with output_path.open("w", newline="", encoding="utf-8") as f:
    writer = csv.DictWriter(f, fieldnames=["observation_date", "coffee_ppi"])
    writer.writeheader()
    writer.writerows(kept_rows)

print(f"Saved {len(kept_rows)} rows to {output_path}")
print(f"Skipped {skipped_too_old} rows before {EARLIEST_DATE}")
print(f"Skipped {skipped_missing} rows with missing values")
