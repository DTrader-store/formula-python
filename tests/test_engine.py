import math
import unittest

from formula_python import FormulaEngine, FunctionRegistry, MarketData, RuntimeError


EXPECTED_BUILTINS = [
    "ABS", "ACOS", "ASIN", "ATAN", "AVEDEV", "BARSCOUNT", "BARSLAST", "BARSLASTCOUNT",
    "BARSSINCE", "BARSTATUS", "BETA", "BETWEEN", "CEILING", "CONST", "COS", "COUNT",
    "COVAR", "CROSS", "CURRBARSCOUNT", "DEVSQ", "DMA", "DOWNNDAY", "DRAWBAND",
    "DRAWICON", "DRAWKLINE", "DRAWLINE", "DRAWNULL", "DRAWNUMBER", "DRAWTEXT", "EMA",
    "EVERY", "EXIST", "EXISTR", "EXP", "FILTER", "FLOOR", "FORCAST", "FRACPART",
    "HHV", "HHVBARS", "IF", "IFF", "IFN", "INTPART", "ISLASTBAR", "LAST", "LLV",
    "LLVBARS", "LN", "LOG", "LONGCROSS", "MA", "MAX", "MIN", "MOD", "NDAY", "NOT",
    "POLYLINE", "POW", "RANGE", "REF", "REFV", "REFX", "REFXV", "RELATE", "ROUND",
    "ROUND2", "SIGN", "SIN", "SLOPE", "SMA", "SQRT", "STD", "STDDEV", "STDP",
    "STICKLINE", "SUM", "SUMBARS", "TAN", "TOTALBARSCOUNT", "UPNDAY", "VALUEWHEN",
    "VAR", "VARP", "WMA",
]


def create_test_data():
    return [
        MarketData(100, 105, 107, 99, 1000, 100000),
        MarketData(105, 103, 108, 102, 1100, 110000),
        MarketData(103, 107, 109, 101, 1200, 120000),
        MarketData(107, 110, 112, 106, 1300, 130000),
        MarketData(110, 108, 113, 107, 1400, 140000),
        MarketData(108, 111, 114, 107, 1500, 150000),
        MarketData(111, 109, 115, 108, 1600, 160000),
        MarketData(109, 112, 116, 108, 1700, 170000),
        MarketData(112, 115, 117, 110, 1800, 180000),
        MarketData(115, 113, 118, 112, 1900, 190000),
    ]


def outputs_by_name(result):
    return {output.name: output.data for output in result.outputs}


def assert_close(testcase, got, want):
    if math.isnan(want):
        testcase.assertTrue(math.isnan(got), f"expected NaN, got {got}")
    else:
        testcase.assertAlmostEqual(got, want, places=4)


