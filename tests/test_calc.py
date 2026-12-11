"""책의 계산 예제를 그대로 재현한다."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
import calc  # noqa: E402

EOK = 1e8


class SamsungExample(unittest.TestCase):
    shares = 6_792_669_250

    def test_value_with_lasting_excess_profit(self):
        value = calc.srim(240e12, 0.0879, 0.08)
        self.assertAlmostEqual(value / 1e12, 263.7, delta=0.05)
        self.assertAlmostEqual(value / self.shares, 38_821, delta=2)

    def test_three_price_levels_at_the_end_of_2020(self):
        # 책 가격과 몇 원 차이: 책은 중간값을 반올림해 계산
        for omega, price in ((None, 67_419), (0.9, 51_084), (0.8, 46_418)):
            self.assertAlmostEqual(calc.srim(273e12, 0.1342, 0.08, omega) / self.shares, price, delta=5)


class StiExample(unittest.TestCase):
    def test_prices(self):
        shares = 15_830_000 - 650_157
        self.assertAlmostEqual(calc.srim(1513 * EOK, 0.1522, 0.0805) / EOK, 2860.6, delta=0.5)
        for omega, price in ((None, 18_845), (0.9, 13_530), (0.8, 12_005)):
            self.assertAlmostEqual(calc.srim(1513 * EOK, 0.1522, 0.0805, omega) / shares, price, delta=5)


class OtherRules(unittest.TestCase):
    def test_weighted_roe_when_there_is_no_trend(self):
        roe, how = calc.roe_by_trend([11.75, 14.33, 12.68])
        self.assertAlmostEqual(roe, 13.075, places=3)
        self.assertIn("가중", how)

    def test_last_value_when_there_is_a_trend(self):
        self.assertEqual(calc.roe_by_trend([1, 2, 3])[0], 3)
        self.assertEqual(calc.roe_by_trend([3, 2, 1])[0], 1)

    def test_losses_need_more_to_recover(self):
        self.assertAlmostEqual(calc.geometric_return(100, 100 * 1.5 * 0.5, 2), -0.134, delta=0.001)

    def test_impairment_and_loss_ratio(self):
        self.assertEqual(calc.impairment_ratio(100, 40), 0.6)
        self.assertEqual(calc.loss_ratio(-60, 100), 0.6)
        self.assertEqual(calc.loss_ratio(5, 100), 0)

    def test_implied_roe_inverts_srim(self):
        for omega in (None, 0.9, 0.8):
            pbr = calc.srim(100, 0.2, 0.1, omega) / 100
            self.assertAlmostEqual(calc.implied_roe(pbr, 0.1, omega), 0.2)

    def test_pegr_needs_growth(self):
        self.assertEqual(calc.pegr(20, 20), 1)
        self.assertIsNone(calc.pegr(20, -5))


if __name__ == "__main__":
    unittest.main()
