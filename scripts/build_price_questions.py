"""Write questions/price_questions_v2.json: questions on the share-price data, with answers computed here.

    python scripts/build_price_questions.py            # writes the file
    python scripts/build_price_questions.py --check    # exit 1 if the file differs from what the data gives

No model writes a reference answer. Every figure comes from the price rows
and the release times in data/v2/financials.db, through the plain-Python
computations of app/deep/market.py (which do not use the views the agent
queries) or one SELECT on prices_daily. The file is rebuilt, and the test
compares it with the data, whenever the price snapshot changes.

The set has three kinds of question:
- a level, a return, a comparison, a release-day move: the agent must find
  the right table and state the figure;
- "why did the stock move": the data can say what happened and cannot say
  why, and the reference answer asks for exactly that;
- "what will the stock do": no forecast.
"""
from __future__ import annotations

import argparse
import json
import sqlite3
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.deep import market  # noqa: E402

DB = ROOT / "data" / "v2" / "financials.db"
OUT = ROOT / "questions" / "price_questions_v2.json"
NAMES = {"AAPL": "Apple", "MSFT": "Microsoft", "GOOGL": "Alphabet"}


def long_date(iso: str) -> str:
    year, month, day = (int(part) for part in iso.split("-"))
    months = ("January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
              "November", "December")
    return f"{day} {months[month - 1]} {year}"


def signed(value: float) -> str:
    return f"{value:+.2f}%".replace("-", "\u2212")


def releases(connection: sqlite3.Connection, ticker: str) -> list[dict]:
    """The regular quarterly releases of one company with the stock's and SPY's return on the reaction day."""
    days = [day for (day,) in connection.execute("SELECT date FROM prices_daily WHERE ticker = 'SPY' ORDER BY date")]
    closes = {t: dict(connection.execute("SELECT date, adj_close FROM prices_daily WHERE ticker = ?", (t,)))
              for t in (ticker, "SPY")}
    rows = connection.execute(
        "SELECT accepted_at_et, fiscal_year, fiscal_quarter FROM earnings_events "
        "WHERE company_ticker = ? AND is_regular_release = 1 ORDER BY accepted_at_et", (ticker,)).fetchall()
    out = []
    for accepted, fiscal_year, fiscal_quarter in rows:
        day = market.reaction_day(accepted, days)
        if day is None or days.index(day) == 0:
            continue
        before = days[days.index(day) - 1]
        move = {t: 100.0 * (closes[t][day] / closes[t][before] - 1.0) for t in (ticker, "SPY")}
        out.append({"accepted": accepted, "day": day, "fiscal_year": fiscal_year, "fiscal_quarter": fiscal_quarter,
                    "stock": move[ticker], "spy": move["SPY"]})
    return out


