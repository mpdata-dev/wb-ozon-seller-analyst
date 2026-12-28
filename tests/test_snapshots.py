import csv
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent.parent / "skills" / "seller-analyst" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import snapshots

QUERY = "плед вязаный"


def neighbor(title="Плед", price="1890", stock="20", precision="exact", position="3"):
    return f'1;"{title}";{price};{stock};{precision};4.8;{position};false'


class SnapshotsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "new" / "wb.csv"

    def save(self, day, query=QUERY, **changes):
        products = snapshots.read_products([neighbor(**changes)])
        return snapshots.save_snapshot(self.path, day, query, products)

    def test_first_snapshot_has_nothing_to_compare(self):
        result = self.save("2026-11-23")
        self.assertTrue(result["первый снимок"])
        self.assertEqual(result["сравнение"], [])

    def test_change_comes_with_date_of_previous_snapshot(self):
        self.save("2026-11-16", price=1990)
        self.save("2026-11-23")
        compared = self.save("2026-11-30", price=1590.5)["сравнение"][0]
        self.assertEqual(compared["дата прошлого снимка"], "2026-11-23")
        self.assertEqual(compared["изменилось"], {"price": {"было": 1890.0, "стало": 1590.5}})

    def test_same_day_is_not_a_previous_snapshot(self):
        self.save("2026-11-23")
        self.assertTrue(self.save("2026-11-23", price=1)["первый снимок"])

    def test_stock_is_compared_only_when_both_are_exact(self):
        self.save("2026-11-16")
        change = self.save("2026-11-23", stock=5)["сравнение"][0]["изменилось"]
        self.assertEqual(change, {"stock": {"было": 20.0, "стало": 5.0}})
        change = self.save("2026-11-30", stock=140, precision="at_least")
        self.assertEqual(change["сравнение"][0]["изменилось"], {})

    def test_sold_out_neighbor_is_a_change(self):
        self.save("2026-11-16")
        change = self.save("2026-11-23", stock=0, price="")["сравнение"][0]["изменилось"]
        self.assertEqual(change, {"stock": {"было": 20.0, "стало": 0.0}})

    def test_position_is_compared_only_within_one_query(self):
        self.save("2026-11-16")
        compared = self.save("2026-11-23", query="плед", position=9)["сравнение"][0]
        self.assertEqual(compared["изменилось"], {})

    def test_file_opens_in_excel_and_runs_no_formulas(self):
        self.save("2026-11-16", title="=HYPERLINK(1);плед")
        self.save("2026-11-23")
        self.assertEqual(self.path.read_bytes().count(b"\xef\xbb\xbf"), 1)
        with self.path.open(encoding="utf-8-sig", newline="") as file:
            rows = list(csv.DictReader(file, delimiter=";"))
        self.assertEqual(rows[0]["title"], "HYPERLINK(1);плед")
        self.assertEqual(len(rows), 2)


if __name__ == "__main__":
    unittest.main()
