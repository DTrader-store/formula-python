import unittest

from formula_python import Lexer, LexerError, TokenType, tokenize


class LexerTests(unittest.TestCase):
    def assert_token_types(self, source, expected):
        self.assertEqual([token.type for token in tokenize(source)], expected)

    def test_simple_tokens(self):
        cases = [
            ("+ - * /", [TokenType.PLUS, TokenType.MINUS, TokenType.MULTIPLY, TokenType.DIVIDE, TokenType.EOF]),
            ("> < >= <= = <> != ==", [
                TokenType.GT,
                TokenType.LT,
                TokenType.GTE,
                TokenType.LTE,
                TokenType.EQ,
                TokenType.NEQ,
                TokenType.NEQ,
                TokenType.EQ,
                TokenType.EOF,
            ]),
            ("(a, b)", [TokenType.LPAREN, TokenType.IDENTIFIER, TokenType.COMMA, TokenType.IDENTIFIER, TokenType.RPAREN, TokenType.EOF]),
            ("x := 10", [TokenType.IDENTIFIER, TokenType.ASSIGN, TokenType.NUMBER, TokenType.EOF]),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assert_token_types(source, expected)

    def test_numbers(self):
        cases = [
            ("123", "123"),
            ("123.456", "123.456"),
            ("1.23e10", "1.23e10"),
            ("1.23e-5", "1.23e-5"),
        ]
        for source, value in cases:
            with self.subTest(source=source):
                tokens = tokenize(source)
                self.assertEqual(tokens[0].type, TokenType.NUMBER)
                self.assertEqual(tokens[0].value, value)

    def test_identifiers_and_keywords(self):
        cases = [
            ("price", TokenType.IDENTIFIER),
            ("CLOSE", TokenType.IDENTIFIER),
            ("MA5", TokenType.IDENTIFIER),
            ("_temp", TokenType.IDENTIFIER),
            ("阻力1", TokenType.IDENTIFIER),
            ("IF", TokenType.IF),
            ("AND", TokenType.AND),
            ("OR", TokenType.OR),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assertEqual(tokenize(source)[0].type, expected)

    def test_formula_token_streams(self):
        cases = [
            (
                "MA5 := MA(CLOSE, 5)",
                [TokenType.IDENTIFIER, TokenType.ASSIGN, TokenType.IDENTIFIER, TokenType.LPAREN, TokenType.IDENTIFIER, TokenType.COMMA, TokenType.NUMBER, TokenType.RPAREN, TokenType.EOF],
            ),
            (
                "x := (a + b) * c",
                [TokenType.IDENTIFIER, TokenType.ASSIGN, TokenType.LPAREN, TokenType.IDENTIFIER, TokenType.PLUS, TokenType.IDENTIFIER, TokenType.RPAREN, TokenType.MULTIPLY, TokenType.IDENTIFIER, TokenType.EOF],
            ),
            (
                "CLOSE > MA5",
                [TokenType.IDENTIFIER, TokenType.GT, TokenType.IDENTIFIER, TokenType.EOF],
            ),
            (
                "DIF:EMA(CLOSE,12),COLORWHITE,LINETHICK2",
                [TokenType.IDENTIFIER, TokenType.COLON, TokenType.IDENTIFIER, TokenType.LPAREN, TokenType.IDENTIFIER, TokenType.COMMA, TokenType.NUMBER, TokenType.RPAREN, TokenType.COMMA, TokenType.COLOR, TokenType.COMMA, TokenType.LINETHICK, TokenType.EOF],
            ),
            (
                '"MACD.DIF#WEEK"',
                [TokenType.EXTERNAL_REFERENCE, TokenType.EOF],
            ),
            (
                "'UP'",
                [TokenType.STRING, TokenType.EOF],
            ),
        ]
        for source, expected in cases:
            with self.subTest(source=source):
                self.assert_token_types(source, expected)

    def test_newlines(self):
        tokens = tokenize("a := 1\nb := 2")
        self.assertEqual(
            [token.type for token in tokens],
            [TokenType.IDENTIFIER, TokenType.ASSIGN, TokenType.NUMBER, TokenType.NEWLINE, TokenType.IDENTIFIER, TokenType.ASSIGN, TokenType.NUMBER, TokenType.EOF],
        )
        self.assertEqual(tokens[0].line, 1)
        self.assertEqual(tokens[4].line, 2)

    def test_errors(self):
        for source in ["@", '"MACD.DIF', "!"]:
            with self.subTest(source=source):
                with self.assertRaises(LexerError):
                    Lexer(source).tokenize()

    def test_whitespace(self):
        self.assert_token_types("  a   +   b  ", [TokenType.IDENTIFIER, TokenType.PLUS, TokenType.IDENTIFIER, TokenType.EOF])


if __name__ == "__main__":
    unittest.main()
