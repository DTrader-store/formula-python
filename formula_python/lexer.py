"""Lexer for Tongdaxin/TDX formula source."""

from __future__ import annotations

from .errors import LexerError
from .tokens import Token, TokenType


class Lexer:
    """Convert formula source code into a stream of tokens.

    The implementation intentionally mirrors the sibling ``formula-go`` lexer:
    Chinese identifiers are accepted through Python's Unicode identifier rules,
    single-quoted strings are ordinary ``STRING`` literals, and double-quoted
    strings are marked as ``EXTERNAL_REFERENCE`` literals for TDX indicator refs.
    """

    def __init__(self, source: str) -> None:
        self.source = source
        self.pos = 0
        self.line = 1
        self.column = 1
        self.tokens: list[Token] = []

    def tokenize(self) -> list[Token]:
        """Tokenize the entire source and append an EOF token."""

        while not self._is_at_end():
            self._scan_token()
        self._add_token(TokenType.EOF, "")
        return self.tokens

    def _scan_token(self) -> None:
        while not self._is_at_end() and self._is_space(self._peek()) and self._peek() != "\n":
            self._advance()

        if self._is_at_end():
            return

        ch = self._peek()

        if ch == "\n":
            self._add_token(TokenType.NEWLINE, "\n")
            self._advance()
            self.line += 1
            self.column = 1
            return

        if ch.isdigit():
            self._scan_number()
            return

        if ch in ("'", '"'):
            self._scan_string()
            return

        if self._is_identifier_start(ch):
            self._scan_identifier()
            return

        self._scan_operator()

    def _scan_number(self) -> None:
        start = self.pos
        start_col = self.column

        while not self._is_at_end() and self._peek().isdigit():
            self._advance()

        if not self._is_at_end() and self._peek() == ".":
            self._advance()
            while not self._is_at_end() and self._peek().isdigit():
                self._advance()

        if not self._is_at_end() and self._peek() in ("e", "E"):
            self._advance()
            if not self._is_at_end() and self._peek() in ("+", "-"):
                self._advance()
            while not self._is_at_end() and self._peek().isdigit():
                self._advance()

        self.tokens.append(Token(TokenType.NUMBER, self.source[start:self.pos], self.line, start_col))

    def _scan_string(self) -> None:
        quote = self._advance()
        start = self.pos
        start_col = self.column - 1

        while not self._is_at_end() and self._peek() != quote:
            if self._peek() == "\n":
                raise LexerError("unterminated string", self.line, start_col, quote)
            self._advance()

        if self._is_at_end():
            raise LexerError("unterminated string", self.line, start_col, quote)

        value = self.source[start:self.pos]
        self._advance()
        token_type = TokenType.EXTERNAL_REFERENCE if quote == '"' else TokenType.STRING
        self.tokens.append(Token(token_type, value, self.line, start_col))

    def _scan_identifier(self) -> None:
        start = self.pos
        start_col = self.column

        while not self._is_at_end() and self._is_identifier_part(self._peek()):
            self._advance()

        value = self.source[start:self.pos]
        self.tokens.append(Token(self._keyword_type(value.upper()), value, self.line, start_col))

    def _scan_operator(self) -> None:
        start_col = self.column
        ch = self._advance()

        if ch == "+":
            self._add_token(TokenType.PLUS, "+")
        elif ch == "-":
            self._add_token(TokenType.MINUS, "-")
        elif ch == "*":
            self._add_token(TokenType.MULTIPLY, "*")
        elif ch == "/":
            self._add_token(TokenType.DIVIDE, "/")
        elif ch == "(":
            self._add_token(TokenType.LPAREN, "(")
        elif ch == ")":
            self._add_token(TokenType.RPAREN, ")")
        elif ch == ",":
            self._add_token(TokenType.COMMA, ",")
        elif ch == ";":
            self._add_token(TokenType.SEMICOLON, ";")
        elif ch == ":":
            if not self._is_at_end() and self._peek() == "=":
                self._advance()
                self._add_token(TokenType.ASSIGN, ":=")
            else:
                self._add_token(TokenType.COLON, ":")
        elif ch == ">":
            if not self._is_at_end() and self._peek() == "=":
                self._advance()
                self._add_token(TokenType.GTE, ">=")
            else:
                self._add_token(TokenType.GT, ">")
        elif ch == "<":
            if not self._is_at_end() and self._peek() == "=":
                self._advance()
                self._add_token(TokenType.LTE, "<=")
            elif not self._is_at_end() and self._peek() == ">":
                self._advance()
                self._add_token(TokenType.NEQ, "<>")
            else:
                self._add_token(TokenType.LT, "<")
        elif ch == "=":
            if not self._is_at_end() and self._peek() == "=":
                self._advance()
                self._add_token(TokenType.EQ, "==")
            else:
                self._add_token(TokenType.EQ, "=")
        elif ch == "!":
            if not self._is_at_end() and self._peek() == "=":
                self._advance()
                self._add_token(TokenType.NEQ, "!=")
            else:
                raise LexerError("unexpected character", self.line, start_col, ch)
        elif ch == "#":
            self._add_token(TokenType.HASH, "#")
        else:
            raise LexerError(f"unexpected character: {ch}", self.line, start_col, ch)

    @staticmethod
    def _keyword_type(upper: str) -> TokenType:
        keywords = {
            "IF": TokenType.IF,
            "AND": TokenType.AND,
            "OR": TokenType.OR,
            "DOTLINE": TokenType.DOTLINE,
            "STICK": TokenType.STICK,
        }
        if upper in keywords:
            return keywords[upper]
        if upper.startswith("COLOR"):
            return TokenType.COLOR
        if upper.startswith("LINETHICK"):
            return TokenType.LINETHICK
        return TokenType.IDENTIFIER

    @staticmethod
    def _is_identifier_start(ch: str) -> bool:
        return ch == "_" or ch.isalpha()

    @classmethod
    def _is_identifier_part(cls, ch: str) -> bool:
        return cls._is_identifier_start(ch) or ch.isdigit()

    @staticmethod
    def _is_space(ch: str) -> bool:
        return ch in (" ", "\t", "\r")

    def _peek(self) -> str:
        if self._is_at_end():
            return ""
        return self.source[self.pos]

    def _advance(self) -> str:
        if self._is_at_end():
            return ""
        ch = self.source[self.pos]
        self.pos += 1
        self.column += 1
        return ch

    def _is_at_end(self) -> bool:
        return self.pos >= len(self.source)

    def _add_token(self, token_type: TokenType, value: str) -> None:
        self.tokens.append(Token(token_type, value, self.line, self.column - len(value)))


def tokenize(source: str) -> list[Token]:
    """Tokenize ``source`` using :class:`Lexer`."""

    return Lexer(source).tokenize()