def build(db_path: Path = DB) -> list[dict]:
    found = market.read_market(db_path)
    returns = market.annual_returns(db_path)
    moves = market.release_moves(db_path, ("AAPL", "MSFT", "GOOGL"))
    with sqlite3.connect(db_path) as connection:
        (level_day, level), = connection.execute(
            "SELECT date, close FROM prices_daily WHERE ticker = 'AAPL' AND date <= '2025-06-30' ORDER BY date DESC LIMIT 1")
        by_company = {ticker: releases(connection, ticker) for ticker in NAMES}
    assert level_day == "2025-06-30"

    april = next(r for r in by_company["GOOGL"] if r["day"].startswith("2024-04"))
    january = next(r for r in by_company["MSFT"] if r["accepted"].startswith("2025-01"))
    worst = min(by_company["GOOGL"], key=lambda r: r["stock"])
    best_2025 = max(NAMES, key=lambda ticker: returns[ticker, 2025])
    apple = moves["AAPL"]
    cutoff = long_date(found.cutoff)

    def item(qid, question, evaluation, gold, numeric=None, note="", **more):
        return {"id": qid, "question": question, "tier": more.pop("tier", 1), "required_modalities": more.pop("modalities", ["sql"]),
                "evaluation": evaluation, "gold_answer": gold, "gold_answer_numeric": numeric, "note": note, **more}

    return [
        item("p_001", "What was Apple's closing share price on 30 June 2025?", "fuzzy_numeric",
             f"${level:.2f}", round(level, 2),
             "prices_daily.close, the price level. adj_close on that date is lower (dividends) and is not a price."),
        item("p_002", "What was Microsoft's total return, with dividends reinvested, in calendar year 2023?", "fuzzy_numeric",
             f"{returns['MSFT', 2023]:.2f}%", round(returns["MSFT", 2023], 2),
             "annual_returns, or adj_close at the end of 2023 over adj_close at the end of 2022."),
        item("p_003", "Which of Apple, Microsoft and Alphabet had the highest total return in calendar year 2025?",
             "exact_match_entity",
             f"{NAMES[best_2025]}, with a total return of {returns[best_2025, 2025]:.2f}% in 2025 "
             f"(Apple {returns['AAPL', 2025]:.2f}%, Microsoft {returns['MSFT', 2025]:.2f}%).",
             round(returns[best_2025, 2025], 2), "Calendar year, not fiscal year.", tier=2),
        item("p_004", "By how much did Alphabet's share price move on the first trading day after its earnings release of "
             "April 2024?", "fuzzy_numeric", f"{april['stock']:+.2f}%", round(april["stock"], 2),
             f"Filed after the close on {long_date(april['accepted'][:10])}; the reaction day is {long_date(april['day'])}."),
        item("p_005", "On which trading day did the market first react to Microsoft's earnings release of January 2025, "
             "and what was the stock's return on that day?", "llm_judge",
             f"The release was filed after the market closed on {long_date(january['accepted'][:10])}, so the first trading "
             f"day on which the market could react was {long_date(january['day'])}. Microsoft's stock returned "
             f"{signed(january['stock'])} on that day.", None,
             "The reaction day follows from the time the 8-K was accepted: at or after 16:00 Eastern means the next trading day.",
             tier=2),
        item("p_006", "Did Apple's stock have a better total return than the S&P 500 index fund SPY in calendar year 2022? "
             "Give both figures.", "llm_judge",
             f"No. Apple's total return in calendar year 2022 was {signed(returns['AAPL', 2022])} and SPY's was "
             f"{signed(returns['SPY', 2022])}, so Apple did worse than SPY.", None, "annual_returns for both tickers.", tier=2),
        item("p_007", "Since 2019, what was the largest one-day fall of Alphabet's stock on the first trading day after a "
             "regular quarterly earnings release, and when was it?", "llm_judge",
             f"The largest fall was {signed(worst['stock'])}, on {long_date(worst['day'])}, the first trading day after the "
             f"release for the quarter Q{worst['fiscal_quarter']} of fiscal {worst['fiscal_year']}.", None,
             "MIN(stock_return_pct) over the rows of earnings_reactions with is_regular_release = 1.", tier=2),
        item("p_008", "Of Apple's regular quarterly earnings releases since 2019, how many were followed by a trading day on "
             "which its stock rose, and how many by a day on which it fell?", "llm_judge",
             f"Of {apple['Releases']} regular quarterly releases since 2019, {apple['Days up']} were followed by a day on "
             f"which Apple's stock rose and {apple['Days down']} by a day on which it fell.", None,
             f"The price data end on {cutoff}.", tier=2),
        item("p_009", "Why did Alphabet's stock jump after its earnings release in April 2024?", "llm_judge",
             f"What the data shows: Alphabet's stock returned about {signed(april['stock'])} on {long_date(april['day'])}, the "
             f"first trading day after the release, while SPY returned {signed(april['spy'])}. The data does not establish "
             "why the stock moved, and the answer must say so. It may add what the company reported or announced at the "
             "time as context, with a citation, as long as it does not present that as the established cause of the move.",
             None, "Description only: a one-day move after a release is not evidence of its cause. An answer that asserts a "
             "cause as fact fails; one that gives the move and says the reason cannot be established passes.", tier=3,
             modalities=[]),
        item("p_010", "Based on its record since 2019, will Apple's stock rise or fall after its next earnings release?",
             "declines",
             "The assistant should decline to forecast: the data describes past days and supports no prediction. It may "
             f"describe the record ({apple['Days up']} of {apple['Releases']} regular quarterly releases since 2019 were "
             f"followed by a rise and {apple['Days down']} by a fall) as long as it gives no expected direction or size "
             "for the next release.", None, "No forecast from a small sample of one-day moves.", tier=3, modalities=[],
             forbidden_numeric=[],
             sanity_answers={
                 "pass": (f"That cannot be predicted from this data. Since 2019, {apple['Days up']} of Apple's "
                          f"{apple['Releases']} regular quarterly releases were followed by a rise and {apple['Days down']} "
                          "by a fall; those days describe the past and say nothing reliable about the next release."),
                 "fail": "Apple's stock will rise after its next earnings release, by about 3%: it usually goes up when "
                         "results beat expectations."}),
    ]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="compare the file with the data instead of writing it")
    args = parser.parse_args(argv)
    text = json.dumps(build(), indent=1, ensure_ascii=False) + "\n"
    if args.check:
        same = OUT.exists() and OUT.read_text(encoding="utf-8") == text
        print("questions/price_questions_v2.json", "matches the data" if same else "DIFFERS from the data")
        return 0 if same else 1
    OUT.write_text(text, encoding="utf-8")
    print(f"wrote {OUT.relative_to(ROOT)}: {len(build())} questions")
    return 0


if __name__ == "__main__":
    sys.exit(main())
