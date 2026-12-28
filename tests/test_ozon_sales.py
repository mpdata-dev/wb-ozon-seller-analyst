import json
import subprocess
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "seller-analyst" / "scripts"
EXAMPLE = ROOT / "examples" / "input" / "ozon"
sys.path.insert(0, str(SCRIPTS))

import ozon_sales

UNTIL = date(2026, 11, 22)
PERIOD = ozon_sales.Period(UNTIL, 7)
PRICE = 1000


def table(units_by_day, weeks=(), prices=None, stock=500, sku="1"):
    """Таблица для одного товара. Дни идут от 9 до 22 ноября, недели от 28 сентября."""
    prices = prices or [PRICE] * len(units_by_day)
    days = [
        f"день;{sku};{date(2026, 11, 9) + timedelta(days=n)};{units};{units * price}"
        for n, (units, price) in enumerate(zip(units_by_day, prices, strict=True))
    ]
    history = [
        f"неделя;{sku};{date(2026, 9, 28) + timedelta(days=7 * n)};{units};{units * PRICE}"
        for n, units in enumerate(weeks)
    ]
    return [f"товар;{sku};Товар {sku};{stock};0", *history, *days]


def analyze(lines, period=PERIOD):
    sales = ozon_sales.Sales()
    sales.add_table(lines)
    sales.check(period)
    return ozon_sales.analyze(sales, period)


class PeriodTest(unittest.TestCase):
    def test_requests_meet_without_a_gap_on_any_weekday(self):
        for shift in range(7):
            for days in (7, 14, 28):
                period = ozon_sales.Period(UNTIL + timedelta(days=shift), days)
                with self.subTest(until=period.until, days=days):
                    self.assertEqual(period.daily_start.weekday(), 0)
                    self.assertEqual(period.weekly_start.weekday(), 0)
                    self.assertEqual(period.weekly_end + timedelta(days=1), period.daily_start)
                    self.assertLessEqual(period.daily_start, period.past_start)
                    depth = (period.until - period.weekly_start).days + 1
                    self.assertLessEqual(depth, ozon_sales.MAX_DEPTH_DAYS)


class AnalyzeTest(unittest.TestCase):
    def test_parts_are_units_and_price_and_sum_to_the_change(self):
        lines = table([20] * 7 + [10] * 7, [140] * 6, [PRICE] * 7 + [1100] * 7)
        product = analyze(lines)["главные товары"][0]
        self.assertEqual(product["части, руб"], {"штуки": -70000.0, "цена штуки": 7000.0})
        self.assertEqual(sum(product["части, руб"].values()), product["изменение, руб"])
        self.assertEqual(product["причина"]["части"], ["штуки"])

    def test_cheaper_price_is_the_cause_when_units_hold(self):
        lines = table([20] * 14, [140] * 6, [PRICE] * 9 + [600] * 5)
        product = analyze(lines)["главные товары"][0]
        self.assertEqual(product["причина"]["части"], ["цена штуки"])
        self.assertEqual(product["по дням"]["перелом"], "2026-11-18")

    def test_answer_never_mentions_traffic_numbers(self):
        result = analyze(table([20] * 7 + [10] * 7, [140] * 6))
        self.assertIn("Premium Plus", result.pop("чего нет"))
        text = json.dumps(result, ensure_ascii=False)
        for word in ("переход", "корзин", "отмен"):
            self.assertNotIn(word, text)

    def test_missing_days_are_days_without_orders(self):
        lines = [row for row in table([20] * 10 + [0] * 4, [140] * 6) if ";0;0" not in row]
        product = analyze(lines)["главные товары"][0]
        self.assertEqual(product["по дням"]["перелом"], "2026-11-19")
        self.assertEqual(len(product["по дням"]["дни без заказов"]), 4)

    def test_break_can_be_found_in_the_past_week(self):
        product = analyze(table([20] * 5 + [11, 12] + [10] * 7, [140] * 6))["главные товары"][0]
        self.assertEqual(product["по дням"]["перелом"], "2026-11-14")

    def test_strong_past_week_is_not_a_drop(self):
        verdict = analyze(table([20] * 7 + [10] * 7, [70, 72, 69, 71, 70, 68]))["вывод"]
        self.assertEqual(verdict, "неделя обычная, прошлая была сильнее")

    def test_works_without_earlier_weeks(self):
        result = analyze(table([20] * 7 + [20, 20] + [8] * 5))
        self.assertEqual(result["вывод"], "падение")
        by_day = result["главные товары"][0]["по дням"]
        self.assertEqual(by_day["перелом"], "2026-11-18")
        self.assertIn("в день 2026-11-09 – 2026-11-17", by_day)

    def test_few_orders_get_neither_cause_nor_break(self):
        product = analyze(table([1] * 7 + [0] * 7, [7] * 6))["главные товары"][0]
        self.assertIn("без причины", product)
        self.assertNotIn("по дням", product)

    def test_longer_period_scales_earlier_weeks(self):
        period = ozon_sales.Period(UNTIL, 14)
        start = period.daily_start
        days = [f"день;1;{start + timedelta(days=n)};10;10000" for n in range(28)]
        weeks = [f"неделя;1;{period.weekly_start};70;70000"]
        result = analyze([*weeks, *days], period)
        self.assertEqual(result["магазин"]["по неделям"]["штуки"], [140, 140, 140])

    def test_unknown_stock_is_not_zero(self):
        lines = table([20] * 7 + [10] * 7)[1:]
        other = "товар;2;Другой;5;0"
        product = analyze([*lines, other])["главные товары"][0]
        self.assertEqual(product["остаток сейчас"], "Ozon не показал")

    def test_unread_stocks_are_never_reported_as_calm(self):
        lines = table([20] * 7 + [10] * 7, [140] * 6)
        for unread in (lines[1:], ["товар;1;Товар 1;;", *lines[1:]]):
            result = analyze(unread)
            self.assertIn("остатки не прочитаны", result["остатки"])
            self.assertIn("не прочитаны", result["кончатся раньше чем через 30 дней"])
            self.assertIn("не прочитаны", result["главные товары"][0]["остаток сейчас"])
        self.assertEqual(analyze(lines)["остатки"], "прочитаны у всех")

    def test_cut_stock_list_is_called_incomplete(self):
        stock = {"type": "fbo", "sku": 1, "present": 500, "reserved": 0}
        answer = {"ok": True, "items": [{"stocks": [stock]}], "truncated": True}
        sales = ozon_sales.Sales()
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "stocks.txt"
            path.write_text(json.dumps(answer), encoding="utf-8")
            sales.add_stocks([path])
        sales.add_table(table([20] * 7 + [10] * 7)[1:])
        self.assertIn("неполные", ozon_sales.analyze(sales, PERIOD)["остатки"])

    def test_returned_orders_are_not_a_loss_that_goes_on(self):
        lines = table([20] * 9 + [0] * 3 + [20, 21], [140] * 6)
        product = analyze(lines)["главные товары"][0]
        by_day = product["по дням"]
        self.assertEqual(by_day["перелом"], "2026-11-18")
        self.assertEqual(by_day["заказы вернулись"], "2026-11-21")
        self.assertEqual(by_day["потеряно за весь провал, руб"], 60000)
        self.assertNotIn("меньше в день на", by_day)
        self.assertEqual(product["штуки по дням"]["2026-11-19"], 0)
        self.assertEqual(product["штуки по дням"]["2026-11-22"], 21)

    def test_one_good_day_is_not_a_return(self):
        by_day = analyze(table([20] * 9 + [0] * 4 + [20], [140] * 6))["главные товары"][0][
            "по дням"
        ]
        self.assertNotIn("заказы вернулись", by_day)
        self.assertIn("меньше в день на", by_day)


