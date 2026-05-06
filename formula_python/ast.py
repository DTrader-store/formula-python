"""Abstract syntax tree nodes for parsed Tongdaxin formulas."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Optional


class NodeType(str, Enum):
    PROGRAM = "Program"
    VARIABLE_DECLARATION = "VariableDeclaration"
    OUTPUT_DECLARATION = "OutputDeclaration"
    EXPRESSION_STATEMENT = "ExpressionStatement"
    BINARY_EXPRESSION = "BinaryExpression"
    UNARY_EXPRESSION = "UnaryExpression"
    FUNCTION_CALL = "FunctionCall"
    CONDITIONAL_EXPRESSION = "ConditionalExpression"
    IDENTIFIER = "Identifier"
    NUMBER_LITERAL = "NumberLiteral"
    STRING_LITERAL = "StringLiteral"


@dataclass
class DrawingStyle:
    """TDX drawing/style suffix metadata for output declarations."""

    color: Optional[str] = None
    line_width: Optional[int] = None
    line_style: Optional[str] = None
    hidden: bool = False
    draw_method: Optional[str] = None


class Node:
    """Base AST node protocol."""

    node_type: NodeType


class Expression(Node):
    """Base class for expression nodes."""


class Statement(Node):
    """Base class for statement nodes."""


@dataclass
class Program(Statement):
    body: list[Statement] = field(default_factory=list)
    node_type: NodeType = field(init=False, default=NodeType.PROGRAM)


@dataclass
class VariableDeclaration(Statement):
    name: str
    value: Expression
    node_type: NodeType = field(init=False, default=NodeType.VARIABLE_DECLARATION)


@dataclass
class OutputDeclaration(Statement):
    name: str
    value: Expression
    style: Optional[DrawingStyle] = None
    node_type: NodeType = field(init=False, default=NodeType.OUTPUT_DECLARATION)


@dataclass
class ExpressionStatement(Statement):
    expr: Expression
    node_type: NodeType = field(init=False, default=NodeType.EXPRESSION_STATEMENT)


@dataclass
class BinaryExpression(Expression):
    left: Expression
    operator: str
    right: Expression
    node_type: NodeType = field(init=False, default=NodeType.BINARY_EXPRESSION)


@dataclass
class UnaryExpression(Expression):
    operator: str
    operand: Expression
    node_type: NodeType = field(init=False, default=NodeType.UNARY_EXPRESSION)


@dataclass
class FunctionCall(Expression):
    name: str
    arguments: list[Expression] = field(default_factory=list)
    node_type: NodeType = field(init=False, default=NodeType.FUNCTION_CALL)


@dataclass
class ConditionalExpression(Expression):
    test: Expression
    consequent: Expression
    alternate: Expression
    node_type: NodeType = field(init=False, default=NodeType.CONDITIONAL_EXPRESSION)


@dataclass
class Identifier(Expression):
    name: str
    node_type: NodeType = field(init=False, default=NodeType.IDENTIFIER)


@dataclass
class NumberLiteral(Expression):
    value: float
    node_type: NodeType = field(init=False, default=NodeType.NUMBER_LITERAL)


@dataclass
class StringLiteral(Expression):
    value: str
    external: bool = False
    node_type: NodeType = field(init=False, default=NodeType.STRING_LITERAL)

