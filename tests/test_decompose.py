import copy
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "seller-analyst" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import decompose


def counters(opens, units, order_sum, canceled=0):
    return {
        "openCount": opens,
        "cartCount": units * 3,
        "orderCount": units,
        "orderSum": order_sum,
        "cancelCount": canceled,
        "cancelSum": canceled * order_sum / units if units else 0,
    }


def product(nm_id, *weeks, stock=1000):
    return {
        "nmId": nm_id,
        "title": f"Товар {nm_id}",
        "stock": stock,
        "weeks": [counters(*week) for week in weeks],
    }


class DecomposeTest(unittest.TestCase):
    def test_parts_sum_to_change_to_the_kopeck(self):
        periods = [
            ((4200, 168, 367920), (4150, 104, 227760)),
            ((997, 31, 10007.77), (613, 29, 9001.13)),
            ((7, 3, 100), (3, 1, 33.34)),
            ((3000, 150, 45000), (0, 0, 0)),
            ((3000, 150, 45000), (2500, 0, 0)),
        ]
        for past, selected in periods:
            with self.subTest(past=past, selected=selected):
                parts = decompose.decompose(counters(*past), counters(*selected))
                kopecks = sum(round(value * 100) for value in parts.values())
                self.assertEqual(kopecks, round((selected[2] - past[2]) * 100))

    def test_no_shares_without_opens_or_past_sales(self):
        periods = [
            ((0, 40, 40000), (100, 10, 10000)),
            ((100, 40, 40000), (0, 10, 10000)),
            ((0, 0, 0), (100, 10, 10000)),
            ((100, 0, 0), (100, 10, 10000)),
        ]
        for past, selected in periods:
            with self.subTest(past=past, selected=selected):
                self.assertIsNone(decompose.decompose(counters(*past), counters(*selected)))


class CauseTest(unittest.TestCase):
    def find(self, traffic, conversion, price):
        return decompose.find_cause(
            {"переходы": traffic, "заказы на переход": conversion, "цена штуки": price}
        )

    def test_thresholds(self):
        self.assertEqual(self.find(-60, -40, 0)["части"], ["переходы"])
        self.assertEqual(self.find(-59, -41, 0)["части"], ["переходы", "заказы на переход"])
        self.assertEqual(self.find(-40, -30, -30)["вид"], "две")
        self.assertEqual(self.find(-39, -31, -30)["вид"], "смешанная")

    def test_growing_part_is_never_the_cause(self):
        self.assertEqual(self.find(100, -60, -60)["вид"], "смешанная")
        self.assertEqual(self.find(50, -100, 0)["части"], ["заказы на переход"])