class BigShopTest(unittest.TestCase):
    def totals(self, count=3, dropped=100):
        rows = []
        for sku in range(1, count + 1):
            last = dropped if sku == 1 else 140
            rows += [f"итог;{sku};прошлый;140;140000", f"итог;{sku};последний;{last};{last}000"]
        return rows

    def test_totals_name_the_product_and_ask_for_its_days(self):
        result = analyze(self.totals())
        self.assertEqual(result["магазин"]["изменение, руб"], -40000)
        self.assertEqual([row["sku"] for row in result["главные товары"]], ["1"])
        self.assertIn("запроси отчёт по дням", result["главные товары"][0]["по дням"])
        self.assertIn("полный", result["список товаров"])

    def test_days_and_shop_weeks_give_the_same_picture_as_a_small_shop(self):
        start = PERIOD.weekly_start
        units = [20] * (7 * 6 + 9) + [8] * 5
        days = [
            f"день;1;{start + timedelta(days=n)};{each};{each}000" for n, each in enumerate(units)
        ]
        weeks = [f"неделя;все;{start + timedelta(days=7 * n)};420;420000" for n in range(6)]
        result = analyze([*self.totals(dropped=80), *days, *weeks])
        product = result["главные товары"][0]
        self.assertEqual(product["по дням"]["перелом"], "2026-11-18")
        self.assertEqual(product["по неделям"]["штуки"], [140] * 7 + [80])
        self.assertEqual(result["магазин"]["по неделям"]["штуки"], [420] * 7 + [360])

    def test_usual_week_of_the_whole_shop_is_recognised(self):
        weeks = [
            f"неделя;все;{PERIOD.weekly_start + timedelta(days=7 * n)};380;380000" for n in (0, 1)
        ]
        # Потеря размазана, ни один товар не дал заметной доли.
        rows = [
            f"итог;{sku};{name};{units};{units}000"
            for sku in range(1, 21)
            for name, units in (("прошлый", 20), ("последний", 19))
        ]
        self.assertEqual(analyze([*rows, *weeks])["вывод"], "неделя обычная, прошлая была сильнее")

    def write_pages(self, folder, name, products, per_page=1000):
        paths = []
        for page, start in enumerate(range(0, max(len(products), 1), ozon_sales.PAGE_STEP)):
            rows = [
                {"dimensions": [{"id": sku, "name": f"Товар {sku}"}], "metrics": [money, units]}
                for sku, units, money in products[start : start + per_page]
            ]
            path = Path(folder) / f"{name}{page}.txt"
            path.write_text(json.dumps({"data": {"result": {"data": rows}}}), encoding="utf-8")
            paths.append(path)
            if len(rows) < per_page:
                break
        return paths

    def read(self, pages_of_last=None):
        past = [(str(n), 40, 40000) for n in range(1500)]
        last = [("0", 10, 10000), *past[1:]]
        last.sort(key=lambda row: -row[2])
        sales = ozon_sales.Sales()
        with tempfile.TemporaryDirectory() as folder:
            sales.add_totals(self.write_pages(folder, "past", past), "прошлый")
            pages = self.write_pages(folder, "last", last)[:pages_of_last]
            sales.add_totals(pages, "последний")
        return ozon_sales.analyze(sales, PERIOD)

    def test_overlapping_pages_are_not_counted_twice(self):
        result = self.read()
        self.assertEqual(result["товаров"]["просело"], 1)
        self.assertEqual(result["товаров"]["всего"], 1500)
        self.assertEqual(result["магазин"]["изменение, руб"], -30000)
        self.assertIn("полный", result["список товаров"])

    def test_cut_list_is_said_out_loud_and_invents_no_losses(self):
        result = self.read(pages_of_last=1)
        self.assertEqual(result["товаров"]["просело"], 0)
        self.assertEqual(result["товаров"]["всего"], 1000)
        self.assertIn("неполный", result["список товаров"])
        self.assertIn("500 есть только в одном периоде", result["список товаров"])
        self.assertIn("offset 700", result["список товаров"])


