import contextlib
import io
import json
import re
import sys
import tempfile
import unittest
from datetime import date
from html import unescape
from pathlib import Path
from unittest import mock

from example_pages import (
    ROOT,
    build_all,
    decompose,
    ozon_calculation,
    report,
    wildberries_calculation,
)

LINES = """
было: 9–15 ноября
стало: 16–22 ноября
вывод: Плед стали реже заказывать
коротко: У магазина заказали [меньше | деньги]
уверенность: низкая | Проверено не всё
сделать: Откройте карточку
помогло: Снова 12 корзин на 100 переходов
""".splitlines()
WORDS = report.read_words(LINES)
PHOTO = "data:image/jpeg;base64,AA=="


def calculation_of(rows):
    products = decompose.read_table(rows)
    return {"посчитано": "2026-11-23", **decompose.analyze(products)}


def plain(html):
    text = unescape(re.sub(r"<[^>]+>", " ", html))
    return text.replace("\u00a0", " ").replace("\u2060", "")


def money_in(html):
    """Рубли со знаком или нуль: так на странице записаны изменения."""
    found = re.findall(r"([−+]\d[\d ]*|\b0) ₽", plain(html))
    return [int(re.sub(r"[^\d-]", "", value.replace("−", "-"))) for value in found]


def products_of(page):
    """Товары страницы: строка целиком и её части."""
    rows = re.findall(r'<details class="k-fold product".*?</details>', page, re.DOTALL)
    return [(row, re.search(r'<dl class="parts">.*?</dl>', row)) for row in rows]


def total_of(page, title):
    row = re.search(rf'<div class="product [^>]*><span class="name"><b>{title}.*?</div>', page)
    return money_in(row[0])[0] if row else 0


def render(*lines, calculation=None, **options):
    words = report.read_words([*LINES, *lines])
    return report.render("wb", calculation or wildberries_calculation(), words, **options)


