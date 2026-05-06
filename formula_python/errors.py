"""Error types for formula parsing and execution."""

from __future__ import annotations


class FormulaError(Exception):
    """Base error for formula-related failures."""


class LexerError(FormulaError):
    """Raised when tokenization fails."""

    def __init__(self, message: str, line: int, column: int, char: str = "") -> None:
        self.line = line
        self.column = column
        self.char = char
        char_part = f" (char: {char})" if char else ""
        super().__init__(f"Lexer error at line {line}, column {column}: {message}{char_part}")


class ParserError(FormulaError):
    """Raised when parsing fails."""

    def __init__(self, message: str, line: int, column: int) -> None:
        self.line = line
        self.column = column
        super().__init__(f"Parser error at line {line}, column {column}: {message}")


class FormulaRuntimeError(FormulaError):
    """Raised when formula execution fails."""

    def __init__(self, message: str) -> None:
        self.message = message
        super().__init__(f"Runtime error: {message}")


RuntimeError = FormulaRuntimeError
