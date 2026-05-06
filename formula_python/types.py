"""Market data and execution result types."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple


@dataclass
class MarketData:
    """A single OHLCV market data record."""

    open: float
    close: float
    high: float
    low: float
    volume: float
    amount: float = 0.0

    # Go-style compatibility aliases.
    @property
    def Open(self) -> float:  # noqa: N802 - compatibility API
        return self.open

    @property
    def Close(self) -> float:  # noqa: N802 - compatibility API
        return self.close

    @property
    def High(self) -> float:  # noqa: N802 - compatibility API
        return self.high

    @property
    def Low(self) -> float:  # noqa: N802 - compatibility API
        return self.low

    @property
    def Volume(self) -> float:  # noqa: N802 - compatibility API
        return self.volume

    @property
    def Amount(self) -> float:  # noqa: N802 - compatibility API
        return self.amount

    def validate(self) -> None:
        if self.high < self.low:
            raise ValueError(f"high ({self.high}) must be >= low ({self.low})")
        if self.volume < 0:
            raise ValueError(f"volume must be non-negative, got {self.volume}")
        if self.amount < 0:
            raise ValueError(f"amount must be non-negative, got {self.amount}")


@dataclass
class LineStyle:
    """Line style metadata for output visualization."""

    color: str = ""
    line_width: int = 0
    line_style: str = ""
    draw_method: str = ""
    hidden: bool = False


@dataclass
class OutputLine:
    """One named output series."""

    name: str
    data: List[float]
    style: Optional[LineStyle] = None


@dataclass
class DrawingEvent:
    """Rendering-agnostic drawing event emitted by drawing built-ins."""

    function: str
    bar_index: int
    values: Dict[str, float] = field(default_factory=dict)
    text: str = ""
    meta: Dict[str, str] = field(default_factory=dict)

    # Go-style compatibility aliases.
    @property
    def Function(self) -> str:  # noqa: N802
        return self.function

    @property
    def BarIndex(self) -> int:  # noqa: N802
        return self.bar_index

    @property
    def Values(self) -> Dict[str, float]:  # noqa: N802
        return self.values

    @property
    def Text(self) -> str:  # noqa: N802
        return self.text

    @property
    def Meta(self) -> Dict[str, str]:  # noqa: N802
        return self.meta


@dataclass
class FormulaResult:
    """Formula execution result."""

    outputs: List[OutputLine] = field(default_factory=list)
    variables: Dict[str, float] = field(default_factory=dict)
    drawings: List[DrawingEvent] = field(default_factory=list)

    # Go-style compatibility aliases.
    @property
    def Outputs(self) -> List[OutputLine]:  # noqa: N802
        return self.outputs

    @property
    def Variables(self) -> Dict[str, float]:  # noqa: N802
        return self.variables

    @property
    def Drawings(self) -> List[DrawingEvent]:  # noqa: N802
        return self.drawings

    def add_output(self, name: str, data: List[float], style: Optional[LineStyle] = None) -> None:
        self.outputs.append(OutputLine(name=name, data=data, style=style))

    def add_drawing(self, event: DrawingEvent) -> None:
        self.drawings.append(event)

    def set_variable(self, name: str, value: float) -> None:
        self.variables[name] = value

    def get_variable(self, name: str) -> Tuple[float, bool]:
        if name in self.variables:
            return self.variables[name], True
        return 0.0, False


def new_market_data(open: float, close: float, high: float, low: float, volume: float, amount: float = 0.0) -> MarketData:
    return MarketData(open=open, close=close, high=high, low=low, volume=volume, amount=amount)


NewMarketData = new_market_data
