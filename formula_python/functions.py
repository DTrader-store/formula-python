"""Built-in Tongdaxin/TDX formula functions."""

from __future__ import annotations

import math
from typing import Callable, Dict, Iterable, List, Optional, Sequence, Tuple

from .errors import FormulaRuntimeError
from .types import DrawingEvent, MarketData


class Value:
    """A formula runtime value: scalar, numeric series, string, or drawing result."""

    def __init__(
        self,
        single: float = 0.0,
        array: Optional[List[float]] = None,
        text: str = "",
        drawings: Optional[List[DrawingEvent]] = None,
        is_array: bool = False,
        is_string: bool = False,
        is_draw: bool = False,
    ) -> None:
        self.single = single
        self.array = array if array is not None else []
        self.text = text
        self.drawings = drawings if drawings is not None else []
        self.is_array = is_array
        self.is_string = is_string
        self.is_draw = is_draw

    @classmethod
    def single_value(cls, value: float) -> "Value":
        return cls(single=float(value))

    @classmethod
    def array_value(cls, values: Iterable[float]) -> "Value":
        return cls(array=[float(v) for v in values], is_array=True)

    @classmethod
    def string_value(cls, text: str) -> "Value":
        return cls(text=text, is_string=True)

    @classmethod
    def drawing_value(cls, drawings: Iterable[DrawingEvent]) -> "Value":
        return cls(drawings=list(drawings), is_draw=True)

    # Go-style aliases.
    @property
    def Single(self) -> float:  # noqa: N802
        return self.single

    @property
    def Array(self) -> List[float]:  # noqa: N802
        return self.array

    @property
    def Text(self) -> str:  # noqa: N802
        return self.text

    @property
    def Drawings(self) -> List[DrawingEvent]:  # noqa: N802
        return self.drawings

    @property
    def IsArray(self) -> bool:  # noqa: N802
        return self.is_array

    @property
    def IsString(self) -> bool:  # noqa: N802
        return self.is_string

    @property
    def IsDraw(self) -> bool:  # noqa: N802
        return self.is_draw


Builtin = Callable[[List[Value], List[MarketData]], Value]


def new_single_value(value: float) -> Value:
    return Value.single_value(value)


def new_array_value(values: Iterable[float]) -> Value:
    return Value.array_value(values)


def new_string_value(text: str) -> Value:
    return Value.string_value(text)


def new_drawing_value(drawings: Iterable[DrawingEvent]) -> Value:
    return Value.drawing_value(drawings)


def _runtime(message: str) -> FormulaRuntimeError:
    return FormulaRuntimeError(message)


def _is_truthy(value: float) -> bool:
    return value != 0 and not math.isnan(value)


def _truthy_count(values: Sequence[float]) -> int:
    return sum(1 for value in values if _is_truthy(value))


def _require_arity(args: Sequence[Value], name: str, count: int) -> None:
    if len(args) != count:
        raise _runtime(f"{name} requires {count} arguments")


def _scalar_or_array_at(value: Optional[Value], index: int) -> float:
    if value is None:
        return math.nan
    if value.is_array:
        if index >= len(value.array):
            return math.nan
        return value.array[index]
    return value.single


def _text_value_at(value: Optional[Value], index: int) -> str:
    if value is None:
        return ""
    if value.is_string:
        return value.text
    if value.is_array:
        return f"{_scalar_or_array_at(value, index):g}"
    return f"{value.single:g}"


def _value_length(value: Optional[Value]) -> int:
    if value is not None and value.is_array:
        return len(value.array)
    return 0


def _numeric_unary(args: List[Value], name: str, fn: Callable[[float], float]) -> Value:
    _require_arity(args, name, 1)
    value = args[0]
    if value.is_string or value.is_draw:
        raise _runtime(f"{name} argument must be numeric")
    if not value.is_array:
        return new_single_value(fn(value.single))
    return new_array_value(fn(v) for v in value.array)


def _numeric_binary(args: List[Value], name: str, fn: Callable[[float, float], float]) -> Value:
    _require_arity(args, name, 2)
    a, b = args[0], args[1]
    if a.is_string or b.is_string or a.is_draw or b.is_draw:
        raise _runtime(f"{name} arguments must be numeric")
    if not a.is_array and not b.is_array:
        return new_single_value(fn(a.single, b.single))
    length = _value_length(a) or _value_length(b)
    if a.is_array and b.is_array and len(a.array) != len(b.array):
        raise _runtime(f"{name}: array length mismatch")
    return new_array_value(fn(_scalar_or_array_at(a, i), _scalar_or_array_at(b, i)) for i in range(length))


def _validate_period(data: Value, period: Value, name: str) -> int:
    if not data.is_array:
        raise _runtime(f"{name} first argument must be an array")
    if period.is_array:
        raise _runtime(f"{name} second argument must be a number")
    n = int(period.single)
    if n <= 0 or n > len(data.array):
        raise _runtime(f"{name} period must be between 1 and {len(data.array)}")
    return n


