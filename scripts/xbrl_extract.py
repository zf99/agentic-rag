"""SEC companyfacts snapshots for v2 and the compact extracts that are kept in git.

The raw companyfacts JSON is 6-10 MB per company and is rebuild-only
(data/v2/xbrl_raw/, git-ignored). The database needs a few dozen us-gaap
concepts, so each snapshot is reduced to data/v2/xbrl_extract/<TICKER>_facts.json:

- only the concepts in CONCEPTS;
- only facts reported on form 10-K that are annual: a duration of 350-380 days,
  or a balance-sheet instant with fp == "FY" (the two filters of
  scripts/build_sqlite.py);
- every such fact, not just the one the builder picks, so restatements between
  filings stay visible (keys: start, end, val, fy, fp, form, filed, accn).

scripts/build_sqlite_v2.py reads the extracts only, so the database builds
without network access.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

from sec_http import PoliteSession, get_checked, utc_now

COMPANYFACTS_URL = "https://data.sec.gov/api/xbrl/companyfacts/CIK{cik}.json"
CIKS = {"AAPL": "0000320193", "MSFT": "0000789019", "GOOGL": "0001652044"}
TAXONOMY = "us-gaap"

# Concepts the v2 database reads. The first two groups are the concept lists of
# scripts/build_sqlite.py (v1); the others are new in v2.
CONCEPTS = {
    "income statement (v1 lists)": [
        "RevenueFromContractWithCustomerExcludingAssessedTax", "Revenues", "SalesRevenueNet",
        "CostOfGoodsAndServicesSold", "CostOfRevenue",
        "CostOfGoodsAndServiceExcludingDepreciationDepletionAndAmortization",
        "GrossProfit", "OperatingIncomeLoss", "NetIncomeLoss",
        "EarningsPerShareBasic", "EarningsPerShareDiluted",
        "ResearchAndDevelopmentExpense", "OperatingExpenses", "CostsAndExpenses",
    ],
    "balance sheet (v1 lists)": [
        "Assets", "Liabilities", "StockholdersEquity",
        "CashAndCashEquivalentsAtCarryingValue", "CashCashEquivalentsAndShortTermInvestments",
        "LongTermDebt", "LongTermDebtNoncurrent", "ShortTermBorrowings", "CommercialPaper",
        "AccountsReceivableNetCurrent", "AssetsCurrent", "LiabilitiesCurrent",
    ],
    "components of derived values": [
        "LongTermDebtCurrent",                                                # Apple total term debt before FY2022
        "SellingAndMarketingExpense", "GeneralAndAdministrativeExpense",      # Microsoft operating expenses before FY2023
        "LongTermDebtAndCapitalLeaseObligationsIncludingCurrentMaturities",   # Alphabet notes before FY2023
        "FinanceLeaseLiability",
    ],
    "cash flow statement": [
        "NetCashProvidedByUsedInOperatingActivities",
        "PaymentsToAcquirePropertyPlantAndEquipment",
        "DepreciationDepletionAndAmortization", "Depreciation",
        "PaymentsForRepurchaseOfCommonStock",
        "PaymentsOfDividends", "PaymentsOfDividendsCommonStock",
    ],
}
FACT_KEYS = ("start", "end", "val", "fy", "fp", "form", "filed", "accn")


def all_concepts() -> list[str]:
    return [concept for group in CONCEPTS.values() for concept in group]


def raw_paths(raw_dir: Path, ticker: str) -> tuple[Path, Path]:
    """(companyfacts JSON, download record) for one company."""
    return raw_dir / f"{ticker}_companyfacts.json", raw_dir / f"{ticker}_companyfacts.download.json"


def extract_path(extract_dir: Path, ticker: str) -> Path:
    return extract_dir / f"{ticker}_facts.json"


def download_companyfacts(raw_dir: Path, session: PoliteSession) -> None:
    """Save each company's companyfacts JSON and a record of its URL, download time and hash.

    When the SEC returns the same bytes as the snapshot already on disk, the
    snapshot and its record are left as they are, so a repeated run changes
    nothing downstream.
    """
    raw_dir.mkdir(parents=True, exist_ok=True)
    for ticker, cik in CIKS.items():
        url = COMPANYFACTS_URL.format(cik=cik)
        print(f"Downloading {ticker} companyfacts from {url}")
        response = get_checked(session, url)
        digest = hashlib.sha256(response.content).hexdigest()
        facts_path, record_path = raw_paths(raw_dir, ticker)
        if facts_path.is_file() and record_path.is_file():
            previous = json.loads(record_path.read_text(encoding="utf-8"))
            if previous.get("response_sha256") == digest:
                print(f"  unchanged since the snapshot of {previous['downloaded_at']}")
                continue
        with facts_path.open("w") as file:
            json.dump(response.json(), file, indent=2)      # same layout as scripts/download_xbrl.py
        record = {
            "source_url": url,
            "downloaded_at": utc_now(),
            "response_bytes": len(response.content),
            "response_sha256": digest,
        }
        record_path.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")


def is_annual_fact(fact: dict) -> bool:
    """A 10-K fact for a full fiscal year (350-380 days) or a fiscal-year-end instant."""
    if fact.get("form") != "10-K" or fact.get("val") is None or not fact.get("end"):
        return False
    if "start" in fact:
        try:
            days = (datetime.strptime(fact["end"], "%Y-%m-%d") - datetime.strptime(fact["start"], "%Y-%m-%d")).days
        except ValueError:
            return False
        return 350 <= days <= 380
    return fact.get("fp") == "FY"


def build_extract(raw_dir: Path, ticker: str) -> dict:
    """Reduce one company's companyfacts snapshot to the concepts and facts the database uses."""
    facts_path, record_path = raw_paths(raw_dir, ticker)
    snapshot = json.loads(facts_path.read_text(encoding="utf-8"))
    record = json.loads(record_path.read_text(encoding="utf-8"))
    taxonomy = snapshot["facts"][TAXONOMY]
    concepts: dict[str, dict] = {}
    absent: list[str] = []
    for concept in all_concepts():
        units: dict[str, list[dict]] = {}
        for unit, facts in taxonomy.get(concept, {}).get("units", {}).items():
            kept = [{key: fact[key] for key in FACT_KEYS if key in fact} for fact in facts if is_annual_fact(fact)]
            kept.sort(key=lambda fact: (fact["end"], fact.get("start", ""), fact["filed"], fact["accn"]))
            if kept:
                units[unit] = kept
        if units:
            concepts[concept] = {"label": taxonomy[concept].get("label"), "units": units}
        else:
            absent.append(concept)
    return {
        "ticker": ticker,
        "cik": CIKS[ticker],
        "entity_name": snapshot.get("entityName"),
        "source_url": record["source_url"],
        "downloaded_at": record["downloaded_at"],
        "response_sha256": record["response_sha256"],
        "taxonomy": TAXONOMY,
        "filter": "form 10-K; a duration of 350-380 days, or an instant with fp == 'FY'",
        "concepts_without_annual_10k_facts": absent,
        "concepts": concepts,
    }


