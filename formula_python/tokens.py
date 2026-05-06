"""Token definitions for the Tongdaxin formula lexer."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class TokenType(str, Enum):
    """All token types emitted by :class:`formula_python.lexer.Lexer`."""

    # Literals
    NUMBER = "NUMBER"
    STRING = "STRING"
    EXTERNAL_REFERENCE = "EXTERNAL_REFERENCE"
    IDENTIFIER = "IDENTIFIER"

    # Operators
    PLUS = "PLUS"
    MINUS = "MINUS"
    MULTIPLY = "MULTIPLY"
    DIVIDE = "DIVIDE"

    # Comparison operators
    GT = "GT"
    LT = "LT"
    GTE = "GTE"
    LTE = "LTE"
    EQ = "EQ"
    NEQ = "NEQ"

    # Logical operators
    AND = "AND"
    OR = "OR"

    # Punctuation
    LPAREN = "LPAREN"
    RPAREN = "RPAREN"
    COMMA = "COMMA"
    SEMICOLON = "SEMICOLON"
    COLON = "COLON"

    # Assignment
    ASSIGN = "ASSIGN"

    # Keywords
    IF = "IF"

    # Chart/style attributes
    COLOR = "COLOR"
    LINETHICK = "LINETHICK"
    DOTLINE = "DOTLINE"
    STICK = "STICK"

    # Special
    HASH = "HASH"
    NEWLINE = "NEWLINE"
    EOF = "EOF"


@dataclass(frozen=True)
class Token:
    """A single lexical token with 1-indexed source position."""

    type: TokenType
    value: str
    line: int
    column: int

    def __repr__(self) -> str:  # pragma: no cover - mirrors __str__ for debugging
        return str(self)

    def __str__(self) -> str:
        return f"Token({self.type.value}, {self.value!r}, {self.line}:{self.column})"
