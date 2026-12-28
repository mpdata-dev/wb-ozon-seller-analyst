import subprocess
import sys
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "seller-analyst" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import days

USUAL_PRICE = 1000


def day(number, units, price=USUAL_PRICE, opens=300):
    return {
        "day": f"2026-11-{number:02}",
        "opens": opens,
        "carts": units * 3,
        "units": units,
        "money": units * price,
    }


def describe(units_by_day, prices=(USUAL_PRICE,) * 7):
    past = {"opens": 2100, "carts": 210, "units": 70, "money": 70 * USUAL_PRICE}
    week = [day(16 + n, units, price) for n, (units, price) in enumerate(zip(units_by_day, prices))]
    return days.describe(past, week, 7)


class DescribeTest(unittest.TestCase):
    def test_finds_the_day_and_splits_numbers_there(self):
        result = describe([10, 11, 5, 4, 5, 6, 5])
        self.assertEqual(result["перелом"], "2026-11-18")
        self.assertEqual(result["в день 2026-11-09 – 2026-11-17"]["штуки"], 10.1)
        self.assertEqual(result["в день 2026-11-18 – 2026-11-22"]["штуки"], 5.0)
        self.assertEqual(result["меньше в день на"]["штуки"], 5.1)

    def test_drop_from_the_first_day_may_have_started_earlier(self):
        self.assertIn("когда началось", describe([5, 5, 6, 5, 4, 5, 5]))

    def test_ordinary_wobble_is_not_a_break(self):
        self.assertEqual(describe([10, 9, 11, 10, 9, 10, 9])["перелом"], "за эту неделю не виден")

    def test_steady_fall_has_no_single_day(self):
        result = describe([10, 9, 8, 7, 6, 5, 4])
        self.assertIn("с каждым днём", result["перелом"])
        self.assertEqual(result["2026-11-22"]["штуки"], 4.0)

    def test_sold_out_product_does_not_crash(self):
        result = describe([10, 10, 10, 0, 0, 0, 0])
        self.assertEqual(result["перелом"], "2026-11-19")
        self.assertEqual(len(result["дни без заказов"]), 4)

    def test_profit_limit_is_where_both_prices_earn_the_same(self):
        prices = [1000, 1000, 1300, 1300, 1300, 1300, 1300]
        result = describe([10, 10, 6, 6, 6, 6, 6], prices)
        limit = result[
            "новая цена выгоднее, только если со штуки по старой зарабатывали меньше, руб"
        ]
        self.assertEqual(10 * limit, 6 * (limit + 300))

    def test_cheaper_price_has_no_profit_limit(self):
        result = describe([10, 10, 10, 10, 10, 10, 10], [1000] * 3 + [600] * 4)
        self.assertEqual(result["перелом"], "2026-11-19")
        self.assertFalse([key for key in result if "выгоднее" in key])


class CommandLineTest(unittest.TestCase):
    def test_explains_missing_past_week(self):
        command = [sys.executable, SCRIPTS / "days.py"]
        table = "1;2026-11-16;590;53;14;30660"
        done = subprocess.run(command, check=False, input=table, capture_output=True, text=True)
        self.assertIn("раньше", done.stderr)


if __name__ == "__main__":
    unittest.main()
