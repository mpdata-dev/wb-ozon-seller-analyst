"""Собирает готовые страницы учебного магазина: examples/otchet.html и examples/otchet-ozon.html.

python3 tests/example_pages.py
"""

import base64
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skills" / "seller-analyst" / "scripts"))

import decompose
import ozon_sales
import report

INPUT = ROOT / "examples" / "input"
COUNTED = {"посчитано": "2026-11-23"}


def wildberries_calculation():
    answer = (INPUT / "funnel.json").read_text(encoding="utf-8")
    return COUNTED | decompose.analyze(decompose.read_answers([answer]))


def ozon_calculation(stocks=True):
    sales = ozon_sales.Sales()
    sales.add_report([INPUT / "ozon" / "sales_days.json"], sales.daily)
    sales.add_report([INPUT / "ozon" / "sales_weeks.json"], sales.weekly)
    if stocks:
        sales.add_stocks([INPUT / "ozon" / "stocks.json"])
    period = ozon_sales.Period(date(2026, 11, 22), 7)
    return COUNTED | ozon_sales.analyze(sales, period)


def embed_local(names):
    """Учебные фото лежат в папке, а не на площадке."""
    files = [(INPUT / "photos" / name).read_bytes() for name in names]
    return [f"data:image/jpeg;base64,{base64.b64encode(file).decode()}" for file in files]


def build(marketplace, calculation):
    lines = (INPUT / f"otchet-{marketplace}.txt").read_text(encoding="utf-8").splitlines()
    return report.render(marketplace, calculation, report.read_words(lines), embed_local)


def build_all():
    """Страницы по именам файлов в examples."""
    return {
        "otchet.html": build("wb", wildberries_calculation()),
        "otchet-ozon.html": build("ozon", ozon_calculation()),
    }


if __name__ == "__main__":
    for name, page in build_all().items():
        (ROOT / "examples" / name).write_text(page, encoding="utf-8")