class ReportTest(unittest.TestCase):
    def test_parts_on_the_page_add_up_to_the_change_and_products_to_the_shop(self):
        for marketplace, calculation, part_count in (
            ("wb", wildberries_calculation(), 3),
            ("ozon", ozon_calculation(), 2),
        ):
            with self.subTest(marketplace):
                page = report.render(marketplace, calculation, WORDS)
                changes = []
                for row, parts in products_of(page):
                    changes.append(money_in(row)[0])
                    self.assertEqual(len(money_in(parts[0])), part_count)
                    self.assertEqual(sum(money_in(parts[0])), changes[-1])
                self.assertEqual(sum(changes), total_of(page, "Весь магазин"))
                self.assertEqual(sum(changes), calculation["магазин"]["изменение, руб"])

    def test_rest_of_a_big_shop_is_added_up(self):
        rows = [f"{n};Товар {n};5;100;50;40;{4000 + n};0;0;90;40;30;3000;0;0" for n in range(12)]
        page = render(calculation=calculation_of(rows))
        shown = [money_in(row)[0] for row, _ in products_of(page)]
        rest = total_of(page, "Остальные товары: 4")
        self.assertEqual(len(shown), 8)
        self.assertEqual(sum(shown) + rest, total_of(page, "Весь магазин"))

    def test_kopecks_do_not_break_the_sum(self):
        rows = ["1;Чай;5;100;50;40;1000.55;0;0;93;41;33;803.21;0;0"]
        row, parts = products_of(render(calculation=calculation_of(rows)))[0]
        self.assertEqual(sum(money_in(parts[0])), money_in(row)[0])

    def test_missing_numbers_are_named_not_zeros(self):
        # Новый товар без прошлой недели, заказы без переходов, неизвестный остаток.
        rows = [
            "1;Новый;;0;0;0;0;0;0;50;5;2;500;0;0",
            "2;Без переходов;;0;0;40;4000;0;0;0;0;10;1000;0;0",
        ]
        page = render(calculation=calculation_of(rows))
        (without_visits, no_parts), (new, _) = products_of(page)
        self.assertIsNone(no_parts)
        self.assertIn("Данных не хватает", without_visits)
        self.assertIn("Остаток сейчас: не прочитан", without_visits)
        self.assertNotIn("%", plain(new))
        self.assertIn("—", without_visits)
        self.assertNotIn("None", page)

    def test_ozon_without_stocks_still_makes_a_page(self):
        page = report.render("ozon", ozon_calculation(stocks=False), WORDS)
        self.assertNotIn("Кончатся раньше", page)
        self.assertNotIn("<dt>Переходы", page)

    def test_text_of_other_people_is_not_markup(self):
        name = '<script>alert(1)</script>{{BODY}}" onload="x'
        rows = [f"1;{name.replace(chr(34), chr(34) * 2)};5;100;50;40;4000;0;0;90;40;30;3000;0;0"]
        page = render(
            "таблица: <i>Цены</i>",
            "| <b>Товар</b> | Цена |",
            "| Ваш <b>плед</b> | 10 ₽ |",
            "пояснение: <u>цена</u> покупателя",
            calculation=calculation_of(rows),
        )
        for markup in ("<script", "<u>", "<i>Цены", "<b>плед", '" onload'):
            self.assertNotIn(markup, page)
        self.assertIn("{{BODY}}", page)

    def test_page_needs_no_network(self):
        page = render("фото: Плед вязаный 150×200 см | x", embed_photos=lambda urls: [PHOTO])
        loaded = re.findall(r"""(?:src=|url\()["']?([^"')]{5})""", page)
        self.assertEqual(set(loaded), {"data:"})
        self.assertNotIn("@import", page)

    def test_words_that_do_not_match_the_calculation_are_rejected(self):
        cases = {
            "суммы 999 000 ₽ нет в расчёте": "коротко: Заказали [на 999 000 ₽ меньше | деньги].",
            "нет сноски на деньги": "коротко: Заказали меньше.",
            "сноска «отмены»": "коротко: Заказали [меньше | деньги], [отменяют чаще | отмены].",
            "уверенность: одно из": "уверенность: полная | видно сразу",
            "товара «Шапка» нет в расчёте": "причина: Шапка | кончилась",
            "фото: «Шапка» нет": "фото: Шапка | https://basket-10.wbbasket.ru/1.webp",
            "незнакомое поле": "совет: снизьте цену",
            "нет поля «помогло»": "помогло:",
            "с одинаковым числом ячеек": "таблица: Цены\n| Товар | Цена |\n| Плед |",
            "перед строкой таблицы": "| Товар | Цена |",
            "перед «пояснение» нужна таблица": "пояснение: цена покупателя",
            "нужно «пояснение»": "таблица: Цены\n| Товар | Цена |\n| Ваш плед | 10 ₽ |",
            "спорят, и там и там цена": (
                "коротко: Заказали [меньше | деньги]. Возможная причина: другие дешевле.\n"
                "дело не в: остатке и цене"
            ),
            "спорят, и там и там реклама": (
                "причина: Плед вязаный 150×200 см | встала реклама\nдело не в: рекламе"
            ),
        }
        for message, lines in cases.items():
            with self.subTest(message), self.assertRaisesRegex(ValueError, message):
                render(*lines.splitlines())

    def test_every_footnote_leads_to_its_proof(self):
        page = render(
            "коротко: Плед [дороже других | Конкуренты], заказали [меньше | деньги].",
            "таблица: Конкуренты",
            "| Товар | Цена |",
            "| Бренд А | 1 590 ₽ |",
        )
        titles = dict(re.findall(r'<li id="proof-(\d)"><h3>.*?</span>(.*?)</h3>', page))
        links = re.findall(r'href="#proof-(\d)">(.*?)</a>', page)
        self.assertEqual(titles[links[0][0]], "Конкуренты")
        self.assertIn("141\u00a0057", titles[links[1][0]])

    def test_every_proof_has_a_footnote_and_other_tables_stay_below(self):
        table = ("таблица: Клики", "| Показатель | до | после |", "| Клики | 110 | 0 |")
        page = render(*table)
        self.assertEqual(re.findall(r'id="proof-(\d)"', page), ["1"])
        self.assertIn('id="table-0"', page)
        linked = render("коротко: [Меньше | деньги], [кликов нет | клики].", *table)
        self.assertEqual(re.findall(r'id="proof-(\d)"', linked), ["1", "2"])
        self.assertNotIn('id="table-0"', linked)

    def test_unknown_cause_may_name_what_was_checked(self):
        render(
            "коротко: Заказали [меньше | деньги]. Причину не видно: остаток и цена прежние.",
            "дело не в: остатке и цене",
        )

    def test_page_without_photos_has_no_blanks(self):
        self.assertNotIn('class="k-photo"', render())

    def test_sold_out_product_is_named_with_the_running_out(self):
        week = "900;100;70;70000;0;0;"
        rows = [f"1;Чай;0;{week}400;50;30;30000;0;0", f"2;Мёд;100;{week}{week}".strip(";")]
        page = plain(render(calculation=calculation_of(rows)))
        self.assertIn("Кончились или кончатся раньше чем через 30 дней при обычном спросе", page)

    def test_every_link_inside_the_page_has_a_target(self):
        for name, page in build_all().items():
            with self.subTest(name):
                targets = set(re.findall(r'href="#([^"]+)"', page))
                self.assertLessEqual(targets, set(re.findall(r'id="([^"]+)"', page)))

    def test_words_reach_the_page(self):
        page = render(
            "причина: Плед вязаный 150×200 см | сменили фото",
            "таблица: Конкуренты в поиске",
            "| Товар | Место | Цена | Остаток |",
            "| Бренд А | 1 | 1 590 ₽ | 17 |",
            "дело не в: остатке",
            "не причина: Товар кончился: 640 штук",
            "сделать: Проверьте отзывы",
        )
        self.assertIn("Реже заказывают: сменили фото", products_of(page)[0][0])
        self.assertIn("Дело, похоже, не в остатке.", page)
        self.assertIn("<b>Товар кончился</b>640 штук", page.replace("\u00a0", " "))
        self.assertIn("<li>Проверьте отзывы</li>", page)
        for cell in ("Бренд А", "1\u00a0590\u00a0₽", "17"):
            self.assertIn(cell, page)

    def test_photo_goes_to_its_product_and_the_rest_get_a_blank(self):
        page = render(
            "фото: Плед вязаный 150×200 см | first",
            "фото: Подушка декоративная 45×45 см | second",
            embed_photos=lambda urls: [PHOTO if url == "first" else None for url in urls],
        )
        with_photo = [PHOTO in row for row, _ in products_of(page)]
        self.assertEqual(with_photo, [True, False, False, False])

    def test_script_names_the_products_whose_photo_did_not_load(self):
        words = [
            *LINES,
            "фото: Плед вязаный 150×200 см | first",
            "фото: Подушка декоративная 45×45 см | second",
        ]
        calculation = wildberries_calculation() | {"посчитано": date.today().isoformat()}
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / "raschet.json"
            source.write_text(json.dumps(calculation), encoding="utf-8")
            output = io.StringIO()
            with (
                mock.patch.object(report, "FOLDER", Path(folder)),
                mock.patch.object(report, "calculation_path", lambda marketplace: source),
                mock.patch.object(report, "embed", lambda urls: [PHOTO, None]),
                mock.patch.object(sys, "argv", ["report.py", "wb"]),
                mock.patch.object(sys, "stdin", io.StringIO("\n".join(words))),
                contextlib.redirect_stdout(output),
            ):
                report.main()
        result = json.loads(output.getvalue())
        self.assertEqual(result["фото вшито"], 1)
        self.assertEqual(result["фото не скачалось"], ["Подушка декоративная 45×45 см"])

    def test_sum_from_the_answer_is_accepted(self):
        render(
            "коротко: Заказали [на 141 057 ₽ меньше | деньги]. Каждый день на 20 000 ₽ меньше.",
        )

    def test_thread_breaks_by_the_loss_of_the_main_product_and_stays_whole_without_a_drop(self):
        page = render()
        drop = page[page.index('<div class="thread"') : page.index('<div class="told"')]
        self.assertEqual(money_in(drop), [-140_160])
        self.assertIn("Сумма заказов. Плед вязаный", plain(page))
        calm = render("уверенность: поломки нет | неделя обычная")
        self.assertIn('class="thread whole"', calm)

    def test_thread_is_of_the_whole_shop_when_several_products_fell(self):
        rows = [f"{n};Товар {n};5;100;50;40;4000;0;0;90;40;30;3000;0;0" for n in range(2)]
        page = render(calculation=calculation_of(rows))
        self.assertIn("Сумма заказов. Весь магазин", plain(page))
        self.assertIn('lost k-num k-bad">−2\u00a0000', page)

    def test_competitors_stand_by_price_with_the_gap_to_yours(self):
        table = ("таблица: Цены", "| Товар | Цена | Место |", "| Ваш плед | 2 040 ₽ | 9 |")
        note = "пояснение: цена покупателя"
        page = plain(render(*table, "| Бренд Е | 2 150 ₽ | 6 |", "| Бренд А | 1 590 ₽ | 1 |", note))
        order = [page.index(gap) for gap in ("на 450 ₽ дешевле", "ваша цена", "на 110 ₽ дороже")]
        self.assertEqual(order, sorted(order))
        # Без одной цены разницу не посчитать: остаётся обычная таблица.
        page = render(*table, "| Бренд А | нет в наличии | 1 |", note)
        self.assertNotIn('class="shelf', page)
        self.assertIn("нет в наличии", page)

    def test_growth_is_not_called_a_drop(self):
        rows = ["1;Плед;5;100;50;40;4000;0;0;120;60;50;5000;0;0"]
        page = render(calculation=calculation_of(rows))
        self.assertIn("Заказали на 1 000 ₽ больше", plain(page))
        self.assertNotIn('k-bad">', page)


class SavedExamplesTest(unittest.TestCase):
    def test_example_pages_show_the_numbers_of_the_examples(self):
        for name, page in build_all().items():
            with self.subTest(name):
                self.assertEqual((ROOT / "examples" / name).read_text(encoding="utf-8"), page)


if __name__ == "__main__":
    unittest.main()
