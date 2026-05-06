"""Formula engine facade for compiling and executing TDX formulas."""

from __future__ import annotations

from typing import List

from .ast import Program
from .interpreter import Interpreter
from .parser import parse_formula
from .types import FormulaResult, MarketData


class FormulaEngine:
    """Compile and execute Tongdaxin/TDX formulas."""

    def compile(self, formula: str) -> Program:
        """Compile formula source into an AST program."""

        return parse_formula(formula)

    def execute(self, program: Program, market_data: List[MarketData]) -> FormulaResult:
        """Execute a compiled program with market data."""

        return Interpreter(market_data).execute(program)

    def run(self, formula: str, market_data: List[MarketData]) -> FormulaResult:
        """Compile and execute a formula in one step."""

        return self.execute(self.compile(formula), market_data)

    # Go-style compatibility aliases.
    Compile = compile
    Execute = execute
    Run = run
