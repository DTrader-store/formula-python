# Formula Python

`formula-python` 是一个用 Python 实现的通达信（TDX）公式解析器和执行引擎，参考同目录 `formula-go` 的词法、语法、执行器和内置函数设计。

## 当前状态

项目当前已支持：

- 词法分析：Token 类型、源码行列号、中文标识符、字符串、外部引用字面量
- 语法分析：递归下降解析为 dataclass AST
- 公式执行：基于 OHLCV 行情数据运行公式
- 内置函数：已注册 **85 个**，与当前 `formula-go` 注册表对齐
- 通达信兼容语法：
  - `:=` 变量声明
  - `:` 输出声明
  - 函数调用
  - 算术 / 比较 / 逻辑表达式
  - 中文变量名
  - 单引号字符串
  - 双引号外部引用字面量
  - 常见画线样式后缀
- 绘图事件：以结构化事件形式输出 `DRAWTEXT`、`DRAWICON`、`STICKLINE`、`DRAWLINE` 等函数结果

## 安装与运行

本项目可用 `uv` 管理环境。

安装示例依赖：

```bash
uv sync --extra examples
```

运行测试：

```bash
uv run python -m unittest discover -s tests
```

如果只想临时运行 AkShare 示例，也可以：

```bash
uv run --with akshare --with pandas \
  python examples/tdx_resistance_support_akshare.py --symbol 000001
```

## 快速开始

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

## 支持的语法

- 变量声明：`MA5 := MA(CLOSE, 5)`
- 输出声明：`DIF: EMA(CLOSE, 12), COLORWHITE, LINETHICK2`
- 算术运算：`+`, `-`, `*`, `/`
- 比较运算：`>`, `<`, `>=`, `<=`, `=`, `==`, `<>`, `!=`
- 逻辑运算：`AND`, `OR`
- 函数调用：`MA(CLOSE, 5)`, `IF(CLOSE > OPEN, 1, 0)`, `COUNT()`
- 括号和一元负号：`(a + b) * -c`
- 中文标识符：`阻力1 := MA(HIGH, 15)`
- 字符串字面量：`'UP'`
- 外部引用字面量：`"MACD.DIF#WEEK"`，执行环境中必须存在同名变量
- 样式后缀：`COLOR*`, `LINETHICK*`, `DOTLINE`, `STICK`, `COLORSTICK`, `VOLSTICK`, `NODRAW`

## 内置函数

当前注册表通过 `FunctionRegistry().names()` 暴露 **85 个**内置函数：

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

## 行情数据字段

使用 `MarketData(open, close, high, low, volume, amount=0.0)` 初始化行情。

执行环境会自动提供以下变量：

- `OPEN`, `O`：开盘价
- `CLOSE`, `C`：收盘价
- `HIGH`, `H`：最高价
- `LOW`, `L`：最低价
- `VOLUME`, `VOL`, `V`：成交量
- `AMOUNT`, `AMO`：成交额

## AkShare 真实行情示例

项目内置了一个使用 AkShare 拉取 A 股真实日线数据的示例：

```bash
uv sync --extra examples
uv run python examples/tdx_resistance_support_akshare.py --symbol 000001
```

指定任意股票和日期：

```bash
uv run python examples/tdx_resistance_support_akshare.py \
  --symbol 600519 \
  --start-date 20200101 \
  --adjust qfq
```

导出 CSV：

```bash
uv run python examples/tdx_resistance_support_akshare.py \
  --symbol 300750 \
  --start-date 20200101 \
  --adjust qfq \
  --csv out/300750_levels.csv
```

示例会运行以下阻力 / 支撑公式，并打印最近的 `阻力1`、`支撑1`、`现价`、`最高`、`最低` 以及最近的 `B` / `S` 信号：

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

## 开发验证

```bash
uv run python -m unittest discover -s tests
uv run python -m compileall examples formula_python tests
```

Python 3.9 语法兼容检查：

```bash
uv run python - <<'PY'
import ast
from pathlib import Path

for path in [*Path('formula_python').glob('*.py'), *Path('tests').glob('*.py'), *Path('examples').glob('*.py')]:
    ast.parse(path.read_text(), filename=str(path), feature_version=(3, 9))
    print(f'PASS {path}')
PY
```

## 当前边界

- 目标是对齐 `formula-go` 当前的核心解析和执行能力，不直接负责图表渲染。
- 绘图类函数返回结构化 `DrawingEvent`，调用方可按自己的图表库适配。
- AkShare 示例依赖网络和 AkShare 数据源可用性。
- 外部引用字面量目前只会在执行环境已有同名变量时解析。
