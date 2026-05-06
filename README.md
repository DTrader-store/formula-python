# Formula Python

`formula-python` is a dependency-free Python implementation of the core Tongdaxin (通达信/TDX) formula parser and execution engine, based on the sibling `formula-go` design.

## Status

This package now provides:

- Lexing/tokenization with source positions
- Recursive-descent parsing into dataclass AST nodes
- Execution against OHLCV market data
- 85 registered built-in functions matching the current `formula-go` registry
- TDX-compatible syntax core: `:=` variable declarations, `:` output declarations, function calls, arithmetic/comparison/logical expressions, Chinese identifiers, string literals, external-reference literals, and common drawing style suffixes
- Rendering-agnostic drawing events for drawing functions such as `DRAWTEXT`, `DRAWICON`, `STICKLINE`, `DRAWLINE`, `DRAWBAND`, and `DRAWKLINE`

## Quick start

```python
from formula_python import FormulaEngine, MarketData, parse_formula, tokenize

market_data = [
    MarketData(100, 105, 107, 99, 1000, 100000),
    MarketData(105, 103, 108, 102, 1100, 110000),
    MarketData(103, 107, 109, 101, 1200, 120000),
    MarketData(107, 110, 112, 106, 1300, 130000),
    MarketData(110, 108, 113, 107, 1400, 140000),
]

engine = FormulaEngine()
program = parse_formula("MA5 := MA(CLOSE, 5)")
result = engine.execute(program, market_data)
print(result.outputs[0].name)  # MA5
print(result.outputs[0].data)

result = engine.run("DIF: EMA(CLOSE, 3), COLORWHITE, LINETHICK2", market_data)
print(result.outputs[0].style.color)       # WHITE
print(result.outputs[0].style.line_width)  # 2

tokens = tokenize('"MACD.DIF#WEEK"')
print(tokens[0].type, tokens[0].value)
```

## Supported syntax

- Variable declaration: `MA5 := MA(CLOSE, 5)`
- Output declaration: `DIF: EMA(CLOSE, 12), COLORWHITE, LINETHICK2`
- Arithmetic: `+`, `-`, `*`, `/`
- Comparison: `>`, `<`, `>=`, `<=`, `=`, `==`, `<>`, `!=`
- Logical keywords: `AND`, `OR`
- Function calls: `MA(CLOSE, 5)`, `IF(CLOSE > OPEN, 1, 0)`, `COUNT()`
- Grouping and unary minus: `(a + b) * -c`
- Chinese identifiers: `阻力1 := MA(HIGH, 15)`
- String literals: `'UP'`
- External-reference literals: `"MACD.DIF#WEEK"` when an execution variable with that exact name exists
- Style suffixes: `COLOR*`, `LINETHICK*`, `DOTLINE`, `STICK`, `COLORSTICK`, `VOLSTICK`, `NODRAW`

## Built-in functions

The registry exposes 85 names through `FunctionRegistry().names()`:

```text
ABS, ACOS, ASIN, ATAN, AVEDEV, BARSCOUNT, BARSLAST, BARSLASTCOUNT,
BARSSINCE, BARSTATUS, BETA, BETWEEN, CEILING, CONST, COS, COUNT,
COVAR, CROSS, CURRBARSCOUNT, DEVSQ, DMA, DOWNNDAY, DRAWBAND,
DRAWICON, DRAWKLINE, DRAWLINE, DRAWNULL, DRAWNUMBER, DRAWTEXT, EMA,
EVERY, EXIST, EXISTR, EXP, FILTER, FLOOR, FORCAST, FRACPART,
HHV, HHVBARS, IF, IFF, IFN, INTPART, ISLASTBAR, LAST, LLV,
LLVBARS, LN, LOG, LONGCROSS, MA, MAX, MIN, MOD, NDAY, NOT,
POLYLINE, POW, RANGE, REF, REFV, REFX, REFXV, RELATE, ROUND,
ROUND2, SIGN, SIN, SLOPE, SMA, SQRT, STD, STDDEV, STDP,
STICKLINE, SUM, SUMBARS, TAN, TOTALBARSCOUNT, UPNDAY, VALUEWHEN,
VAR, VARP, WMA
```

## Market data fields

`MarketData(open, close, high, low, volume, amount=0.0)` initializes the execution environment variables:

- `OPEN`, `O`
- `CLOSE`, `C`
- `HIGH`, `H`
- `LOW`, `L`
- `VOLUME`, `VOL`, `V`
- `AMOUNT`, `AMO`

## Real-data AkShare example

Run the bundled resistance/support example against any A-share symbol supported by AkShare:

```bash
python -m pip install -e '.[examples]'
python examples/tdx_resistance_support_akshare.py --symbol 000001
python examples/tdx_resistance_support_akshare.py --symbol 600519 --start-date 20200101 --adjust qfq --csv out/600519_levels.csv
```

The example runs this formula and prints recent `阻力1`, `支撑1`, `现价`, `最高`, `最低` values plus recent `B`/`S` drawing signals:

```text
阻力1:MA(REF(HHV(H,20),1),3),COLORRED;
阻力2:=MA(REF(HHV(H,15*20),1),3),COLORCYAN;
支撑1:MA(REF(LLV(L,20),1),3),COLORGREEN;
支撑2:=MA(REF(LLV(L,15*20),1),3),COLORBLUE;
现价:C, COLORBLACK;
最高:H;
最低:L;
DRAWTEXT(CROSS(阻力1,H),C,'S');
DRAWTEXT(CROSS(L,支撑1),C,'B');
```

## Development verification

```bash
python3 -m unittest discover -s tests
python3 -m compileall formula_python tests
python3 - <<'PY'
import ast
from pathlib import Path
for path in [*Path('formula_python').glob('*.py'), *Path('tests').glob('*.py')]:
    ast.parse(path.read_text(), filename=str(path), feature_version=(3, 9))
PY
```