class AnalyzeTest(unittest.TestCase):
    def test_verdicts(self):
        cases = {
            "падение": ((1000, 30, 30000), (1000, 20, 20000)),
            "данных мало": ((1000, 29, 29000), (1000, 20, 20000)),
            "падения нет": ((1000, 29, 29000), (1000, 29, 29000)),
        }
        for verdict, periods in cases.items():
            with self.subTest(verdict):
                self.assertEqual(decompose.analyze([product(1, *periods)])["вывод"], verdict)

    def test_ranks_by_rubles_and_drops_small_losses(self):
        result = decompose.analyze(
            [
                product(1, (100, 40, 1000), (100, 0, 0)),
                product(2, (9000, 300, 90000), (9000, 200, 60000)),
                product(3, (9000, 300, 90000), (9000, 260, 78000)),
                product(4, (9000, 300, 90000), (9000, 310, 93000)),
                product(5, (9000, 300, 90000), (9000, 290, 87000)),
            ]
        )
        self.assertEqual([row["nmId"] for row in result["главные товары"]], [2, 3])

    def test_small_product_gets_no_cause(self):
        rows = decompose.analyze(
            [
                product(1, (100, 20, 20000), (100, 5, 5000)),
                product(2, (100, 20, 20000), (100, 20, 20000)),
            ]
        )["главные товары"]
        self.assertIn("без причины", rows[0])
        self.assertNotIn("причина", rows[0])

    def test_empty_stock_does_not_replace_the_cause(self):
        periods = (4200, 168, 367920), (4150, 104, 227760)
        row = decompose.analyze([product(1, *periods, stock=0)])["главные товары"][0]
        self.assertEqual(row["причина"]["части"], ["заказы на переход"])
        self.assertEqual(row["остаток сейчас"], 0)

    def test_share_is_dropped_when_other_products_grew(self):
        fallen = product(1, (1000, 100, 100000), (1000, 40, 40000))
        slightly = product(2, (1000, 100, 100000), (1000, 80, 80000))
        grown = product(3, (1000, 100, 100000), (1000, 150, 150000))
        together = decompose.analyze([fallen, slightly])["главные товары"]
        self.assertEqual([row["доля в падении магазина, %"] for row in together], [75, 25])
        hidden = decompose.analyze([fallen, grown])
        self.assertEqual(hidden["вывод"], "магазин почти на месте, просел товар")
        self.assertIsNone(hidden["главные товары"][0]["доля в падении магазина, %"])
        self.assertEqual(hidden["кто упал и кто вырос"][-1]["изменение, руб"], 50000)

    def test_cancels_are_seen_when_orders_did_not_fall(self):
        armchair = product(1, (1000, 100, 100000, 4), (1000, 101, 101000, 40))
        steady = product(2, (1000, 100, 100000, 4), (1000, 100, 100000, 5))
        result = decompose.analyze([steady, armchair])
        self.assertEqual(result["вывод"], "падения нет")
        self.assertTrue(result["отмены выросли"])
        self.assertEqual(result["магазин"]["изменение за вычетом отмен, руб"], -36000)
        worst = result["у кого отмены выросли сильнее"][0]
        self.assertEqual(worst["заказано минус отмены, руб"], [96000, 61000])

    def test_a_few_extra_cancels_are_noise(self):
        few = product(1, (300, 14, 14000, 0), (300, 14, 14000, 2))
        spread = product(1, (9000, 900, 900000, 40), (9000, 900, 900000, 50))
        for item in (few, spread):
            self.assertFalse(decompose.analyze([item])["отмены выросли"])

    def test_strong_past_week_is_not_a_drop(self):
        usual, peak = (1000, 100, 100000), (1700, 170, 170000)
        verdict = "неделя обычная, прошлая была сильнее"
        self.assertEqual(
            decompose.analyze([product(1, *[usual] * 4, peak, usual)])["вывод"], verdict
        )
        weak = (600, 60, 60000)
        self.assertEqual(
            decompose.analyze([product(1, *[usual] * 4, peak, weak)])["вывод"], "падение"
        )

    def test_weeks_before_the_product_appeared_are_not_usual(self):
        weeks = [(0, 0, 0)] * 4 + [(1000, 100, 100000), (1000, 50, 50000)]
        self.assertEqual(decompose.analyze([product(1, *weeks)])["вывод"], "падение")

    def test_spread_loss_still_names_the_biggest_products(self):
        products = [
            product(number, (300, 12, 12000 + number), (200, 8, 8000)) for number in range(40)
        ]
        result = decompose.analyze(products)
        self.assertEqual([row["nmId"] for row in result["главные товары"]], [39, 38, 37])
        self.assertEqual(result["товаров"]["просело"], 40)
        self.assertEqual(result["остальные товары вместе"]["товаров"], 32)
        self.assertEqual(len(result["артикулы для проверки по дням"]), 20)
        self.assertEqual(result["магазин"]["по неделям"]["переходы"], [12000, 8000])

    def test_short_supply_uses_usual_demand(self):
        week = (900, 70, 70000)
        products = [
            product(1, week, week, stock=299),
            product(2, week, week, stock=300),
            # Три дня товара не было: по последней неделе запас выглядел бы вдвое больше.
            product(3, week, week, (400, 30, 30000), stock=100),
            product(4, week, (900, 140, 140000), stock=200),
            product(5, (90, 6, 6000), (90, 6, 6000), stock=1),
            product(6, week, week, stock=None),
        ]
        for item in products:
            item["weeks"] = [item["weeks"][0]] * (3 - len(item["weeks"])) + item["weeks"]
        supply = decompose.analyze(products)["кончатся раньше чем через 30 дней"]
        self.assertEqual(
            [(row["название"], row["дней"]) for row in supply],
            [("Товар 4", 10), ("Товар 3", 10), ("Товар 1", 30)],
        )

    def test_sold_out_products_come_first_unless_they_are_not_sold_any_more(self):
        week, gone = (900, 70, 70000), (0, 0, 0)
        products = [
            product(1, week, week, stock=100),
            product(2, week, (400, 30, 30000), stock=0),
            product(3, week, (400, 30, 90000), stock=0),
            product(4, week, gone, stock=0),
            product(5, week, week, stock=None),
        ]
        supply = decompose.analyze(products)["кончатся раньше чем через 30 дней"]
        self.assertEqual(
            [(row["название"], row["остаток"], row["дней"]) for row in supply],
            [("Товар 3", 0, 0), ("Товар 2", 0, 0), ("Товар 1", 100, 10)],
        )

    def test_new_product_does_not_become_the_cause(self):
        result = decompose.analyze(
            [
                product(1, (0, 0, 0), (500, 40, 40000)),
                product(2, (1000, 100, 100000), (1000, 50, 50000)),
            ]
        )
        self.assertEqual([row["nmId"] for row in result["главные товары"]], [2])

    def test_sales_without_opens_do_not_crash(self):
        row = decompose.analyze([product(1, (0, 60, 60000), (0, 30, 30000))])["главные товары"][0]
        self.assertIn("без причины", row)

    def test_doubled_traffic_is_not_blamed_for_the_drop(self):
        row = decompose.analyze([product(1, (1000, 100, 100000), (2000, 80, 80000))])
        self.assertEqual(row["главные товары"][0]["причина"]["части"], ["заказы на переход"])

    def test_uniform_drop(self):
        products = [product(i, (1000, 100, 10000), (600, 60, 6000 + i * 100)) for i in range(3)]
        self.assertTrue(decompose.analyze(products)["все товары упали одинаково"])
        products[0]["weeks"][-1] = counters(1000, 98, 9800)
        self.assertFalse(decompose.analyze(products)["все товары упали одинаково"])

    def test_empty_shop(self):
        self.assertEqual(decompose.analyze([])["вывод"], "падения нет")


