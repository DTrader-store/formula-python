"""Interpreter for formula AST programs."""

from __future__ import annotations

import math
from typing import Dict, List, Optional

from .ast import (
    BinaryExpression,
    DrawingStyle,
    Expression,
    ExpressionStatement,
    FunctionCall,
    Identifier,
    NumberLiteral,
    OutputDeclaration,
    Program,
    Statement,
    StringLiteral,
    UnaryExpression,
    VariableDeclaration,
)
from .errors import FormulaRuntimeError
from .functions import FunctionRegistry, Value, new_array_value, new_single_value, new_string_value
from .types import FormulaResult, LineStyle, MarketData


class Interpreter:
    """Execute parsed formulas against market data."""

    def __init__(self, market_data: List[MarketData]) -> None:
        self.market_data = market_data
        self.variables: Dict[str, Value] = {}
        self.user_vars: List[str] = []
        self.outputs: List[tuple[str, Value, Optional[LineStyle]]] = []
        self.functions = FunctionRegistry()
        self.expr_count = 0

    def execute(self, program: Program) -> FormulaResult:
        self._init_market_data_variables()
        for statement in program.body:
            self._execute_statement(statement)
        return self._build_result()

    def _init_market_data_variables(self) -> None:
        if not self.market_data:
            return
        open_values = [item.open for item in self.market_data]
        close_values = [item.close for item in self.market_data]
        high_values = [item.high for item in self.market_data]
        low_values = [item.low for item in self.market_data]
        volume_values = [item.volume for item in self.market_data]
        amount_values = [item.amount for item in self.market_data]

        self.variables["OPEN"] = new_array_value(open_values)
        self.variables["CLOSE"] = new_array_value(close_values)
        self.variables["HIGH"] = new_array_value(high_values)
        self.variables["LOW"] = new_array_value(low_values)
        self.variables["VOLUME"] = new_array_value(volume_values)
        self.variables["VOL"] = self.variables["VOLUME"]
        self.variables["V"] = self.variables["VOLUME"]
        self.variables["AMOUNT"] = new_array_value(amount_values)
        self.variables["AMO"] = self.variables["AMOUNT"]
        self.variables["O"] = self.variables["OPEN"]
        self.variables["C"] = self.variables["CLOSE"]
        self.variables["H"] = self.variables["HIGH"]
        self.variables["L"] = self.variables["LOW"]

    def _execute_statement(self, statement: Statement) -> None:
        if isinstance(statement, VariableDeclaration):
            value = self.evaluate_expression(statement.value)
            self.variables[statement.name] = value
            self.user_vars.append(statement.name)
            return
        if isinstance(statement, OutputDeclaration):
            value = self.evaluate_expression(statement.value)
            self.variables[statement.name] = value
            self.outputs.append((statement.name, value, _line_style_from_ast(statement.style)))
            return
        if isinstance(statement, ExpressionStatement):
            value = self.evaluate_expression(statement.expr)
            name = f"__expr__{self.expr_count}"
            self.expr_count += 1
            if isinstance(statement.expr, Identifier):
                name = statement.expr.name
            self.variables[name] = value
            self.user_vars.append(name)
            return
        raise FormulaRuntimeError(f"unknown statement type: {type(statement).__name__}")

    def evaluate_expression(self, expression: Expression) -> Value:
        if isinstance(expression, NumberLiteral):
            return new_single_value(expression.value)
        if isinstance(expression, StringLiteral):
            if expression.external:
                if expression.value not in self.variables:
                    raise FormulaRuntimeError(f"undefined external reference: {expression.value}")
                return self.variables[expression.value]
            return new_string_value(expression.value)
        if isinstance(expression, Identifier):
            if expression.name not in self.variables:
                raise FormulaRuntimeError(f"undefined variable: {expression.name}")
            return self.variables[expression.name]
        if isinstance(expression, BinaryExpression):
            return self._evaluate_binary_expression(expression)
        if isinstance(expression, UnaryExpression):
            return self._evaluate_unary_expression(expression)
        if isinstance(expression, FunctionCall):
            args = [self.evaluate_expression(arg) for arg in expression.arguments]
            return self.functions.call(expression.name, args, self.market_data)
        raise FormulaRuntimeError(f"unknown expression type: {type(expression).__name__}")

    def _evaluate_binary_expression(self, expression: BinaryExpression) -> Value:
        left = self.evaluate_expression(expression.left)
        right = self.evaluate_expression(expression.right)
        if left.is_array and right.is_array:
            if len(left.array) != len(right.array):
                raise FormulaRuntimeError("array length mismatch")
            return new_array_value(self._binary_scalar(expression.operator, left.array[i], right.array[i]) for i in range(len(left.array)))
        if left.is_array:
            return new_array_value(self._binary_scalar(expression.operator, value, right.single) for value in left.array)
        if right.is_array:
            return new_array_value(self._binary_scalar(expression.operator, left.single, value) for value in right.array)
        return new_single_value(self._binary_scalar(expression.operator, left.single, right.single))

    @staticmethod
    def _binary_scalar(operator: str, a: float, b: float) -> float:
        if operator == "+":
            return a + b
        if operator == "-":
            return a - b
        if operator == "*":
            return a * b
        if operator == "/":
            if b == 0:
                raise FormulaRuntimeError("division by zero")
            return a / b
        if operator == ">":
            return 1.0 if a > b else 0.0
        if operator == "<":
            return 1.0 if a < b else 0.0
        if operator == ">=":
            return 1.0 if a >= b else 0.0
        if operator == "<=":
            return 1.0 if a <= b else 0.0
        if operator == "==":
            return 1.0 if abs(a - b) < 1e-10 else 0.0
        if operator == "!=":
            return 1.0 if abs(a - b) >= 1e-10 else 0.0
        if operator == "&&":
            return 1.0 if a != 0 and b != 0 else 0.0
        if operator == "||":
            return 1.0 if a != 0 or b != 0 else 0.0
        raise FormulaRuntimeError(f"unknown binary operator: {operator}")

    def _evaluate_unary_expression(self, expression: UnaryExpression) -> Value:
        operand = self.evaluate_expression(expression.operand)
        if expression.operator == "-":
            if operand.is_array:
                return new_array_value(-value for value in operand.array)
            return new_single_value(-operand.single)
        raise FormulaRuntimeError(f"unknown unary operator: {expression.operator}")

    def _build_result(self) -> FormulaResult:
        result = FormulaResult()

        def add_value(name: str, value: Value, style: Optional[LineStyle]) -> None:
            if value.is_draw:
                for drawing in value.drawings:
                    result.add_drawing(drawing)
            elif value.is_array:
                result.add_output(name, value.array, style)
            elif not value.is_string:
                result.set_variable(name, value.single)

        if self.outputs:
            for name, value, style in self.outputs:
                add_value(name, value, style)
            for name in self.user_vars:
                value = self.variables[name]
                if value.is_draw:
                    add_value(name, value, None)
            return result

        for name in self.user_vars:
            add_value(name, self.variables[name], None)
        return result


def _line_style_from_ast(style: Optional[DrawingStyle]) -> Optional[LineStyle]:
    if style is None:
        return None
    return LineStyle(
        color=style.color or "",
        line_width=style.line_width or 0,
        line_style=style.line_style or "",
        draw_method=style.draw_method or "",
        hidden=style.hidden,
    )