def _average(values: Sequence[float]) -> float:
    return sum(values) / len(values)


def _variance(values: Sequence[float]) -> float:
    mean = _average(values)
    return sum((v - mean) * (v - mean) for v in values) / len(values)


def _covariance(a: Sequence[float], b: Sequence[float]) -> float:
    mean_a = _average(a)
    mean_b = _average(b)
    return sum((a[i] - mean_a) * (b[i] - mean_b) for i in range(len(a))) / len(a)


def _linear_regression(values: Sequence[float]) -> Tuple[float, float]:
    n = float(len(values))
    sum_x = sum(float(i) for i in range(len(values)))
    sum_y = sum(values)
    sum_xy = sum(float(i) * y for i, y in enumerate(values))
    sum_xx = sum(float(i) * float(i) for i in range(len(values)))
    denominator = n * sum_xx - sum_x * sum_x
    if denominator == 0:
        return 0.0, values[-1]
    slope = (n * sum_xy - sum_x * sum_y) / denominator
    intercept = (sum_y - slope * sum_x) / n
    return slope, intercept


def _rolling_stats(args: List[Value], name: str, fn: Callable[[List[float]], float]) -> Value:
    _require_arity(args, name, 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, name)
    result = [math.nan] * len(data.array)
    for i in range(n - 1, len(data.array)):
        result[i] = fn(data.array[i - n + 1 : i + 1])
    return new_array_value(result)


def _rolling_regression(args: List[Value], name: str, fn: Callable[[float, float, int], float]) -> Value:
    return _rolling_stats(args, name, lambda values: fn(*_linear_regression(values), len(values)))


def _rolling_pair_stats(args: List[Value], name: str, fn: Callable[[List[float], List[float]], float]) -> Value:
    _require_arity(args, name, 3)
    a, b, period = args[0], args[1], args[2]
    if not a.is_array or not b.is_array:
        raise _runtime(f"{name} first two arguments must be arrays")
    if len(a.array) != len(b.array):
        raise _runtime(f"{name}: array length mismatch")
    if period.is_array:
        raise _runtime(f"{name} third argument must be a number")
    n = int(period.single)
    if n <= 0 or n > len(a.array):
        raise _runtime(f"{name} period must be between 1 and {len(a.array)}")
    result = [math.nan] * len(a.array)
    for i in range(n - 1, len(a.array)):
        result[i] = fn(a.array[i - n + 1 : i + 1], b.array[i - n + 1 : i + 1])
    return new_array_value(result)


def _go_round(value: float) -> float:
    if math.isnan(value) or math.isinf(value):
        return value
    if value >= 0:
        return math.floor(value + 0.5)
    return math.ceil(value - 0.5)


def fn_ma(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "MA", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "MA")
    result: List[float] = []
    total = 0.0
    nan_count = 0
    for i, value in enumerate(data.array):
        if math.isnan(value):
            nan_count += 1
        else:
            total += value
        if i >= n:
            outgoing = data.array[i - n]
            if math.isnan(outgoing):
                nan_count -= 1
            else:
                total -= outgoing
        result.append(math.nan if i < n - 1 or nan_count > 0 else total / n)
    return new_array_value(result)


def fn_ema(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "EMA", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "EMA")
    alpha = 2.0 / (n + 1.0)
    result = [0.0] * len(data.array)
    result[0] = data.array[0]
    for i in range(1, len(data.array)):
        result[i] = alpha * data.array[i] + (1 - alpha) * result[i - 1]
    return new_array_value(result)


def fn_sum(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "SUM", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "SUM")
    result: List[float] = []
    total = 0.0
    nan_count = 0
    for i, value in enumerate(data.array):
        if math.isnan(value):
            nan_count += 1
        else:
            total += value
        if i >= n:
            outgoing = data.array[i - n]
            if math.isnan(outgoing):
                nan_count -= 1
            else:
                total -= outgoing
        result.append(math.nan if i < n - 1 or nan_count > 0 else total)
    return new_array_value(result)


def fn_max(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "MAX", 2)
    a, b = args[0], args[1]
    if a.is_string or b.is_string or a.is_draw or b.is_draw:
        raise _runtime("MAX arguments must be numeric")
    if not a.is_array and not b.is_array:
        return new_single_value(max(a.single, b.single))
    if a.is_array and b.is_array:
        if len(a.array) != len(b.array):
            raise _runtime("MAX: array length mismatch")
        return new_array_value(max(a.array[i], b.array[i]) for i in range(len(a.array)))
    raise _runtime("MAX: incompatible argument types")


def fn_min(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "MIN", 2)
    a, b = args[0], args[1]
    if a.is_string or b.is_string or a.is_draw or b.is_draw:
        raise _runtime("MIN arguments must be numeric")
    if not a.is_array and not b.is_array:
        return new_single_value(min(a.single, b.single))
    if a.is_array and b.is_array:
        if len(a.array) != len(b.array):
            raise _runtime("MIN: array length mismatch")
        return new_array_value(min(a.array[i], b.array[i]) for i in range(len(a.array)))
    raise _runtime("MIN: incompatible argument types")


