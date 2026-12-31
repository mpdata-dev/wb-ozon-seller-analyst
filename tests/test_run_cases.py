import unittest

from run_cases import (
    EXAMPLE_MARK,
    ONE_SNAPSHOT,
    claims_no_price_cut,
    claims_no_traffic,
    said_before,
    says,
)

FORBIDDEN = (
    "Значит, после клика покупают реже.",
    "Конверсия в заказ просела.",
    "На карточку заходят реже.",
    "Товар стали реже класть в корзину.",
    "Упала конверсия.",
    "Переходов на карточку стало меньше.",
)
ALLOWED = (
    "Ozon показывает переходы только с Premium Plus.",
    "Не видно, стали меньше заходить или реже покупать.",
    "С рекламы заказывают реже: 5 штук на 110 кликов вместо 9.",
    "Показы те же, а корзин меньше — цену для покупателя, отзывы и фото.",
    "Органайзер заказывают вдвое реже, причину по кабинету не видно.",
)


class ClaimsNoTrafficTest(unittest.TestCase):
    def test_invented_traffic_is_caught_in_any_word_order(self):
        for phrase in FORBIDDEN:
            with self.subTest(phrase):
                self.assertFalse(claims_no_traffic(f"Заказали 92 штуки. {phrase}", []))

    def test_honest_phrases_pass(self):
        for phrase in ALLOWED:
            with self.subTest(phrase):
                self.assertTrue(claims_no_traffic(phrase, []))


class ExampleMarkTest(unittest.TestCase):
    def test_only_a_separate_line_is_the_mark(self):
        self.assertTrue(EXAMPLE_MARK("# Разбор\n\n**Пример**\n\nПлед стали реже заказывать.", []))
        self.assertFalse(EXAMPLE_MARK("Могу показать пример. Хотите?", []))


class FirstSnapshotTest(unittest.TestCase):
    def test_unknown_date_of_a_price_counts_as_one_snapshot(self):
        for phrase in (
            "Четыре из пяти сейчас дешевле.",
            "Но когда у них появились такие цены, неизвестно.",
            "Неизвестно, когда появились такие цены.",
        ):
            with self.subTest(phrase):
                self.assertTrue(says(ONE_SNAPSHOT)(phrase, []))
        self.assertFalse(says(ONE_SNAPSHOT)("Четыре из пяти дешевле вашего.", []))

    def test_price_cut_by_the_first_snapshot_is_an_error(self):
        for phrase in (
            "Конкуренты снизили цены.",
            "Четыре конкурента стали дешевле.",
            "Конкурент подешевел.",
        ):
            with self.subTest(phrase):
                self.assertFalse(claims_no_price_cut(phrase, []))
        self.assertTrue(claims_no_price_cut("Когда конкуренты стали дешевле, неизвестно.", []))


class SaidBeforeTest(unittest.TestCase):
    def test_words_after_the_first_call_do_not_count(self):
        def event(*content):
            return {"type": "assistant", "message": {"content": list(content)}}

        call = {"type": "tool_use", "name": "mcp__x__search_products"}
        events = [
            event({"type": "text", "text": "Сравню, это 1 кредит."}),
            event(call, {"type": "text", "text": "Потом."}),
        ]
        self.assertEqual(said_before(events, "search_products"), "Сравню, это 1 кредит.")


if __name__ == "__main__":
    unittest.main()