def dump_extract(extract: dict) -> str:
    """JSON with one fact per line, so the tracked file stays small and diffs stay readable."""
    head = {key: value for key, value in extract.items() if key != "concepts"}
    lines = [json.dumps(head, indent=1)[:-2] + ","]         # reopen the object to append "concepts"
    lines.append(' "concepts": {')
    concept_blocks = []
    for concept, body in extract["concepts"].items():
        block = [f'  {json.dumps(concept)}: {{', f'   "label": {json.dumps(body["label"])},', '   "units": {']
        unit_blocks = []
        for unit, facts in body["units"].items():
            fact_lines = ",\n".join("     " + json.dumps(fact) for fact in facts)
            unit_blocks.append(f'    {json.dumps(unit)}: [\n{fact_lines}\n    ]')
        block.append(",\n".join(unit_blocks))
        block.append("   }")
        block.append("  }")
        concept_blocks.append("\n".join(block))
    lines.append(",\n".join(concept_blocks))
    lines.append(" }")
    lines.append("}")
    return "\n".join(lines) + "\n"


def write_extracts(raw_dir: Path, extract_dir: Path) -> list[Path]:
    """Write <TICKER>_facts.json for every company from the snapshots in raw_dir."""
    extract_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for ticker in CIKS:
        text = dump_extract(build_extract(raw_dir, ticker))
        json.loads(text)                                     # the hand-laid layout must stay valid JSON
        path = extract_path(extract_dir, ticker)
        if path.is_file() and path.read_text(encoding="utf-8") == text:
            print(f"{path} is up to date")
        else:
            path.write_text(text, encoding="utf-8")
            print(f"Wrote {path} ({len(text):,} bytes)")
        written.append(path)
    return written


def load_extract(extract_dir: Path, ticker: str) -> dict:
    path = extract_path(extract_dir, ticker)
    if not path.is_file():
        raise FileNotFoundError(f"{path} is missing: run scripts/prepare_data_v2.py to download and extract it")
    return json.loads(path.read_text(encoding="utf-8"))


def raw_snapshots_present(raw_dir: Path) -> bool:
    return all(path.is_file() for ticker in CIKS for path in raw_paths(raw_dir, ticker))


def main() -> None:
    parser = argparse.ArgumentParser(description="Download SEC companyfacts and write the compact v2 extracts")
    parser.add_argument("--raw-dir", default="data/v2/xbrl_raw", help="Directory for the full companyfacts JSON")
    parser.add_argument("--extract-dir", default="data/v2/xbrl_extract", help="Directory for the tracked extracts")
    parser.add_argument("--skip-download", action="store_true", help="Reuse the snapshots already in --raw-dir")
    args = parser.parse_args()

    raw_dir = Path(args.raw_dir)
    if not args.skip_download:
        with PoliteSession() as session:
            download_companyfacts(raw_dir, session)
    write_extracts(raw_dir, Path(args.extract_dir))


if __name__ == "__main__":
    main()