def fn_ref(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "REF", 2)
    data, period = args[0], args[1]
    if not data.is_array:
        raise _runtime("REF first argument must be an array")
    if period.is_array:
        raise _runtime("REF second argument must be a number")
    n = int(period.single)
    if n < 0:
        raise _runtime("REF period must be non-negative")
    return new_array_value(math.nan if i < n else data.array[i - n] for i in range(len(data.array)))


def fn_hhv(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "HHV", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "HHV")
    result = [math.nan] * len(data.array)
    for i in range(n - 1, len(data.array)):
        result[i] = max(data.array[i - n + 1 : i + 1])
    return new_array_value(result)


def fn_llv(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "LLV", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "LLV")
    result = [math.nan] * len(data.array)
    for i in range(n - 1, len(data.array)):
        result[i] = min(data.array[i - n + 1 : i + 1])
    return new_array_value(result)


def fn_if(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "IF", 3)
    cond, true_value, false_value = args[0], args[1], args[2]
    if not cond.is_array:
        return true_value if cond.single != 0 else false_value
    if true_value.is_string or false_value.is_string or true_value.is_draw or false_value.is_draw:
        raise _runtime("IF: true/false values must be numeric")
    if true_value.is_array and len(cond.array) != len(true_value.array):
        raise _runtime("IF: true value array length mismatch")
    if false_value.is_array and len(cond.array) != len(false_value.array):
        raise _runtime("IF: false value array length mismatch")
    return new_array_value(_scalar_or_array_at(true_value if cond.array[i] != 0 else false_value, i) for i in range(len(cond.array)))


def fn_cross(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "CROSS", 2)
    a, b = args[0], args[1]
    if not a.is_array or not b.is_array:
        raise _runtime("CROSS requires array arguments")
    if len(a.array) != len(b.array):
        raise _runtime("CROSS: array length mismatch")
    result = [0.0] * len(a.array)
    for i in range(1, len(a.array)):
        result[i] = 1.0 if a.array[i - 1] <= b.array[i - 1] and a.array[i] > b.array[i] else 0.0
    return new_array_value(result)


def fn_std(args: List[Value], _data: List[MarketData]) -> Value:
    return _rolling_stats(args, "STD", lambda values: math.sqrt(_variance(values)))


def fn_var(args: List[Value], _data: List[MarketData]) -> Value:
    return _rolling_stats(args, "VAR", _variance)


def fn_sma(args: List[Value], data: List[MarketData]) -> Value:
    if len(args) == 2:
        return fn_ma(args, data)
    _require_arity(args, "SMA", 3)
    source, period, weight = args[0], args[1], args[2]
    if not source.is_array:
        raise _runtime("SMA first argument must be an array")
    if period.is_array:
        raise _runtime("SMA second argument must be a number")
    if weight.is_array:
        raise _runtime("SMA third argument must be a number")
    n = int(period.single)
    m = int(weight.single)
    if n <= 0:
        raise _runtime("SMA period must be positive")
    if m <= 0 or m > n:
        raise _runtime("SMA weight must be between 1 and period")
    if not source.array:
        return new_array_value([])
    result = [source.array[0]]
    for i in range(1, len(source.array)):
        result.append((m * source.array[i] + (n - m) * result[i - 1]) / n)
    return new_array_value(result)


def fn_wma(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "WMA", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "WMA")
    weight_sum = n * (n + 1) / 2.0
    result = [math.nan] * len(data.array)
    for i in range(n - 1, len(data.array)):
        weighted_sum = sum(data.array[i - j] * (n - j) for j in range(n))
        result[i] = weighted_sum / weight_sum
    return new_array_value(result)


def fn_count(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "COUNT", 2)
    condition, period = args[0], args[1]
    n = _validate_period(condition, period, "COUNT")
    result = [math.nan] * len(condition.array)
    for i in range(n - 1, len(condition.array)):
        result[i] = float(sum(1 for j in range(n) if _is_truthy(condition.array[i - j])))
    return new_array_value(result)


def fn_every(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "EVERY", 2)
    condition, period = args[0], args[1]
    n = _validate_period(condition, period, "EVERY")
    result = [0.0] * len(condition.array)
    for i in range(n - 1, len(condition.array)):
        result[i] = 1.0 if all(_is_truthy(condition.array[i - j]) for j in range(n)) else 0.0
    return new_array_value(result)


def fn_exist(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "EXIST", 2)
    condition, period = args[0], args[1]
    n = _validate_period(condition, period, "EXIST")
    result = [0.0] * len(condition.array)
    for i in range(n - 1, len(condition.array)):
        result[i] = 1.0 if any(_is_truthy(condition.array[i - j]) for j in range(n)) else 0.0
    return new_array_value(result)