class InputTest(unittest.TestCase):
    def run_script(self, *args, stdin=""):
        command = [sys.executable, SCRIPTS / "ozon_sales.py", "--until", str(UNTIL), *args]
        return subprocess.run(command, check=False, input=stdin, capture_output=True, text=True)

    def example_table(self):
        rows = []
        stocks = json.loads((EXAMPLE / "stocks.json").read_text(encoding="utf-8"))["items"]
        left = {
            str(stock["sku"]): stock["present"] - stock["reserved"]
            for item in stocks
            for stock in item["stocks"]
            if stock["type"] == "fbo"
        }
        for kind, name in (("неделя", "sales_weeks"), ("день", "sales_days")):
            report = json.loads((EXAMPLE / f"{name}.json").read_text(encoding="utf-8"))
            for row in report["result"]["data"]:
                product, period = row["dimensions"]
                money, units = row["metrics"]
                title = f"товар;{product['id']};{product['name']};{left[product['id']]};0"
                rows += [title] * (title not in rows)
                rows.append(f"{kind};{product['id']};{period['id']};{units};{money}")
        return "\n".join(rows)

    def test_wrapped_files_and_table_give_one_result(self):
        with tempfile.TemporaryDirectory() as folder:
            files = {}
            for name in ("sales_days", "sales_weeks", "stocks"):
                answer = json.loads((EXAMPLE / f"{name}.json").read_text(encoding="utf-8"))
                body = {"ok": True} | (answer if name == "stocks" else {"data": answer})
                files[name] = Path(folder) / f"{name}.txt"
                files[name].write_text(json.dumps({"result": json.dumps(body)}), encoding="utf-8")
            weekly = ("--weekly", files["sales_weeks"], "--stocks", files["stocks"])
            from_files = self.run_script("--daily", files["sales_days"], *weekly)
        from_table = self.run_script("--table", stdin=self.example_table())
        first, second = json.loads(from_files.stdout), json.loads(from_table.stdout)
        self.assertEqual(first["магазин"]["изменение, руб"], -63140)
        # Артикул продавца есть только в файле с остатками.
        self.assertEqual(first["главные товары"][0].pop("артикул"), "ORG-3")
        second["главные товары"][0].pop("артикул")
        self.assertEqual(first, second)

    def test_full_page_is_an_incomplete_list(self):
        row = {"dimensions": [{"id": "1", "name": "Т"}, {"id": "2026-11-22"}], "metrics": [9, 1]}
        page = {"data": {"result": {"data": [row] * ozon_sales.PAGE_ROWS}}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "page.txt"
            path.write_text(json.dumps(page), encoding="utf-8")
            self.assertIn("offset 700", self.run_script("--daily", path).stderr)

    def test_explains_unusable_input(self):
        cases = {
            "Нужны дни с 2026-11-09": "день;1;2026-11-08;1;900",
            "revenue, ordered_units": "день;1;2026-11-22;900;1",
            "Строка должна начинаться": "1;2026-11-22;1;900",
            "ни одного заказа": "товар;1;Товар;5;0",
            "за оба периода": "итог;1;прошлый;5;5000",
            "Период должен быть": "итог;1;вчера;5;5000",
        }
        for message, line in cases.items():
            with self.subTest(message):
                self.assertIn(message, self.run_script("--table", stdin=line).stderr)


if __name__ == "__main__":
    unittest.main()