def assert_series(testcase, got, want):
    testcase.assertEqual(len(got), len(want))
    for i, expected in enumerate(want):
        with testcase.subTest(index=i):
            assert_close(testcase, got[i], expected)


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.engine = FormulaEngine()
        self.data = create_test_data()

    def run_formula(self, formula):
        return self.engine.run(formula, self.data)

    def test_registry_has_formula_go_85_builtins(self):
        names = FunctionRegistry().names()
        self.assertEqual(len(names), 85)
        self.assertEqual(names, EXPECTED_BUILTINS)

    def test_simple_expression_and_market_aliases(self):
        result = self.run_formula("CLOSE")
        self.assertEqual(len(result.outputs), 1)
        self.assertEqual(result.outputs[0].name, "CLOSE")
        assert_series(self, result.outputs[0].data, [105, 103, 107, 110, 108, 111, 109, 112, 115, 113])

        result = self.run_formula("RANGE_VALUE: H - L\nTURNOVER: VOL + V + AMO * 0\nOPEN_ALIAS: O")
        outputs = outputs_by_name(result)
        assert_series(self, outputs["RANGE_VALUE"], [8, 6, 8, 6, 6, 7, 7, 8, 7, 6])
        assert_series(self, outputs["TURNOVER"], [2000, 2200, 2400, 2600, 2800, 3000, 3200, 3400, 3600, 3800])
        assert_series(self, outputs["OPEN_ALIAS"], [100, 105, 103, 107, 110, 108, 111, 109, 112, 115])

    def test_ma_ref_hhv_llv_and_multiple_statements(self):
        result = self.run_formula("MA5 := MA(CLOSE, 5)\nPREV_CLOSE := REF(CLOSE, 1)\nHIGHEST := HHV(HIGH, 5)\nLOWEST := LLV(LOW, 5)")
        outputs = outputs_by_name(result)
        assert_series(self, outputs["MA5"][:5], [math.nan, math.nan, math.nan, math.nan, (105 + 103 + 107 + 110 + 108) / 5])
        assert_series(self, outputs["PREV_CLOSE"], [math.nan, 105, 103, 107, 110, 108, 111, 109, 112, 115])
        assert_series(self, outputs["HIGHEST"][4:], [113, 114, 115, 116, 117, 118])
        assert_series(self, outputs["LOWEST"][4:], [99, 101, 101, 106, 107, 107])

    def test_core_extended_series_functions(self):
        formula = """
            UP := C > O
            SUM_VALUE: SUM(C, 3)
            STD_VALUE: STD(C, 3)
            VAR_VALUE: VAR(C, 3)
            AVEDEV_VALUE: AVEDEV(C, 3)
            WMA_VALUE: WMA(C, 3)
            COUNT_VALUE: COUNT(UP, 3)
            EVERY_VALUE: EVERY(UP, 2)
            EXIST_VALUE: EXIST(UP, 2)
            BARSLAST_VALUE: BARSLAST(UP)
            FILTER_VALUE: FILTER(UP, 3)
            BETWEEN_VALUE: BETWEEN(C, 105, 112)
        """
        outputs = outputs_by_name(self.run_formula(formula))
        assert_series(self, outputs["SUM_VALUE"], [math.nan, math.nan, 315, 320, 325, 329, 328, 332, 336, 340])
        assert_series(self, outputs["STD_VALUE"], [math.nan, math.nan, 1.6329931619, 2.8674417557, 1.2472191289, 1.2472191289, 1.2472191289, 1.2472191289, 2.4494897428, 1.2472191289])
        assert_series(self, outputs["VAR_VALUE"], [math.nan, math.nan, 2.6666666667, 8.2222222222, 1.5555555556, 1.5555555556, 1.5555555556, 1.5555555556, 6, 1.5555555556])
        assert_series(self, outputs["AVEDEV_VALUE"], [math.nan, math.nan, 1.3333333333, 2.4444444444, 1.1111111111, 1.1111111111, 1.1111111111, 1.1111111111, 2, 1.1111111111])
        assert_series(self, outputs["WMA_VALUE"], [math.nan, math.nan, 105.3333333333, 107.8333333333, 108.5, 109.8333333333, 109.5, 110.8333333333, 113, 113.5])
        assert_series(self, outputs["COUNT_VALUE"], [math.nan, math.nan, 2, 2, 2, 2, 1, 2, 2, 2])
        assert_series(self, outputs["EVERY_VALUE"], [0, 0, 0, 1, 0, 0, 0, 0, 1, 0])
        assert_series(self, outputs["EXIST_VALUE"], [0, 1, 1, 1, 1, 1, 1, 1, 1, 1])
        assert_series(self, outputs["BARSLAST_VALUE"], [0, 1, 0, 0, 1, 0, 1, 0, 0, 1])
        assert_series(self, outputs["FILTER_VALUE"], [1, 0, 0, 1, 0, 0, 0, 1, 0, 0])
        assert_series(self, outputs["BETWEEN_VALUE"], [1, 0, 1, 1, 1, 1, 1, 1, 0, 0])

    def test_sma_dma_const_valuewhen_and_bar_functions(self):
        formula = """
            UP := C > O
            SMA3: SMA(C, 3, 1)
            DYNAMIC: DMA(C, 0.5)
            FINAL_CLOSE: CONST(C)
            LAST_UP_CLOSE: VALUEWHEN(UP, C)
            BAR_COUNT: BARSCOUNT(C)
            SINCE: BARSSINCE(UP)
            LAST_COUNT: BARSLASTCOUNT(UP)
            HH: HHVBARS(H, 5)
            LL: LLVBARS(L, 5)
            CURR: CURRBARSCOUNT()
            TOTAL: TOTALBARSCOUNT()
            LAST_BAR: ISLASTBAR()
            STATUS: BARSTATUS()
            SUM_BARS: SUMBARS(VOL, 2500)
        """
        outputs = outputs_by_name(self.run_formula(formula))
        assert_series(self, outputs["SMA3"][:5], [105, 104.3333333333, 105.2222222222, 106.8148148148, 107.2098765432])
        assert_series(self, outputs["DYNAMIC"], [105, 104, 105.5, 107.75, 107.875, 109.4375, 109.21875, 110.609375, 112.8046875, 112.90234375])
        assert_series(self, outputs["FINAL_CLOSE"], [113] * 10)
        assert_series(self, outputs["LAST_UP_CLOSE"], [105, 105, 107, 110, 110, 111, 111, 112, 115, 115])
        assert_series(self, outputs["BAR_COUNT"], [1, 2, 3, 4, 5, 6, 7, 8, 9, 10])
        assert_series(self, outputs["SINCE"], [0, 1, 2, 3, 4, 5, 6, 7, 8, 9])
        assert_series(self, outputs["LAST_COUNT"], [1, 0, 1, 2, 0, 1, 0, 1, 2, 0])
        assert_series(self, outputs["HH"], [math.nan, math.nan, math.nan, math.nan, 0, 0, 0, 0, 0, 0])
        assert_series(self, outputs["LL"], [math.nan, math.nan, math.nan, math.nan, 4, 3, 4, 4, 3, 4])
        assert_series(self, outputs["CURR"], [10, 9, 8, 7, 6, 5, 4, 3, 2, 1])
        assert_series(self, outputs["TOTAL"], [10] * 10)
        assert_series(self, outputs["LAST_BAR"], [0, 0, 0, 0, 0, 0, 0, 0, 0, 1])
        assert_series(self, outputs["STATUS"], [1, 2, 2, 2, 2, 2, 2, 2, 2, 3])
        assert_series(self, outputs["SUM_BARS"], [math.nan, math.nan, 3, 2, 2, 2, 2, 2, 2, 2])

    def test_logic_reference_and_stat_regression_functions(self):
        formula = """
            UP := C > O
            NOT_UP: NOT(UP)
            UP2: UPNDAY(C, 2)
            DOWN2: DOWNNDAY(C, 2)
            ABOVE2: NDAY(C, O, 2)
            LAST_UP: LAST(UP, 2, 1)
            EXISTR_UP: EXISTR(UP, 2, 1)
            LONG: LONGCROSS(C, O, 1)
            IF_ALIAS: IFF(UP, H, L)
            INVERSE_IF: IFN(UP, H, L)
            PAST: REFV(C, 1)
            FUTURE: REFX(C, 1)
            FUTURE_V: REFXV(C, 2)
            DEV: DEVSQ(C, 3)
            FORECAST_VALUE: FORCAST(C, 3)
            SLOPE_VALUE: SLOPE(C, 3)
            STDP_VALUE: STDP(C, 3)
            STDDEV_VALUE: STDDEV(C, 3)
            VARP_VALUE: VARP(C, 3)
            COV_VALUE: COVAR(C, O, 3)
            REL_VALUE: RELATE(C, O, 3)
            BETA_VALUE: BETA(C, O, 3)
        """
        outputs = outputs_by_name(self.run_formula(formula))
        assert_series(self, outputs["NOT_UP"], [0, 1, 0, 0, 1, 0, 1, 0, 0, 1])
        assert_series(self, outputs["UP2"], [0, 0, 0, 1, 0, 0, 0, 0, 1, 0])
        assert_series(self, outputs["DOWN2"], [0] * 10)
        assert_series(self, outputs["ABOVE2"], [0, 0, 0, 1, 0, 0, 0, 0, 1, 0])
        assert_series(self, outputs["LAST_UP"], [0, 0, 0, 0, 1, 0, 0, 0, 0, 1])
        assert_series(self, outputs["EXISTR_UP"], [0, 0, 1, 1, 1, 1, 1, 1, 1, 1])
        assert_series(self, outputs["LONG"], [0, 0, 1, 0, 0, 1, 0, 1, 0, 0])
        assert_series(self, outputs["IF_ALIAS"], [107, 102, 109, 112, 107, 114, 108, 116, 117, 112])
        assert_series(self, outputs["INVERSE_IF"], [99, 108, 101, 106, 113, 107, 115, 108, 110, 118])
        assert_series(self, outputs["PAST"], [math.nan, 105, 103, 107, 110, 108, 111, 109, 112, 115])
        assert_series(self, outputs["FUTURE"], [103, 107, 110, 108, 111, 109, 112, 115, 113, math.nan])
        assert_series(self, outputs["FUTURE_V"], [107, 110, 108, 111, 109, 112, 115, 113, math.nan, math.nan])
        assert_close(self, outputs["DEV"][2], 8)
        assert_close(self, outputs["FORECAST_VALUE"][2], 106)
        assert_close(self, outputs["SLOPE_VALUE"][2], 1)
        assert_close(self, outputs["STDP_VALUE"][2], 1.6329931619)
        assert_close(self, outputs["STDDEV_VALUE"][2], 2)
        assert_close(self, outputs["VARP_VALUE"][2], 2.6666666667)
        assert_close(self, outputs["COV_VALUE"][2], -1.3333333333)
        assert_close(self, outputs["REL_VALUE"][2], -0.3973597071)
        assert_close(self, outputs["BETA_VALUE"][2], -0.3157894737)

    def test_scalar_math_trig_functions(self):
        formula = """
            MAX_VALUE: MAX(2, 3)
            MIN_VALUE: MIN(2, 3)
            ABS_VALUE: ABS(-5)
            SQRT_VALUE: SQRT(9)
            POW_VALUE: POW(2, 3)
            EXP_VALUE: EXP(0)
            LN_VALUE: LN(EXP(1))
            LOG_VALUE: LOG(100)
            MOD_VALUE: MOD(10, 3)
            CEILING_VALUE: CEILING(1.2)
            FLOOR_VALUE: FLOOR(1.8)
            INTPART_VALUE: INTPART(-1.8)
            FRACPART_VALUE: FRACPART(1.25)
            ROUND_VALUE: ROUND(1.5)
            ROUND2_VALUE: ROUND2(1.234, 2)
            SIGN_VALUE: SIGN(-5)
            SIN_VALUE: SIN(0)
            COS_VALUE: COS(0)
            TAN_VALUE: TAN(0)
            ASIN_VALUE: ASIN(0)
            ACOS_VALUE: ACOS(1)
            ATAN_VALUE: ATAN(0)
        """
        variables = self.run_formula(formula).variables
        expected = {
            "MAX_VALUE": 3, "MIN_VALUE": 2, "ABS_VALUE": 5, "SQRT_VALUE": 3, "POW_VALUE": 8,
            "EXP_VALUE": 1, "LN_VALUE": 1, "LOG_VALUE": 2, "MOD_VALUE": 1, "CEILING_VALUE": 2,
            "FLOOR_VALUE": 1, "INTPART_VALUE": -1, "FRACPART_VALUE": 0.25, "ROUND_VALUE": 2,
            "ROUND2_VALUE": 1.23, "SIGN_VALUE": -1, "SIN_VALUE": 0, "COS_VALUE": 1, "TAN_VALUE": 0,
            "ASIN_VALUE": 0, "ACOS_VALUE": 0, "ATAN_VALUE": 0,
        }
        self.assertEqual(set(variables), set(expected))
        for name, value in expected.items():
            assert_close(self, variables[name], value)

    def test_output_declaration_styles_and_drawing_events(self):
        formula = """
            DIF: EMA(CLOSE, 3), COLORWHITE, LINETHICK2
            DEA: MA(DIF, 3), COLORSTICK, NODRAW
            UP := C > O
            TEXT_MARK := DRAWTEXT(UP, L, 'UP')
            ICON_MARK := DRAWICON(UP, H, 1)
            NUMBER_MARK := DRAWNUMBER(UP, C, C)
            STICK_MARK := STICKLINE(UP, O, C, 2, 0)
        """
        result = self.run_formula(formula)
        self.assertEqual(result.outputs[0].style.color, "WHITE")
        self.assertEqual(result.outputs[0].style.line_width, 2)
        self.assertEqual(result.outputs[1].style.draw_method, "colorstick")
        self.assertTrue(result.outputs[1].style.hidden)
        self.assertEqual(len(result.drawings), 24)
        self.assertEqual(result.drawings[0].function, "DRAWTEXT")
        self.assertEqual(result.drawings[0].bar_index, 0)
        self.assertEqual(result.drawings[0].text, "UP")
        self.assertEqual(result.drawings[0].values["price"], 99)
        self.assertEqual(result.drawings[6].function, "DRAWICON")
        self.assertEqual(result.drawings[12].function, "DRAWNUMBER")
        self.assertEqual(result.drawings[18].function, "STICKLINE")

    def test_drawing_payload_functions(self):
        formula = """
            LINE_MARK := DRAWLINE(BARSTATUS() = 1, L, ISLASTBAR(), H, 0)
            POLY_MARK := POLYLINE(C > O, C)
            BAND_MARK := DRAWBAND(H, 1, L, 2)
            KLINE_MARK := DRAWKLINE(H, O, L, C)
        """
        result = self.run_formula(formula)
        self.assertEqual(len(result.drawings), 27)
        line = result.drawings[0]
        self.assertEqual(line.function, "DRAWLINE")
        self.assertEqual(line.values["startBar"], 0)
        self.assertEqual(line.values["endBar"], 9)
        band = result.drawings[7]
        self.assertEqual(band.function, "DRAWBAND")
        self.assertEqual(band.values["upper"], 107)
        kline = result.drawings[17]
        self.assertEqual(kline.function, "DRAWKLINE")
        self.assertEqual(kline.values["open"], 100)

    def test_runtime_errors(self):
        cases = [
            ("X: UNKNOWN_VAR", "undefined variable: UNKNOWN_VAR"),
            ("X: NO_SUCH_FUNC(C)", "undefined function: NO_SUCH_FUNC"),
            ('X: "MACD.DIF#WEEK"', "undefined external reference: MACD.DIF#WEEK"),
            ("X: 1 / 0", "division by zero"),
            ("X: MA(C, 11)", "MA period must be between 1 and 10"),
            ("X: REF(C)", "REF requires 2 arguments"),
            ("X: MA(1, 2)", "MA first argument must be an array"),
            ("X: ABS('UP')", "ABS argument must be numeric"),
            ("X := DRAWTEXT(1, C, 'UP')", "DRAWTEXT first argument must be an array"),
        ]
        for formula, message in cases:
            with self.subTest(formula=formula):
                with self.assertRaises(RuntimeError) as ctx:
                    self.run_formula(formula)
                self.assertIn(message, str(ctx.exception))


if __name__ == "__main__":
    unittest.main()