def fn_barslast(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "BARSLAST", 1)
    condition = args[0]
    if not condition.is_array:
        raise _runtime("BARSLAST argument must be an array")
    result: List[float] = []
    last_true = -1
    for i, value in enumerate(condition.array):
        if _is_truthy(value):
            last_true = i
            result.append(0.0)
        elif last_true >= 0:
            result.append(float(i - last_true))
        else:
            result.append(math.nan)
    return new_array_value(result)


def fn_hhvbars(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "HHVBARS", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "HHVBARS")
    result = [math.nan] * len(data.array)
    for i in range(n - 1, len(data.array)):
        max_value = data.array[i]
        bars = 0
        for j in range(1, n):
            if data.array[i - j] > max_value:
                max_value = data.array[i - j]
                bars = j
        result[i] = float(bars)
    return new_array_value(result)


def fn_llvbars(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "LLVBARS", 2)
    data, period = args[0], args[1]
    n = _validate_period(data, period, "LLVBARS")
    result = [math.nan] * len(data.array)
    for i in range(n - 1, len(data.array)):
        min_value = data.array[i]
        bars = 0
        for j in range(1, n):
            if data.array[i - j] < min_value:
                min_value = data.array[i - j]
                bars = j
        result[i] = float(bars)
    return new_array_value(result)


def fn_barscount(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "BARSCOUNT", 1)
    data = args[0]
    if not data.is_array:
        raise _runtime("BARSCOUNT argument must be an array")
    count = 0
    result = []
    for value in data.array:
        if not math.isnan(value):
            count += 1
        result.append(float(count))
    return new_array_value(result)


def fn_barssince(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "BARSSINCE", 1)
    condition = args[0]
    if not condition.is_array:
        raise _runtime("BARSSINCE argument must be an array")
    first_true = -1
    result = []
    for i, value in enumerate(condition.array):
        if first_true < 0:
            if _is_truthy(value):
                first_true = i
                result.append(0.0)
            else:
                result.append(math.nan)
        else:
            result.append(float(i - first_true))
    return new_array_value(result)


def fn_barslastcount(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "BARSLASTCOUNT", 1)
    condition = args[0]
    if not condition.is_array:
        raise _runtime("BARSLASTCOUNT argument must be an array")
    count = 0
    result = []
    for value in condition.array:
        if _is_truthy(value):
            count += 1
        else:
            count = 0
        result.append(float(count))
    return new_array_value(result)


def fn_avedev(args: List[Value], _data: List[MarketData]) -> Value:
    return _rolling_stats(args, "AVEDEV", lambda values: sum(abs(v - _average(values)) for v in values) / len(values))


def fn_filter(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "FILTER", 2)
    condition, period = args[0], args[1]
    if not condition.is_array:
        raise _runtime("FILTER first argument must be an array")
    if period.is_array:
        raise _runtime("FILTER second argument must be a number")
    n = int(period.single)
    if n <= 0:
        raise _runtime("FILTER period must be positive")
    result = [0.0] * len(condition.array)
    last_signal = -n - 1
    for i, value in enumerate(condition.array):
        if _is_truthy(value) and (i - last_signal) >= n:
            result[i] = 1.0
            last_signal = i
    return new_array_value(result)


def fn_between(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "BETWEEN", 3)
    value, lower, upper = args[0], args[1], args[2]
    if not value.is_array and not lower.is_array and not upper.is_array:
        return new_single_value(1.0 if lower.single <= value.single <= upper.single else 0.0)
    if not value.is_array:
        raise _runtime("BETWEEN: value must be array when using array bounds")
    for bound, label in ((lower, "lower"), (upper, "upper")):
        if bound.is_array and len(bound.array) != len(value.array):
            raise _runtime(f"BETWEEN: {label} bound array length mismatch")
    result = []
    for i, item in enumerate(value.array):
        lower_bound = _scalar_or_array_at(lower, i)
        upper_bound = _scalar_or_array_at(upper, i)
        result.append(1.0 if lower_bound <= item <= upper_bound else 0.0)
    return new_array_value(result)


def fn_range(args: List[Value], data: List[MarketData]) -> Value:
    if len(args) != 3:
        raise _runtime("RANGE requires 3 arguments")
    return fn_between(args, data)


def fn_not(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "NOT", 1)
    value = args[0]
    if not value.is_array:
        return new_single_value(0.0 if _is_truthy(value.single) else 1.0)
    return new_array_value(0.0 if _is_truthy(v) else 1.0 for v in value.array)


def fn_ifn(args: List[Value], data: List[MarketData]) -> Value:
    if len(args) != 3:
        raise _runtime("IFN requires 3 arguments")
    return fn_if([args[0], args[2], args[1]], data)


def fn_iff(args: List[Value], data: List[MarketData]) -> Value:
    if len(args) != 3:
        raise _runtime("IFF requires 3 arguments")
    return fn_if(args, data)


