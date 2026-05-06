import unittest

from formula_python import (
    BinaryExpression,
    ExpressionStatement,
    FormulaEngine,
    FunctionCall,
    Identifier,
    Lexer,
    NumberLiteral,
    OutputDeclaration,
    Parser,
    ParserError,
    StringLiteral,
    UnaryExpression,
    VariableDeclaration,
    parse_formula,
)


def parse(source):
    return Parser(Lexer(source).tokenize()).parse()


class ParserTests(unittest.TestCase):
    def test_simple_expressions(self):
        for source in ["42", "CLOSE", "1 + 2", "5 - 3", "4 * 5", "10 / 2"]:
            with self.subTest(source=source):
                program = parse(source)
                self.assertGreaterEqual(len(program.body), 1)
                self.assertIsInstance(program.body[0], ExpressionStatement)

    def test_variable_declaration(self):
        program = parse("MA5 := MA(CLOSE, 5)")
        self.assertEqual(len(program.body), 1)
        var_decl = program.body[0]
        self.assertIsInstance(var_decl, VariableDeclaration)
        self.assertEqual(var_decl.name, "MA5")
        self.assertIsInstance(var_decl.value, FunctionCall)
        self.assertEqual(var_decl.value.name, "MA")
        self.assertEqual(len(var_decl.value.arguments), 2)

    def test_variable_declaration_ignores_tdx_style_suffix(self):
        program = parse("阻力2 := MA(REF(HHV(H,15*Z1),1),M1), COLORCYAN;")
        self.assertEqual(len(program.body), 1)
        var_decl = program.body[0]
        self.assertIsInstance(var_decl, VariableDeclaration)
        self.assertEqual(var_decl.name, "阻力2")

    def test_output_declaration_with_style(self):
        program = parse("DIF: EMA(CLOSE, 12), COLORWHITE, LINETHICK2, DOTLINE")
        self.assertEqual(len(program.body), 1)
        output = program.body[0]
        self.assertIsInstance(output, OutputDeclaration)
        self.assertEqual(output.name, "DIF")
        self.assertIsNotNone(output.style)
        self.assertEqual(output.style.color, "WHITE")
        self.assertEqual(output.style.line_width, 2)
        self.assertEqual(output.style.line_style, "dotted")

    def test_output_declaration_with_draw_methods_and_hidden(self):
        program = parse("MACD: (DIF - DEA) * 2, COLORSTICK, NODRAW")
        output = program.body[0]
        self.assertIsInstance(output, OutputDeclaration)
        self.assertEqual(output.style.draw_method, "colorstick")
        self.assertTrue(output.style.hidden)

        program = parse("VOL: V, VOLSTICK")
        output = program.body[0]
        self.assertEqual(output.style.draw_method, "volstick")

    def test_precedence(self):
        program = parse("2 + 3 * 4")
        expr = program.body[0].expr
        self.assertIsInstance(expr, BinaryExpression)
        self.assertEqual(expr.operator, "+")
        self.assertIsInstance(expr.right, BinaryExpression)
        self.assertEqual(expr.right.operator, "*")

        program = parse("(2 + 3) * 4")
        expr = program.body[0].expr
        self.assertEqual(expr.operator, "*")
        self.assertEqual(expr.left.operator, "+")

        for source in ["a > b", "a > 5 AND b < 10", "a > 5 OR b < 10"]:
            with self.subTest(source=source):
                self.assertIsInstance(parse(source).body[0], ExpressionStatement)

    def test_function_call(self):
        cases = [
            ("COUNT()", "COUNT", 0),
            ("SUM(prices)", "SUM", 1),
            ("MA(CLOSE, 5)", "MA", 2),
            ("IF(a > b, a, b)", "IF", 3),
        ]
        for source, name, arg_count in cases:
            with self.subTest(source=source):
                expr = parse(source).body[0].expr
                self.assertIsInstance(expr, FunctionCall)
                self.assertEqual(expr.name, name)
                self.assertEqual(len(expr.arguments), arg_count)

    def test_string_literals(self):
        expr = parse('"MACD.DIF#WEEK"').body[0].expr
        self.assertIsInstance(expr, StringLiteral)
        self.assertEqual(expr.value, "MACD.DIF#WEEK")
        self.assertTrue(expr.external)

        expr = parse("'UP'").body[0].expr
        self.assertIsInstance(expr, StringLiteral)
        self.assertEqual(expr.value, "UP")
        self.assertFalse(expr.external)

    def test_unary_expression(self):
        expr = parse("-5").body[0].expr
        self.assertIsInstance(expr, UnaryExpression)
        self.assertEqual(expr.operator, "-")
        self.assertIsInstance(expr.operand, NumberLiteral)

    def test_multiple_statements(self):
        program = parse(
            """
            MA5 := MA(CLOSE, 5)
            MA10 := MA(CLOSE, 10)
            CROSS(MA5, MA10)
            """
        )
        self.assertEqual(len(program.body), 3)

    def test_public_api(self):
        self.assertIsInstance(parse_formula("CLOSE").body[0].expr, Identifier)
        self.assertIsInstance(FormulaEngine().compile("MA5 := MA(CLOSE, 5)").body[0], VariableDeclaration)

    def test_parser_errors(self):
        for source in ["MA(CLOSE, 5", "1 + )"]:
            with self.subTest(source=source):
                with self.assertRaises(ParserError):
                    parse(source)


if __name__ == "__main__":
    unittest.main()
