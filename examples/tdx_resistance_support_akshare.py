#!/usr/bin/env python3
"""Run a TDX resistance/support formula on real A-share data from AkShare.

Usage examples:
    python examples/tdx_resistance_support_akshare.py --symbol 000001
    python examples/tdx_resistance_support_akshare.py --symbol 600519 --start-date 20200101 --adjust qfq

Install the optional data dependency first:
    python -m pip install akshare pandas
"""

from __future__ import annotations

import argparse
import math
import sys
from datetime import date, timedelta
from pathlib import Path
from typing import Dict, Iterable, List, Optional

# Allow running directly from a source checkout: python examples/tdx_resistance_support_akshare.py
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from formula_python import FormulaEngine, FormulaResult, MarketData

FORMULA = """
阻力1:MA(REF(HHV(H,20),1),3),COLORRED;
阻力2:=MA(REF(HHV(H,15*20),1),3),COLORCYAN;
支撑1:MA(REF(LLV(L,20),1),3),COLORGREEN;
支撑2:=MA(REF(LLV(L,15*20),1),3),COLORBLUE;
现价:C, COLORBLACK;
最高:H;
最低:L;
DRAWTEXT(CROSS(阻力1,H),C,'S');
DRAWTEXT(CROSS(L,支撑1),C,'B');
""".strip()


def default_start_date(days: int = 900) -> str:
    """Return a default start date far enough back for the 300-bar formula window."""

    return (date.today() - timedelta(days=days)).strftime("%Y%m%d")


def default_end_date() -> str:
    return date.today().strftime("%Y%m%d")


def fetch_stock_history(symbol: str, start_date: str, end_date: str, adjust: str):
    """Fetch A-share daily history with AkShare's stock_zh_a_hist API."""

    try:
        import akshare as ak  # type: ignore[import-not-found]
    except ImportError as exc:  # pragma: no cover - depends on optional dependency
        raise SystemExit(
            "AkShare is required for this example. Install it with: "
            "python -m pip install akshare pandas"
        ) from exc

    df = ak.stock_zh_a_hist(
        symbol=symbol,
        period="daily",
        start_date=start_date,
        end_date=end_date,
        adjust=adjust,
    )
    if df is None or df.empty:
        raise SystemExit(f"No data returned for symbol={symbol} from {start_date} to {end_date}")
    return df


def dataframe_to_market_data(df) -> List[MarketData]:
    """Convert AkShare's Chinese-column daily history DataFrame to MarketData."""

    required = ["开盘", "收盘", "最高", "最低"]
    missing = [column for column in required if column not in df.columns]
    if missing:
        raise SystemExit(f"AkShare response missing required columns: {missing}; columns={list(df.columns)}")

    volume_column = "成交量" if "成交量" in df.columns else None
    amount_column = "成交额" if "成交额" in df.columns else None

    rows: List[MarketData] = []
    for record in df.to_dict("records"):
        rows.append(
            MarketData(
                open=float(record["开盘"]),
                close=float(record["收盘"]),
                high=float(record["最高"]),
                low=float(record["最低"]),
                volume=float(record[volume_column]) if volume_column else 0.0,
                amount=float(record[amount_column]) if amount_column else 0.0,
            )
        )
    return rows


def outputs_by_name(result: FormulaResult) -> Dict[str, List[float]]:
    return {output.name: output.data for output in result.outputs}


def format_float(value: Optional[float]) -> str:
    if value is None or math.isnan(value):
        return "nan"
    return f"{value:.3f}"


def print_recent_table(df, result: FormulaResult, rows: int) -> None:
    outputs = outputs_by_name(result)
    dates = list(df["日期"] if "日期" in df.columns else range(len(df)))
    start = max(0, len(dates) - rows)

    columns = ["阻力1", "支撑1", "现价", "最高", "最低"]
    print("\nRecent formula outputs:")
    print("date         " + "  ".join(f"{name:>10}" for name in columns))
    for i in range(start, len(dates)):
        values = "  ".join(f"{format_float(outputs[name][i]):>10}" for name in columns)
        print(f"{str(dates[i]):<12} {values}")


def print_signals(df, result: FormulaResult, limit: int) -> None:
    dates = list(df["日期"] if "日期" in df.columns else range(len(df)))
    signals = []
    for event in result.drawings:
        if event.function != "DRAWTEXT":
            continue
        signals.append((event.bar_index, str(dates[event.bar_index]), event.text, event.values.get("price", math.nan)))

    print("\nRecent B/S signals:")
    if not signals:
        print("(none)")
        return
    for _bar_index, signal_date, text, price in signals[-limit:]:
        print(f"{signal_date:<12} {text:>2} @ {format_float(price)}")


def maybe_write_csv(df, result: FormulaResult, output_csv: Optional[str]) -> None:
    if not output_csv:
        return

    outputs = outputs_by_name(result)
    export = df.copy()
    for name, values in outputs.items():
        export[name] = values
    export_path = Path(output_csv)
    export_path.parent.mkdir(parents=True, exist_ok=True)
    export.to_csv(export_path, index=False, encoding="utf-8-sig")
    print(f"\nWrote CSV: {export_path}")


def parse_args(argv: Optional[Iterable[str]] = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run TDX resistance/support formula with real AkShare A-share data.")
    parser.add_argument("--symbol", default="000001", help="A-share code, e.g. 000001, 600519, 300750")
    parser.add_argument("--start-date", default=default_start_date(), help="YYYYMMDD; default is about 900 days ago")
    parser.add_argument("--end-date", default=default_end_date(), help="YYYYMMDD; default is today")
    parser.add_argument("--adjust", default="qfq", choices=["", "qfq", "hfq"], help="AkShare adjustment: ''/qfq/hfq")
    parser.add_argument("--rows", type=int, default=10, help="Number of recent output rows to print")
    parser.add_argument("--signals", type=int, default=20, help="Number of recent B/S signals to print")
    parser.add_argument("--csv", help="Optional path to write data plus formula output columns")
    return parser.parse_args(argv)


def main(argv: Optional[Iterable[str]] = None) -> None:
    args = parse_args(argv)
    df = fetch_stock_history(args.symbol, args.start_date, args.end_date, args.adjust)
    market_data = dataframe_to_market_data(df)

    result = FormulaEngine().run(FORMULA, market_data)

    print(f"symbol={args.symbol} rows={len(market_data)} start={args.start_date} end={args.end_date} adjust={args.adjust!r}")
    print_recent_table(df, result, args.rows)
    print_signals(df, result, args.signals)
    maybe_write_csv(df, result, args.csv)


if __name__ == "__main__":
    main()