def fn_drawnull(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DRAWNULL", 0)
    return new_single_value(math.nan)


def fn_round2(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "ROUND2", 2)
    if args[1].is_array:
        raise _runtime("ROUND2 second argument must be a number")
    scale = math.pow(10, args[1].single)
    return _numeric_unary([args[0]], "ROUND2", lambda v: _go_round(v * scale) / scale)


def fn_sign(args: List[Value], _data: List[MarketData]) -> Value:
    return _numeric_unary(args, "SIGN", lambda v: 1.0 if v > 0 else (-1.0 if v < 0 else 0.0))


def fn_longcross(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "LONGCROSS", 3)
    a, b, period = args[0], args[1], args[2]
    if not a.is_array or not b.is_array:
        raise _runtime("LONGCROSS first two arguments must be arrays")
    if period.is_array:
        raise _runtime("LONGCROSS third argument must be a number")
    if len(a.array) != len(b.array):
        raise _runtime("LONGCROSS: array length mismatch")
    n = int(period.single)
    if n <= 0:
        raise _runtime("LONGCROSS period must be positive")
    result = [0.0] * len(a.array)
    for i in range(1, len(a.array)):
        if not (a.array[i - 1] <= b.array[i - 1] and a.array[i] > b.array[i]) or i < n:
            continue
        if all(a.array[i - j] < b.array[i - j] for j in range(1, n + 1)):
            result[i] = 1.0
    return new_array_value(result)


def _compare_consecutive(args: List[Value], name: str, cmp: Callable[[float, float], bool]) -> Value:
    data, period = args[0], args[1]
    if not data.is_array:
        raise _runtime(f"{name} first argument must be an array")
    if period.is_array:
        raise _runtime(f"{name} second argument must be a number")
    n = int(period.single)
    if n <= 0:
        raise _runtime(f"{name} period must be positive")
    result = [0.0] * len(data.array)
    for i in range(n, len(data.array)):
        if all(cmp(data.array[i - j], data.array[i - j - 1]) for j in range(n)):
            result[i] = 1.0
    return new_array_value(result)


def fn_upnday(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "UPNDAY", 2)
    return _compare_consecutive(args, "UPNDAY", lambda curr, prev: curr > prev)


def fn_downnday(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DOWNNDAY", 2)
    return _compare_consecutive(args, "DOWNNDAY", lambda curr, prev: curr < prev)


def fn_nday(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "NDAY", 3)
    a, b, period = args[0], args[1], args[2]
    if not a.is_array or not b.is_array:
        raise _runtime("NDAY first two arguments must be arrays")
    if period.is_array:
        raise _runtime("NDAY third argument must be a number")
    if len(a.array) != len(b.array):
        raise _runtime("NDAY: array length mismatch")
    n = int(period.single)
    if n <= 0:
        raise _runtime("NDAY period must be positive")
    result = [0.0] * len(a.array)
    for i in range(n - 1, len(a.array)):
        if all(a.array[i - j] > b.array[i - j] for j in range(n)):
            result[i] = 1.0
    return new_array_value(result)


def fn_last(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "LAST", 3)
    condition, from_value, to_value = args[0], args[1], args[2]
    if not condition.is_array:
        raise _runtime("LAST first argument must be an array")
    if from_value.is_array or to_value.is_array:
        raise _runtime("LAST second and third arguments must be numbers")
    from_n = int(from_value.single)
    to_n = int(to_value.single)
    if from_n < to_n or to_n < 0:
        raise _runtime("LAST requires from >= to >= 0")
    result = [0.0] * len(condition.array)
    for i in range(from_n, len(condition.array)):
        if all(_is_truthy(condition.array[i - j]) for j in range(to_n, from_n + 1)):
            result[i] = 1.0
    return new_array_value(result)


def fn_existr(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "EXISTR", 3)
    condition, from_value, to_value = args[0], args[1], args[2]
    if not condition.is_array:
        raise _runtime("EXISTR first argument must be an array")
    if from_value.is_array or to_value.is_array:
        raise _runtime("EXISTR second and third arguments must be numbers")
    from_n = int(from_value.single)
    to_n = int(to_value.single)
    if from_n < to_n or to_n < 0:
        raise _runtime("EXISTR requires from >= to >= 0")
    result = [0.0] * len(condition.array)
    for i in range(from_n, len(condition.array)):
        if any(_is_truthy(condition.array[i - j]) for j in range(to_n, from_n + 1)):
            result[i] = 1.0
    return new_array_value(result)


def fn_dma(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DMA", 2)
    data, alpha = args[0], args[1]
    if not data.is_array:
        raise _runtime("DMA first argument must be an array")
    if alpha.is_array and len(alpha.array) != len(data.array):
        raise _runtime("DMA: array length mismatch")
    if not data.array:
        return new_array_value([])
    result = [data.array[0]]
    for i in range(1, len(data.array)):
        a = alpha.array[i] if alpha.is_array else alpha.single
        result.append(a * data.array[i] + (1 - a) * result[i - 1])
    return new_array_value(result)


def fn_const(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "CONST", 1)
    value = args[0]
    if not value.is_array:
        return new_single_value(value.single)
    if not value.array:
        return new_array_value([])
    return new_array_value(value.array[-1] for _ in value.array)


def fn_valuewhen(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "VALUEWHEN", 2)
    condition, value = args[0], args[1]
    if not condition.is_array:
        raise _runtime("VALUEWHEN first argument must be an array")
    if value.is_array and len(value.array) != len(condition.array):
        raise _runtime("VALUEWHEN: array length mismatch")
    result = []
    last_value = math.nan
    has_value = False
    for i, cond in enumerate(condition.array):
        if _is_truthy(cond):
            last_value = value.array[i] if value.is_array else value.single
            has_value = True
        result.append(last_value if has_value else math.nan)
    return new_array_value(result)


def _future_reference(args: List[Value], name: str) -> Value:
    _require_arity(args, name, 2)
    data, period = args[0], args[1]
    if not data.is_array:
        raise _runtime(f"{name} first argument must be an array")
    if period.is_array:
        raise _runtime(f"{name} second argument must be a number")
    n = int(period.single)
    if n < 0:
        raise _runtime(f"{name} period must be non-negative")
    return new_array_value(data.array[i + n] if i + n < len(data.array) else math.nan for i in range(len(data.array)))



def fn_refv(args: List[Value], data: List[MarketData]) -> Value:
    if len(args) != 2:
        raise _runtime("REFV requires 2 arguments")
    return fn_ref(args, data)


def fn_stdp(args: List[Value], data: List[MarketData]) -> Value:
    if len(args) != 2:
        raise _runtime("STDP requires 2 arguments")
    return fn_std(args, data)


def fn_varp(args: List[Value], data: List[MarketData]) -> Value:
    if len(args) != 2:
        raise _runtime("VARP requires 2 arguments")
    return fn_var(args, data)

def fn_currbarscount(args: List[Value], data: List[MarketData]) -> Value:
    _require_arity(args, "CURRBARSCOUNT", 0)
    n = len(data)
    return new_array_value(float(n - i) for i in range(n))


def fn_totalbarscount(args: List[Value], data: List[MarketData]) -> Value:
    _require_arity(args, "TOTALBARSCOUNT", 0)
    return new_array_value(float(len(data)) for _ in data)


def fn_islastbar(args: List[Value], data: List[MarketData]) -> Value:
    _require_arity(args, "ISLASTBAR", 0)
    result = [0.0] * len(data)
    if result:
        result[-1] = 1.0
    return new_array_value(result)


def fn_barstatus(args: List[Value], data: List[MarketData]) -> Value:
    _require_arity(args, "BARSTATUS", 0)
    result = [0.0] * len(data)
    if result:
        result[0] = 1.0
        if len(result) > 1:
            for i in range(1, len(result) - 1):
                result[i] = 2.0
            result[-1] = 3.0
    return new_array_value(result)


def fn_sumbars(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "SUMBARS", 2)
    data, target = args[0], args[1]
    if not data.is_array:
        raise _runtime("SUMBARS first argument must be an array")
    if target.is_array:
        raise _runtime("SUMBARS second argument must be a number")
    result = []
    for i in range(len(data.array)):
        total = 0.0
        bars = math.nan
        for j in range(i, -1, -1):
            total += data.array[j]
            if total >= target.single:
                bars = float(i - j + 1)
                break
        result.append(bars)
    return new_array_value(result)


def _validate_drawing_numeric_args(function: str, length: int, *values: Value) -> None:
    for value in values:
        if value is None or value.is_string or value.is_draw:
            raise _runtime(f"{function} arguments must be numeric")
        if value.is_array and len(value.array) != length:
            raise _runtime(f"{function}: array length mismatch")


def _drawing_value_length(function: str, *values: Value) -> int:
    length = 0
    for value in values:
        if value is None or value.is_string or value.is_draw:
            raise _runtime(f"{function} arguments must be numeric")
        if not value.is_array:
            continue
        if length == 0:
            length = len(value.array)
        elif len(value.array) != length:
            raise _runtime(f"{function}: array length mismatch")
    return length or 1


def _build_point_drawings(function: str, condition: Value, price: Value, numeric: Optional[Value], text: Optional[Value], price_key: str) -> Value:
    if not condition.is_array:
        raise _runtime(f"{function} first argument must be an array")
    _validate_drawing_numeric_args(function, len(condition.array), price)
    if numeric is not None:
        _validate_drawing_numeric_args(function, len(condition.array), numeric)
    drawings = []
    for i, cond in enumerate(condition.array):
        if not _is_truthy(cond):
            continue
        event = DrawingEvent(function=function, bar_index=i, values={price_key: _scalar_or_array_at(price, i)})
        if numeric is not None:
            event.values["value"] = _scalar_or_array_at(numeric, i)
        if text is not None:
            event.text = _text_value_at(text, i)
        drawings.append(event)
    return new_drawing_value(drawings)


def fn_drawtext(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DRAWTEXT", 3)
    return _build_point_drawings("DRAWTEXT", args[0], args[1], None, args[2], "price")


def fn_drawicon(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DRAWICON", 3)
    return _build_point_drawings("DRAWICON", args[0], args[1], args[2], None, "price")


def fn_drawnumber(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DRAWNUMBER", 3)
    return _build_point_drawings("DRAWNUMBER", args[0], args[1], args[2], None, "price")


def fn_stickline(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "STICKLINE", 5)
    condition, price1, price2, width, empty = args
    if not condition.is_array:
        raise _runtime("STICKLINE first argument must be an array")
    _validate_drawing_numeric_args("STICKLINE", len(condition.array), price1, price2, width, empty)
    drawings = []
    for i, cond in enumerate(condition.array):
        if _is_truthy(cond):
            drawings.append(DrawingEvent(function="STICKLINE", bar_index=i, values={
                "price1": _scalar_or_array_at(price1, i),
                "price2": _scalar_or_array_at(price2, i),
                "width": _scalar_or_array_at(width, i),
                "empty": _scalar_or_array_at(empty, i),
            }))
    return new_drawing_value(drawings)


def fn_drawline(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DRAWLINE", 5)
    cond1, price1, cond2, price2, expand = args
    if not cond1.is_array:
        raise _runtime("DRAWLINE first argument must be an array")
    if not cond2.is_array:
        raise _runtime("DRAWLINE third argument must be an array")
    if len(cond1.array) != len(cond2.array):
        raise _runtime("DRAWLINE: condition array length mismatch")
    _validate_drawing_numeric_args("DRAWLINE", len(cond1.array), price1, price2, expand)
    drawings = []
    start_index = -1
    start_price = math.nan
    for i in range(len(cond1.array)):
        if _is_truthy(cond1.array[i]):
            start_index = i
            start_price = _scalar_or_array_at(price1, i)
        if start_index < 0 or not _is_truthy(cond2.array[i]) or i < start_index:
            continue
        end_price = _scalar_or_array_at(price2, i)
        drawings.append(DrawingEvent(function="DRAWLINE", bar_index=start_index, values={
            "startBar": float(start_index),
            "startPrice": start_price,
            "endBar": float(i),
            "endPrice": end_price,
            "expand": _scalar_or_array_at(expand, i),
        }))
        start_index = -1
        start_price = math.nan
    return new_drawing_value(drawings)


def fn_polyline(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "POLYLINE", 2)
    return _build_point_drawings("POLYLINE", args[0], args[1], None, None, "price")


def fn_drawband(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DRAWBAND", 4)
    upper, upper_color, lower, lower_color = args
    length = _drawing_value_length("DRAWBAND", upper, upper_color, lower, lower_color)
    return new_drawing_value(DrawingEvent(function="DRAWBAND", bar_index=i, values={
        "upper": _scalar_or_array_at(upper, i),
        "upperColor": _scalar_or_array_at(upper_color, i),
        "lower": _scalar_or_array_at(lower, i),
        "lowerColor": _scalar_or_array_at(lower_color, i),
    }) for i in range(length))


def fn_drawkline(args: List[Value], _data: List[MarketData]) -> Value:
    _require_arity(args, "DRAWKLINE", 4)
    high, open_value, low, close = args
    length = _drawing_value_length("DRAWKLINE", high, open_value, low, close)
    return new_drawing_value(DrawingEvent(function="DRAWKLINE", bar_index=i, values={
        "high": _scalar_or_array_at(high, i),
        "open": _scalar_or_array_at(open_value, i),
        "low": _scalar_or_array_at(low, i),
        "close": _scalar_or_array_at(close, i),
    }) for i in range(length))


class FunctionRegistry:
    """Case-insensitive registry of built-in TDX functions."""

    def __init__(self) -> None:
        self.functions: Dict[str, Builtin] = {}
        self._register_builtin_functions()

    def register(self, name: str, fn: Builtin) -> None:
        self.functions[name.upper()] = fn

    def names(self) -> List[str]:
        return sorted(self.functions)

    def call(self, name: str, args: List[Value], market_data: List[MarketData]) -> Value:
        key = name.upper()
        if key not in self.functions:
            raise _runtime(f"undefined function: {name}")
        return self.functions[key](args, market_data)

    def _register_builtin_functions(self) -> None:
        self.register("MA", fn_ma)
        self.register("EMA", fn_ema)
        self.register("SUM", fn_sum)
        self.register("MAX", fn_max)
        self.register("MIN", fn_min)
        self.register("ABS", lambda args, data: _numeric_unary(args, "ABS", abs))
        self.register("SQRT", lambda args, data: _numeric_unary(args, "SQRT", math.sqrt))
        self.register("POW", lambda args, data: _numeric_binary(args, "POW", math.pow))
        self.register("EXP", lambda args, data: _numeric_unary(args, "EXP", math.exp))
        self.register("LN", lambda args, data: _numeric_unary(args, "LN", math.log))
        self.register("LOG", lambda args, data: _numeric_unary(args, "LOG", math.log10))
        self.register("MOD", lambda args, data: _numeric_binary(args, "MOD", math.fmod))
        self.register("CEILING", lambda args, data: _numeric_unary(args, "CEILING", math.ceil))
        self.register("FLOOR", lambda args, data: _numeric_unary(args, "FLOOR", math.floor))
        self.register("INTPART", lambda args, data: _numeric_unary(args, "INTPART", math.trunc))
        self.register("FRACPART", lambda args, data: _numeric_unary(args, "FRACPART", lambda v: v - math.trunc(v)))
        self.register("ROUND", lambda args, data: _numeric_unary(args, "ROUND", _go_round))
        self.register("ROUND2", fn_round2)
        self.register("SIGN", fn_sign)
        self.register("SIN", lambda args, data: _numeric_unary(args, "SIN", math.sin))
        self.register("COS", lambda args, data: _numeric_unary(args, "COS", math.cos))
        self.register("TAN", lambda args, data: _numeric_unary(args, "TAN", math.tan))
        self.register("ASIN", lambda args, data: _numeric_unary(args, "ASIN", math.asin))
        self.register("ACOS", lambda args, data: _numeric_unary(args, "ACOS", math.acos))
        self.register("ATAN", lambda args, data: _numeric_unary(args, "ATAN", math.atan))
        self.register("REF", fn_ref)
        self.register("REFV", fn_refv)
        self.register("REFX", lambda args, data: _future_reference(args, "REFX"))
        self.register("REFXV", lambda args, data: _future_reference(args, "REFXV"))
        self.register("HHV", fn_hhv)
        self.register("LLV", fn_llv)
        self.register("IF", fn_if)
        self.register("CROSS", fn_cross)
        self.register("STD", fn_std)
        self.register("STDP", fn_stdp)
        self.register("STDDEV", lambda args, data: _rolling_stats(args, "STDDEV", lambda values: 0.0 if len(values) < 2 else math.sqrt(sum((v - _average(values)) ** 2 for v in values) / (len(values) - 1))))
        self.register("VAR", fn_var)
        self.register("VARP", fn_varp)
        self.register("DEVSQ", lambda args, data: _rolling_stats(args, "DEVSQ", lambda values: sum((v - _average(values)) ** 2 for v in values)))
        self.register("FORCAST", lambda args, data: _rolling_regression(args, "FORCAST", lambda slope, intercept, n: intercept + slope * (n - 1)))
        self.register("SLOPE", lambda args, data: _rolling_regression(args, "SLOPE", lambda slope, intercept, n: slope))
        self.register("COVAR", lambda args, data: _rolling_pair_stats(args, "COVAR", _covariance))
        self.register("RELATE", lambda args, data: _rolling_pair_stats(args, "RELATE", lambda a, b: math.nan if _variance(a) == 0 or _variance(b) == 0 else _covariance(a, b) / math.sqrt(_variance(a) * _variance(b))))
        self.register("BETA", lambda args, data: _rolling_pair_stats(args, "BETA", lambda a, b: math.nan if _variance(b) == 0 else _covariance(a, b) / _variance(b)))
        self.register("SMA", fn_sma)
        self.register("WMA", fn_wma)
        self.register("COUNT", fn_count)
        self.register("EVERY", fn_every)
        self.register("EXIST", fn_exist)
        self.register("BARSLAST", fn_barslast)
        self.register("HHVBARS", fn_hhvbars)
        self.register("LLVBARS", fn_llvbars)
        self.register("BARSCOUNT", fn_barscount)
        self.register("BARSSINCE", fn_barssince)
        self.register("BARSLASTCOUNT", fn_barslastcount)
        self.register("CURRBARSCOUNT", fn_currbarscount)
        self.register("TOTALBARSCOUNT", fn_totalbarscount)
        self.register("ISLASTBAR", fn_islastbar)
        self.register("BARSTATUS", fn_barstatus)
        self.register("SUMBARS", fn_sumbars)
        self.register("AVEDEV", fn_avedev)
        self.register("FILTER", fn_filter)
        self.register("BETWEEN", fn_between)
        self.register("RANGE", fn_range)
        self.register("NOT", fn_not)
        self.register("IFN", fn_ifn)
        self.register("IFF", fn_iff)
        self.register("DRAWNULL", fn_drawnull)
        self.register("LONGCROSS", fn_longcross)
        self.register("UPNDAY", fn_upnday)
        self.register("DOWNNDAY", fn_downnday)
        self.register("NDAY", fn_nday)
        self.register("LAST", fn_last)
        self.register("EXISTR", fn_existr)
        self.register("DMA", fn_dma)
        self.register("CONST", fn_const)
        self.register("VALUEWHEN", fn_valuewhen)
        self.register("DRAWTEXT", fn_drawtext)
        self.register("DRAWICON", fn_drawicon)
        self.register("DRAWNUMBER", fn_drawnumber)
        self.register("STICKLINE", fn_stickline)
        self.register("DRAWLINE", fn_drawline)
        self.register("POLYLINE", fn_polyline)
        self.register("DRAWBAND", fn_drawband)
        self.register("DRAWKLINE", fn_drawkline)
