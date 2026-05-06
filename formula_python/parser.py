"""Recursive-descent parser for Tongdaxin formula tokens."""

from __future__ import annotations

from typing import Optional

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
from .errors import ParserError
from .lexer import Lexer
from .tokens import Token, TokenType


class Parser:
    """Parse tokens emitted by :class:`formula_python.lexer.Lexer` into an AST."""

    def __init__(self, tokens: list[Token]) -> None:
        self.tokens = tokens
        self.pos = 0
        self.current: Optional[Token] = tokens[0] if tokens else None

    def parse(self) -> Program:
        statements: list[Statement] = []

        while not self._is_at_end():
            if self.current is not None and self.current.type == TokenType.NEWLINE:
                self._advance()
                continue

            stmt = self._parse_statement()
            if stmt is not None:
                statements.append(stmt)

        return Program(statements)

    def _parse_statement(self) -> Statement:
        if (
            self.current is not None
            and self.current.type == TokenType.IDENTIFIER
            and self._peek() is not None
            and self._peek().type == TokenType.ASSIGN
        ):
            return self._parse_variable_declaration()

        if (
            self.current is not None
            and self.current.type == TokenType.IDENTIFIER
            and self._peek() is not None
            and self._peek().type == TokenType.COLON
        ):
            return self._parse_output_declaration()

        expr = self._parse_expression()
        self._consume_statement_terminator()
        return ExpressionStatement(expr)

    def _parse_output_declaration(self) -> OutputDeclaration:
        if self.current is None:
            raise self._error("expected identifier")
        name = self.current.value
        self._advance()

        if self.current is None or self.current.type != TokenType.COLON:
            raise self._error("expected :")
        self._advance()

        value = self._parse_expression()
        style = self._parse_style_suffixes()
        self._consume_statement_terminator()
        return OutputDeclaration(name=name, value=value, style=style)

    def _parse_variable_declaration(self) -> VariableDeclaration:
        if self.current is None:
            raise self._error("expected identifier")
        name = self.current.value
        self._advance()

        if self.current is None or self.current.type != TokenType.ASSIGN:
            raise self._error("expected :=")
        self._advance()

        value = self._parse_expression()
        self._parse_style_suffixes()  # TDX permits output-style suffixes after assignments; ignore metadata.
        self._consume_statement_terminator()
        return VariableDeclaration(name=name, value=value)

    def _parse_expression(self) -> Expression:
        return self._parse_logical_or()

    def _parse_logical_or(self) -> Expression:
        left = self._parse_logical_and()
        while self.current is not None and self.current.type == TokenType.OR:
            self._advance()
            right = self._parse_logical_and()
            left = BinaryExpression(left=left, operator="||", right=right)
        return left

    def _parse_logical_and(self) -> Expression:
        left = self._parse_comparison()
        while self.current is not None and self.current.type == TokenType.AND:
            self._advance()
            right = self._parse_comparison()
            left = BinaryExpression(left=left, operator="&&", right=right)
        return left

    def _parse_comparison(self) -> Expression:
        left = self._parse_additive()
        operators = {
            TokenType.GT: ">",
            TokenType.LT: "<",
            TokenType.GTE: ">=",
            TokenType.LTE: "<=",
            TokenType.EQ: "==",
            TokenType.NEQ: "!=",
        }
        while self.current is not None and self.current.type in operators:
            operator = operators[self.current.type]
            self._advance()
            right = self._parse_additive()
            left = BinaryExpression(left=left, operator=operator, right=right)
        return left

    def _parse_additive(self) -> Expression:
        left = self._parse_multiplicative()
        while self.current is not None and self.current.type in (TokenType.PLUS, TokenType.MINUS):
            operator = "+" if self.current.type == TokenType.PLUS else "-"
            self._advance()
            right = self._parse_multiplicative()
            left = BinaryExpression(left=left, operator=operator, right=right)
        return left

    def _parse_multiplicative(self) -> Expression:
        left = self._parse_unary()
        while self.current is not None and self.current.type in (TokenType.MULTIPLY, TokenType.DIVIDE):
            operator = "*" if self.current.type == TokenType.MULTIPLY else "/"
            self._advance()
            right = self._parse_unary()
            left = BinaryExpression(left=left, operator=operator, right=right)
        return left

    def _parse_unary(self) -> Expression:
        if self.current is not None and self.current.type == TokenType.MINUS:
            self._advance()
            return UnaryExpression(operator="-", operand=self._parse_unary())
        return self._parse_primary()

    def _parse_primary(self) -> Expression:
        if self._is_at_end():
            raise self._error("unexpected end of input")

        if self.current is None:
            raise self._error("unexpected end of input")

        if self.current.type == TokenType.NUMBER:
            return self._parse_number()
        if self.current.type in (TokenType.STRING, TokenType.EXTERNAL_REFERENCE):
            return self._parse_string()
        if self.current.type in (TokenType.IDENTIFIER, TokenType.IF):
            return self._parse_identifier_or_call()
        if self.current.type == TokenType.LPAREN:
            return self._parse_grouped_expression()

        raise self._error(f"unexpected token: {self.current.type.value}")

    def _parse_number(self) -> NumberLiteral:
        if self.current is None:
            raise self._error("expected number")
        text = self.current.value
        try:
            value = float(text)
        except ValueError as exc:
            raise self._error(f"invalid number: {text}") from exc
        self._advance()
        return NumberLiteral(value)

    def _parse_string(self) -> StringLiteral:
        if self.current is None:
            raise self._error("expected string")
        value = self.current.value
        external = self.current.type == TokenType.EXTERNAL_REFERENCE
        self._advance()
        return StringLiteral(value=value, external=external)

    def _parse_identifier_or_call(self) -> Expression:
        if self.current is None:
            raise self._error("expected identifier")
        name = self.current.value
        self._advance()

        if self.current is not None and self.current.type == TokenType.LPAREN:
            return self._parse_function_call(name)

        return Identifier(name)

    def _parse_function_call(self, name: str) -> FunctionCall:
        self._advance()  # consume '('
        args: list[Expression] = []

        while self.current is not None and self.current.type != TokenType.RPAREN and not self._is_at_end():
            args.append(self._parse_expression())

            if self.current is not None and self.current.type == TokenType.COMMA:
                self._advance()
            elif self.current is not None and self.current.type != TokenType.RPAREN:
                raise self._error("expected ',' or ')' in function call")

        if self.current is None or self.current.type != TokenType.RPAREN:
            raise self._error("expected ')' after function arguments")
        self._advance()
        return FunctionCall(name=name, arguments=args)

    def _parse_grouped_expression(self) -> Expression:
        self._advance()
        expr = self._parse_expression()
        if self.current is None or self.current.type != TokenType.RPAREN:
            raise self._error("expected ')' after expression")
        self._advance()
        return expr

    def _parse_style_suffixes(self) -> Optional[DrawingStyle]:
        style: Optional[DrawingStyle] = None

        while self.current is not None and self.current.type == TokenType.COMMA:
            next_token = self._peek()
            if next_token is None or not self._is_style_token(next_token):
                return style

            self._advance()  # consume comma
            if style is None:
                style = DrawingStyle()
            self._apply_style_token(style, self.current)
            self._advance()

        return style

    @staticmethod
    def _is_style_token(token: Optional[Token]) -> bool:
        if token is None:
            return False
        if token.type in (TokenType.COLOR, TokenType.LINETHICK, TokenType.DOTLINE, TokenType.STICK):
            return True
        if token.type == TokenType.IDENTIFIER:
            return token.value.upper() in {"NODRAW", "COLORSTICK", "VOLSTICK"}
        return False

    def _apply_style_token(self, style: DrawingStyle, token: Optional[Token]) -> None:
        if token is None:
            raise self._error("expected style token")

        upper = token.value.upper()
        if token.type == TokenType.COLOR:
            if upper == "COLORSTICK":
                style.draw_method = "colorstick"
                return
            style.color = upper[len("COLOR") :] if upper.startswith("COLOR") and len(upper) > len("COLOR") else upper
            return

        if token.type == TokenType.LINETHICK:
            width_text = upper[len("LINETHICK") :] if upper.startswith("LINETHICK") else ""
            if width_text == "":
                style.line_width = 1
                return
            try:
                style.line_width = int(width_text)
            except ValueError as exc:
                raise self._error(f"invalid line width: {token.value}") from exc
            return

        if token.type == TokenType.DOTLINE:
            style.line_style = "dotted"
            return

        if token.type == TokenType.STICK:
            style.draw_method = upper.lower()
            return

        if token.type == TokenType.IDENTIFIER:
            if upper == "NODRAW":
                style.hidden = True
                return
            if upper in {"COLORSTICK", "VOLSTICK"}:
                style.draw_method = upper.lower()
                return

        raise self._error(f"unexpected style token: {token.value}")

    def _consume_statement_terminator(self) -> None:
        if self.current is not None and self.current.type in (TokenType.SEMICOLON, TokenType.NEWLINE):
            self._advance()

    def _advance(self) -> None:
        if not self._is_at_end():
            self.pos += 1
            if self.pos < len(self.tokens):
                self.current = self.tokens[self.pos]

    def _peek(self) -> Optional[Token]:
        next_pos = self.pos + 1
        if next_pos < len(self.tokens):
            return self.tokens[next_pos]
        return None

    def _is_at_end(self) -> bool:
        return self.current is None or self.current.type == TokenType.EOF

    def _error(self, message: str) -> ParserError:
        if self.current is not None:
            return ParserError(message, self.current.line, self.current.column)
        return ParserError(message, 0, 0)


def parse_formula(source: str) -> Program:
    """Lex and parse formula source into a :class:`Program`."""

    return Parser(Lexer(source).tokenize()).parse()