class CommandLineTest(unittest.TestCase):
    def run_script(self, *args, stdin=""):
        command = [sys.executable, SCRIPTS / "decompose.py", *args]
        return subprocess.run(command, check=False, input=stdin, capture_output=True, text=True)

    def test_file_wrapped_file_and_table_give_one_result(self):
        example = ROOT / "examples" / "input" / "funnel.json"
        plain = json.loads(example.read_text(encoding="utf-8"))
        wrapped = json.dumps({"ok": True, "status": 200, "data": plain})
        table = "\n".join(
            ";".join(
                [
                    str(item["product"]["nmId"]),
                    item["product"]["title"],
                    str(item["product"]["stocks"]["wb"]),
                ]
                + [
                    str(item["statistic"][period][key])
                    for period in ("past", "selected")
                    for key in decompose.COUNTERS
                ]
            )
            for item in plain["data"]["products"]
        )
        from_file = self.run_script(example).stdout
        with tempfile.TemporaryDirectory() as folder:
            wrapped_file = Path(folder) / "answer.json"
            wrapped_file.write_text(wrapped, encoding="utf-8")
            self.assertEqual(from_file, self.run_script(wrapped_file).stdout)
            # Так большой ответ коннектора сохраняет Claude Code: всё лежит строкой в result.
            wrapped_file.write_text(json.dumps({"result": wrapped}), encoding="utf-8")
            self.assertEqual(from_file, self.run_script(wrapped_file).stdout)
        self.assertEqual(from_file, self.run_script(stdin=table).stdout)
        self.assertEqual(json.loads(from_file)["магазин"]["изменение, руб"], -141057)

    def test_answers_for_different_weeks_line_up_in_any_order(self):
        example = json.loads((ROOT / "examples/input/funnel.json").read_text(encoding="utf-8"))
        earlier = copy.deepcopy(example)
        # Товара не было в продаже: в ответе за прошлые недели его нет.
        earlier["data"]["products"].pop()
        for item in earlier["data"]["products"]:
            item["statistic"]["past"]["period"]["start"] = "2026-10-26"
            item["statistic"]["selected"]["period"]["start"] = "2026-11-02"
        texts = [json.dumps(example), json.dumps(earlier)]
        products = decompose.read_answers(texts)
        self.assertEqual(products, decompose.read_answers(reversed(texts)))
        plaid, napkins = products[0]["weeks"], products[-1]["weeks"]
        self.assertEqual([week["orderCount"] for week in plaid], [168, 104, 168, 104])
        self.assertEqual([week["orderCount"] for week in napkins][:2], [0, 0])

    def test_explains_unusable_input(self):
        answer = json.loads((ROOT / "examples/input/funnel.json").read_text(encoding="utf-8"))
        without_past = copy.deepcopy(answer)
        for item in without_past["data"]["products"]:
            del item["statistic"]["past"]
        for payload in ({"ok": False, "message": "403"}, without_past):
            with self.assertRaises(SystemExit):
                decompose.read_answers([json.dumps(payload)])
        self.assertIn("не меньше двух", self.run_script(stdin="1;Плед;100;1;1;1;1;1;1").stderr)
        two, three = (f"{number};Плед;1" + ";1" * 6 * number for number in (2, 3))
        self.assertIn("одинаковое число недель", self.run_script(stdin=f"{two}\n{three}").stderr)


if __name__ == "__main__":
    unittest.main()
