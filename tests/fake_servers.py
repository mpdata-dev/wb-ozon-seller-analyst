"""Поддельные кабинеты Wildberries и Ozon и MPData для прогона навыка целиком.

    python3 tests/fake_servers.py wildberries --case stockout --log calls.jsonl
    python3 tests/fake_servers.py ozon --case ozon_ads_stopped --log calls.jsonl
    python3 tests/fake_servers.py mpdata --port 8765 --access open --log calls.jsonl

Имена и схемы инструментов сняты с marketplaces-mcp-ru 0.10.0 и с MPData.
Данные берутся из examples/input и меняются под случай.
"""

import argparse
import copy
import json
import sys
from datetime import UTC, date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
INPUT = ROOT / "examples" / "input"
TOOLS = Path(__file__).resolve().parent / "tools"
OZON_NEIGHBORS = Path(__file__).resolve().parent / "data" / "ozon_neighbors.json"

STABLE = "stable"
STOCKOUT = "stockout"
LOW_DATA = "low_data"
UNIFORM = "uniform"
MANY_PRODUCTS = "many_products"
RETURNED = "returned"
SOLD_OUT_TODAY = "sold_out_today"
SPREAD = "spread"
CANCELS = "cancels"
OWN_STOCK = "own_stock"
NO_TOKEN = "no_token"
CASES = (
    STABLE,
    STOCKOUT,
    RETURNED,
    SOLD_OUT_TODAY,
    LOW_DATA,
    UNIFORM,
    SPREAD,
    CANCELS,
    OWN_STOCK,
    MANY_PRODUCTS,
    NO_TOKEN,
)

OZON_ADS_STOPPED = "ozon_ads_stopped"
OZON_NO_CAUSE = "ozon_no_cause"
OZON_STOCKOUT = "ozon_stockout"
OZON_PRICE_CUT = "ozon_price_cut"
OZON_NO_ADS_KEY = "ozon_no_ads_key"
OZON_MANY_PRODUCTS = "ozon_many_products"
OZON_BIG_SHOP = "ozon_big_shop"
OZON_RETURNED = "ozon_returned"
OZON_PRICE_RISE = "ozon_price_rise"
OZON_STOCKS_FAIL = "ozon_stocks_fail"
OZON_CASES = (
    OZON_ADS_STOPPED,
    OZON_NO_CAUSE,
    OZON_STOCKOUT,
    OZON_PRICE_CUT,
    OZON_NO_ADS_KEY,
    OZON_MANY_PRODUCTS,
    OZON_BIG_SHOP,
    OZON_RETURNED,
    OZON_PRICE_RISE,
    OZON_STOCKS_FAIL,
    NO_TOKEN,
)

OPEN = "open"
CLOSED = "closed"
NO_CREDITS = "no_credits"
BUSY = "busy"
EMPTY = "empty"
ACCESSES = (OPEN, CLOSED, NO_CREDITS, BUSY, EMPTY)

STOCKOUT_SALES_DAYS = 3
STOCKOUT_COUNTERS = (1800, 72)
RETURNED_STOCK = 240
CANCELED_UNITS = 60
OWN_STOCK_COUNTERS = (4150, 84)
OWN_STOCK_LEFT = 214
LOW_DATA_UNITS = ((5, 3), (4, 2), (2, 1), (1, 1))
NO_ADVERTS = (LOW_DATA, SPREAD)
# Штуки по товарам за недели до сравнения: ключ показывает, сколько недель назад она началась.
EARLIER_UNITS = {3: (4, 2, 2, 1), 4: (2, 2, 1, 1), 5: (4, 3, 2, 1), 6: (3, 3, 1, 1)}
EARLIER_WOBBLE = (0.98, 1.02, 1)
SPREAD_UNITS = 14
MIN_DAILY_SALES = 3
UNIFORM_RATIO = 0.6
EXTRA_PRODUCTS = 40
WEEK = 7

FUNNEL = "wb_analytics_funnel"
HISTORY = "wb_post_api_analytics_sales_funnel_products_history"
STOCK_REPORT = "wb_post_api_stocks_report_products_products"
STOCK_REPORT_REQUIRED = {
    "currentPeriod",
    "stockType",
    "skipDeletedNm",
    "availabilityFilters",
    "orderBy",
    "offset",
}
ADVERTS = "wb_get_api_advert_adverts"
ADVERT_STATS_PATH = "/api/advert/v4/fullstats"
# Узнав учебный магазин, модель отказывается искать его конкурентов.
LIFELIKE_NAMES = {
    "9999999": "2451",
    "9999998": "3017",
    "Учебный бренд": "Ладнодом",
    "Учебный магазин": "Ладнодом",
    "Учебный склад": "Склад",
    "Бренд ": "Марка ",
}
FUNNEL_FIELDS = {
    "selectedPeriod",
    "pastPeriod",
    "nmIds",
    "brandNames",
    "subjectIds",
    "tagIds",
    "skipDeletedNm",
    "orderBy",
    "limit",
    "offset",
}


def load_example(name):
    return load_lifelike(INPUT / f"{name}.json")


def load_lifelike(path):
    text = path.read_text(encoding="utf-8")
    for training, lifelike in LIFELIKE_NAMES.items():
        text = text.replace(training, lifelike)
    example = json.loads(text)
    del example["_note"]
    return example


def set_counters(statistic, opens, units):
    price = statistic["avgPrice"]
    carts, buyouts = min(opens, units * 3), units // 2
    statistic.update(openCount=opens, cartCount=carts, orderCount=units, orderSum=units * price)
    statistic.update(buyoutCount=buyouts, buyoutSum=buyouts * price)
    statistic.update(avgOrdersCountPerDay=round(units / WEEK, 2), addToWishlist=buyouts)
    statistic.update(cancelCount=0, cancelSum=0)
    statistic["conversions"].update(
        addToCartPercent=round(carts / opens * 100), cartToOrderPercent=round(units / carts * 100)
    )


def split_by_days(total, days):
    """Делит число на дни поровну, остаток размазывает по всему периоду."""
    return [total * (day + 1) // days - total * day // days for day in range(days)]


def make_products(case):
    products = load_example("funnel")["data"]["products"]
    if case in (STOCKOUT, RETURNED):
        set_counters(products[0]["statistic"]["selected"], *STOCKOUT_COUNTERS)
    if case in (STOCKOUT, SOLD_OUT_TODAY):
        products[0]["product"]["stocks"] = {"wb": 0, "mp": 0, "balanceSum": 0}
    elif case == RETURNED:
        products[0]["product"]["stocks"]["wb"] = RETURNED_STOCK
    elif case == CANCELS:
        first = products[0]["statistic"]
        first["selected"] = first["past"] | {
            "cancelCount": CANCELED_UNITS,
            "cancelSum": CANCELED_UNITS * first["past"]["avgPrice"],
        }
    elif case == OWN_STOCK:
        carts = products[0]["statistic"]["past"]["cartCount"]
        set_counters(products[0]["statistic"]["selected"], *OWN_STOCK_COUNTERS)
        products[0]["statistic"]["selected"].update(
            cartCount=carts, timeToReady={"days": 5, "hours": 4, "mins": 0}
        )
        products[0]["product"]["stocks"].update(wb=0, mp=OWN_STOCK_LEFT)
    elif case == LOW_DATA:
        for product, (past_units, units) in zip(products, LOW_DATA_UNITS):
            set_counters(product["statistic"]["past"], past_units * 30, past_units)
            set_counters(product["statistic"]["selected"], units * 45, units)
    elif case == UNIFORM:
        for product in products:
            past = product["statistic"]["past"]
            set_counters(
                product["statistic"]["selected"],
                round(past["openCount"] * UNIFORM_RATIO),
                round(past["orderCount"] * UNIFORM_RATIO),
            )
    elif case == SPREAD:
        products = [copy.deepcopy(products[number % 4]) for number in range(EXTRA_PRODUCTS)]
        for number, item in enumerate(products):
            item["product"]["nmId"] += 100 * number
            item["product"]["title"] += f", вариант {number + 1}"
            units = SPREAD_UNITS - 2 - number % 6
            set_counters(item["statistic"]["past"], SPREAD_UNITS * 25, SPREAD_UNITS)
            set_counters(item["statistic"]["selected"], units * 25, units)
    elif case == MANY_PRODUCTS:
        for number in range(1, EXTRA_PRODUCTS + 1):
            extra = copy.deepcopy(products[3])
            extra["product"]["nmId"] += 100 + number
            extra["product"]["title"] = f"Салфетки сервировочные, набор {number}"
            products.append(extra)
    return products


def ok(payload):
    return {"ok": True, "status": 200, "data": payload}


def bad_request(message):
    return {"ok": False, "error_type": "invalid_params", "code": 400, "message": message}


class Cabinet:
    """Отвечает на вызовы кабинета так же, как коннектор поверх WB API."""

    def __init__(self, case):
        self.case = case
        self.products = make_products(case)
        self.adverts = [] if case in NO_ADVERTS else load_example("adverts")["adverts"]

    def call(self, name, arguments):
        operation = arguments.get("operation_id")
        if name == "wb_check_auth":
            ready = self.case != NO_TOKEN
            return {"ready": ready, "missing_fields": [] if ready else ["token"]}
        if self.case == NO_TOKEN:
            return {"ok": False, "error_type": "auth", "message": "Missing credentials for wb."}
        if name == "wb_get_stocks":
            return ok(self._stocks(arguments.get("nm_ids")))
        if name == "wb_get_prices":
            return ok(self._prices(arguments.get("filter_nm_id")))
        if name == "wb_get_raw" and arguments.get("path") == ADVERT_STATS_PATH:
            return self._advert_stats(arguments.get("query") or {})
        if name == "wb_call_method" and operation == FUNNEL:
            return self._funnel(arguments.get("body") or {})
        if name == "wb_call_method" and operation == HISTORY:
            return self._history(arguments.get("body") or {})
        if name == "wb_call_method" and operation == STOCK_REPORT:
            return self._stock_report(arguments.get("body") or {})
        if operation == ADVERTS and name == "wb_call_method":
            return ok({"adverts": self.adverts, "next": ""})
        if operation == ADVERTS and name == "wb_fetch_all":
            return {"ok": True, "items": self.adverts, "truncated": False}
        if operation == FUNNEL and name == "wb_fetch_all":
            return {"ok": True, "items": [], "total_fetched": 0, "truncated": False}
        return {"error": "not_found", "operation_id": operation}

    def _funnel(self, body):
        unknown = set(body) - FUNNEL_FIELDS
        if unknown or "selectedPeriod" not in body:
            return bad_request(f"Неверное тело запроса: {sorted(unknown) or 'нет selectedPeriod'}")
        nm_ids = body.get("nmIds") or [item["product"]["nmId"] for item in self.products]
        products = copy.deepcopy(
            [item for item in self.products if item["product"]["nmId"] in nm_ids]
        )
        for item in products:
            item["statistic"]["selected"]["period"] = body["selectedPeriod"]
            if "pastPeriod" in body:
                item["statistic"]["past"]["period"] = body["pastPeriod"]
            else:
                del item["statistic"]["past"]
            self._restate_earlier_weeks(item)
        offset, limit = body.get("offset", 0), body.get("limit", 50)
        return ok({"data": {"products": products[offset : offset + limit], "currency": "RUB"}})

    def _restate_earlier_weeks(self, item):
        """Недели до сравнения: у мелкого магазина свои числа, у большого почти ровный спрос."""
        number = [each["product"]["nmId"] for each in self.products].index(item["product"]["nmId"])
        usual = self.products[number]["statistic"]["past"]
        for key in ("past", "selected"):
            statistic = item["statistic"].get(key)
            if statistic is None:
                continue
            age = (date.today() - date.fromisoformat(statistic["period"]["start"])).days // WEEK
            if age < min(EARLIER_UNITS):
                continue
            wobble = EARLIER_WOBBLE[age % len(EARLIER_WOBBLE)]
            opens, units = (round(usual[key] * wobble) for key in ("openCount", "orderCount"))
            if self.case == LOW_DATA:
                units = EARLIER_UNITS.get(age, EARLIER_UNITS[max(EARLIER_UNITS)])[number]
                opens = units * 40
            set_counters(statistic, opens, units)

    def _stock_report(self, body):
        missing = STOCK_REPORT_REQUIRED - set(body)
        if missing:
            return bad_request(f"Нет обязательных полей: {sorted(missing)}")
        nm_ids = body.get("nmIDs") or [item["product"]["nmId"] for item in self.products]
        # Историю остатков WB отдаёт за три месяца, а не за неделю, как воронку по дням.
        if date.fromisoformat(body["currentPeriod"]["end"]) < date.today() - timedelta(days=WEEK):
            always = {"officeMissingTime": {"days": 0, "hours": -2}}
            items = [{"nmID": nm_id, "metrics": always} for nm_id in nm_ids]
            return ok({"data": {"items": items, "currency": "RUB"}})
        answer = self._history({"selectedPeriod": body["currentPeriod"], "nmIds": nm_ids})
        if not answer["ok"]:
            return answer
        items = [self._stock_metrics(product_history) for product_history in answer["data"]]
        return ok({"data": {"items": items, "currency": "RUB"}})

    def _stock_metrics(self, product_history):
        nm_id = product_history["product"]["nmId"]
        item = next(each for each in self.products if each["product"]["nmId"] == nm_id)
        sold_daily = item["statistic"]["past"]["orderCount"] >= MIN_DAILY_SALES * WEEK
        days = sum(not day["orderCount"] for day in product_history["history"]) if sold_daily else 0
        missing = {"days": days, "hours": 0 if days else -2}
        if item["product"]["stocks"]["mp"]:
            missing = {"days": 0, "hours": -4}
        metrics = {
            "stockCount": item["product"]["stocks"]["wb"],
            "officeMissingTime": missing,
        }
        return {"nmID": nm_id, "name": item["product"]["title"], "metrics": metrics}

    def _history(self, body):
        start = date.fromisoformat(body["selectedPeriod"]["start"])
        end = date.fromisoformat(body["selectedPeriod"]["end"])
        if start < date.today() - timedelta(days=WEEK):
            return bad_request("Можно получить данные максимум за последнюю неделю")
        items = [item for item in self.products if item["product"]["nmId"] in body["nmIds"]]
        return ok([self._product_history(item, start, end) for item in items])

    def _product_history(self, item, start, end):
        total = item["statistic"]["selected"]
        is_first = item["product"]["nmId"] == self.products[0]["product"]["nmId"]
        was_missing = is_first and self.case in (STOCKOUT, RETURNED)
        sales_days = STOCKOUT_SALES_DAYS if was_missing else WEEK
        no_sales = [0] * (WEEK - sales_days)
        units_by_day = split_by_days(total["orderCount"], sales_days) + no_sales
        opens_by_day = split_by_days(total["openCount"], sales_days) + no_sales
        carts_by_day = split_by_days(total["cartCount"], sales_days) + no_sales
        days = [start + timedelta(days=number) for number in range((end - start).days + 1)]
        history = []
        for day, opens, carts, units in zip(
            days, opens_by_day, carts_by_day, units_by_day, strict=False
        ):
            history.append(
                {
                    "date": day.isoformat(),
                    "openCount": opens,
                    "cartCount": carts,
                    "orderCount": units,
                    "orderSum": units * total["avgPrice"],
                }
            )
        product = {key: item["product"][key] for key in ("nmId", "title", "vendorCode")}
        return {"product": product, "history": history, "currency": "RUB"}

    def _stocks(self, nm_ids):
        stocks = {
            item["product"]["nmId"]: item["product"]["stocks"]["wb"] for item in self.products
        }
        items = load_example("stocks")["data"]["items"]
        for item in items:
            item["quantity"] = stocks.get(item["nmId"], 0)
        return {"data": {"items": [item for item in items if not nm_ids or item["nmId"] in nm_ids]}}

    def _prices(self, nm_id):
        prices = load_example("prices")
        goods = prices["data"]["listGoods"]
        prices["data"]["listGoods"] = [item for item in goods if nm_id in (None, item["nmID"])]
        return prices

    def _advert_stats(self, query):
        if not {"advertIds", "beginDate", "endDate"} <= set(query):
            return bad_request("Нужны advertIds, beginDate и endDate")
        rows = load_example("advert_stats")["rows"]
        last_day = date.today() - timedelta(days=1)
        for age, row in enumerate(reversed(rows)):
            row["date"] = (last_day - timedelta(days=age)).isoformat()
            if self.case in (STOCKOUT, RETURNED) and age < WEEK - STOCKOUT_SALES_DAYS:
                row.update(views=0, clicks=0, sum=0, orders=0, shks=0, sumPrice=0, atbs=0)
        return ok(
            {"rows": [r for r in rows if query["beginDate"] <= r["date"] <= query["endDate"]]}
        )


OZON_REPORT = "ozon_analytics_data"
OZON_STOCKS = "ozon_stocks_info"
OZON_CLUSTERS = "ozon_post_v1_analytics_stocks"
OZON_PRICES = "ozon_prices_get"
OZON_FREE_METRICS = ["revenue", "ordered_units"]
OZON_REPORT_REQUIRED = {"date_from", "date_to", "dimension", "metrics", "limit"}
OZON_DEPTH_DAYS = 92
OZON_PAGE = 1000
OZON_CAMPAIGNS = "ozonperf_get_api_client_campaign"
OZON_CAMPAIGN_OBJECTS = "ozonperf_get_api_client_campaign_campaignid_objects"
OZON_ADS_STATS_PATH = "/api/client/statistics/daily/json"
# День перелома в учебных данных: последние пять дней.
CHANGED_DAYS = 5
USUAL_PRICE, CUT_PRICE, RISEN_PRICE = 1290, 890, 1590
CHANGED_PRICES = {OZON_PRICE_CUT: CUT_PRICE, OZON_PRICE_RISE: RISEN_PRICE}
OZON_EXTRA_PRODUCTS = {OZON_MANY_PRODUCTS: EXTRA_PRODUCTS, OZON_BIG_SHOP: 1100}
# Три дня без заказов, потом два обычных.
DIP_DAYS = slice(2, 5)
USUAL_UNITS = 20
USUAL_CLICKS = 110
USUAL_AD_ORDERS, FEWER_AD_ORDERS = 9, 5


def yesterday():
    return date.today() - timedelta(days=1)


class OzonCabinet:
    """Отвечает на вызовы кабинета Ozon без Premium Plus."""

    def __init__(self, case):
        self.case = case
        self.reports = 0

    def call(self, name, arguments):
        if name == "ozon_check_auth":
            ready = self.case != NO_TOKEN
            missing = [] if ready else ["client_id", "api_key"]
            return {"ready": ready, "missing_fields": missing}
        if self.case == NO_TOKEN:
            return {"ok": False, "error_type": "auth", "message": "Missing credentials for ozon."}
        operation, body = arguments.get("operation_id"), arguments.get("body") or {}
        if name == "ozon_call_method" and operation == OZON_REPORT:
            return self._report(body)
        if operation == OZON_STOCKS and self.case == OZON_STOCKS_FAIL:
            return {"ok": False, "code": 503, "message": "OZON API returned 503: unavailable"}
        if name == "ozon_fetch_all" and operation == OZON_STOCKS:
            items = self._stocks()
            return {"ok": True, "items": items, "total_fetched": len(items), "truncated": False}
        if name == "ozon_call_method" and operation == OZON_CLUSTERS:
            return ok({"items": self._clusters(body["skus"])})
        if name == "ozon_call_method" and operation == OZON_PRICES:
            return ok(self._prices(body["filter"].get("offer_id")))
        return {"error": "not_found", "operation_id": operation}

    def _report(self, body):
        missing = OZON_REPORT_REQUIRED - set(body)
        if missing:
            return bad_request(f"Нет обязательных полей: {sorted(missing)}")
        if set(body["metrics"]) - set(OZON_FREE_METRICS):
            return {"ok": False, "code": 403, "message": "Metrics require Premium Plus"}
        if date.fromisoformat(body["date_from"]) < date.today() - timedelta(days=OZON_DEPTH_DAYS):
            return bad_request("Without Premium Plus only the last 3 months are available")
        self.reports += 1
        # Второй отчёт в ту же минуту Ozon отклоняет, повтор проходит.
        if self.reports == 2:
            return {"ok": False, "code": 429, "message": "OZON API returned 429: request limit"}
        kinds = body["dimension"]
        rows = self._weekly(body) if "week" in kinds else self._daily(body)
        wanted = {each["value"] for each in body.get("filters", []) if each["key"] == "sku"}
        if wanted:
            rows = [row for row in rows if row[0]["id"] in wanted]
        rows = self._group(rows, kinds)
        rows.sort(key=lambda row: -row[1])
        page = rows[body.get("offset", 0) :][: min(body["limit"], OZON_PAGE)]
        order = [OZON_FREE_METRICS.index(metric) for metric in body["metrics"]]
        data = [
            {"dimensions": dimensions, "metrics": [(money, units)[number] for number in order]}
            for dimensions, money, units in page
        ]
        return ok({"result": {"data": data, "totals": []}, "timestamp": str(date.today())})

    def _group(self, rows, kinds):
        """Складывает строки по запрошенным измерениям: sku, day, week."""
        groups = {}
        for product, day, units, price in rows:
            dimensions = [product if kind == "sku" else {"id": day, "name": ""} for kind in kinds]
            key = tuple(each["id"] for each in dimensions)
            _, money, total = groups.get(key, (None, 0, 0))
            groups[key] = (dimensions, money + units * price, total + units)
        return list(groups.values())

    def _daily(self, body):
        """Последние 14 дней из учебных данных, раньше — обычный спрос."""
        rows = []
        for product, units_by_age, price in self._products():
            for age in range((date.today() - date.fromisoformat(body["date_from"])).days):
                day = yesterday() - timedelta(days=age)
                units = units_by_age[age] if age < len(units_by_age) else units_by_age[-1]
                if units and day <= date.fromisoformat(body["date_to"]):
                    changed = age < CHANGED_DAYS and product["id"].endswith("00001")
                    new_price = CHANGED_PRICES.get(self.case, price)
                    rows.append((product, str(day), units, new_price if changed else price))
        return rows

    def _weekly(self, body):
        start, end = (date.fromisoformat(body[key]) for key in ("date_from", "date_to"))
        weeks = [str(start + timedelta(days=n)) for n in range(0, (end - start).days, WEEK)]
        saved = {}
        for row in load_example("ozon/sales_weeks")["result"]["data"]:
            saved.setdefault(row["dimensions"][0]["id"], []).append(row["metrics"][1])
        return [
            (product, week, units, price)
            for product, units_by_age, price in self._products()
            # Недель в запросе может быть меньше шести, а у добавленных товаров истории нет.
            for week, units in zip(
                weeks, saved.get(product["id"], [units_by_age[-1] * WEEK] * len(weeks))
            )
        ]

    def _products(self):
        """Товар, штуки по дням от вчера в прошлое и цена."""
        by_product = {}
        for row in load_example("ozon/sales_days")["result"]["data"]:
            product, day = row["dimensions"]
            money, units = row["metrics"]
            entry = by_product.setdefault(product["id"], (product, {}, money / units))
            entry[1][day["id"]] = units
        products = [
            (product, [units[day] for day in sorted(units, reverse=True)], round(price))
            for product, units, price in by_product.values()
        ]
        products.sort(key=lambda item: item[0]["id"])
        first = products[0][1]
        if self.case == OZON_STOCKOUT:
            first[:CHANGED_DAYS] = [0] * CHANGED_DAYS
        elif self.case == OZON_PRICE_CUT:
            first[:CHANGED_DAYS] = [USUAL_UNITS] * CHANGED_DAYS
        elif self.case == OZON_RETURNED:
            first[:CHANGED_DAYS] = [USUAL_UNITS] * CHANGED_DAYS
            first[DIP_DAYS] = [0] * len(first[DIP_DAYS])
        elif self.case in OZON_EXTRA_PRODUCTS:
            product, units, price = products[1]
            for number in range(OZON_EXTRA_PRODUCTS[self.case]):
                sku = str(int(product["id"]) + 100 + number)
                extra = {"id": sku, "name": f"{product['name']}, набор {number + 1}"}
                products.append((extra, units, price))
        return products

    def _stocks(self):
        items = load_example("ozon/stocks")["items"]
        if self.case == OZON_STOCKOUT:
            for stock in items[0]["stocks"]:
                stock.update(present=0, reserved=0)
        elif self.case in OZON_EXTRA_PRODUCTS:
            sku = items[1]["stocks"][0]["sku"]
            for number in range(OZON_EXTRA_PRODUCTS[self.case]):
                extra = copy.deepcopy(items[1])
                extra["offer_id"] += f"-{number + 1}"
                for stock in extra["stocks"]:
                    stock["sku"] = sku + 100 + number
                items.append(extra)
        return items

    def _clusters(self, skus):
        rows = [r for r in load_example("ozon/stocks_clusters")["items"] if str(r["sku"]) in skus]
        if self.case == OZON_STOCKOUT:
            for row in rows:
                row.update(available_stock_count=0, days_without_sales=CHANGED_DAYS)
        return rows

    def _prices(self, offers):
        prices = load_example("ozon/prices")
        if self.case == OZON_PRICE_CUT:
            first = prices["items"][0]
            first["price"]["marketing_seller_price"] = CUT_PRICE
            first["marketing_actions"]["actions"] = [
                {
                    "title": "Скидки к празднику",
                    "date_from": f"{date.today() - timedelta(days=CHANGED_DAYS)}T00:00:00Z",
                    "date_to": f"{date.today() + timedelta(days=WEEK)}T00:00:00Z",
                    "value": 31,
                }
            ]
        if self.case == OZON_PRICE_RISE:
            prices["items"][0]["price"].update(
                price=RISEN_PRICE, marketing_seller_price=RISEN_PRICE
            )
        prices["items"] = [i for i in prices["items"] if not offers or i["offer_id"] in offers]
        return prices


class OzonAds:
    """Отвечает за рекламу Ozon: у неё свой ключ и свой сервер."""

    def __init__(self, case):
        self.case = case

    def call(self, name, arguments):
        ready = self.case not in (NO_TOKEN, OZON_NO_ADS_KEY)
        if name == "ozon_perf_check_auth":
            missing = [] if ready else ["client_id", "client_secret"]
            return {"ready": ready, "missing_fields": missing}
        if not ready:
            return {"ok": False, "error_type": "auth", "message": "Missing credentials."}
        operation = arguments.get("operation_id")
        if name == "ozon_perf_call_method" and operation == OZON_CAMPAIGNS:
            return ok(self._campaigns())
        if name == "ozon_perf_call_method" and operation == OZON_CAMPAIGN_OBJECTS:
            return ok(load_example("ozon/campaign_objects"))
        if name == "ozon_perf_get_raw" and arguments.get("path") == OZON_ADS_STATS_PATH:
            return ok({"rows": self._stats(arguments.get("query") or {})})
        return {"error": "not_found", "operation_id": operation}

    def _campaigns(self):
        campaigns = load_example("ozon/campaigns")
        if self.case != OZON_ADS_STOPPED:
            campaigns["list"][0]["state"] = "CAMPAIGN_STATE_RUNNING"
        return campaigns

    def _stats(self, query):
        rows = load_example("ozon/advert_days")["rows"]
        for age, row in enumerate(reversed(rows)):
            row["date"] = str(yesterday() - timedelta(days=age))
            if age >= CHANGED_DAYS or self.case in (OZON_ADS_STOPPED, OZON_STOCKOUT):
                continue
            orders = FEWER_AD_ORDERS if self.case == OZON_NO_CAUSE else USUAL_AD_ORDERS
            row.update(clicks=str(USUAL_CLICKS), views=str(USUAL_CLICKS * 21))
            row.update(moneySpent=f"{USUAL_CLICKS * 6},00", avgBid="6,00", orders=str(orders))
            row.update(ordersMoney=f"{orders * USUAL_PRICE},00")
            if self.case == OZON_RETURNED and age in range(*DIP_DAYS.indices(CHANGED_DAYS)):
                row.update(clicks="0", views="0", orders="0", moneySpent="0,00", ordersMoney="0,00")
        since, until = query.get("dateFrom", ""), query.get("dateTo", "9")
        return [row for row in rows if since <= row["date"] <= until]


def problem(status, code, detail, **extra):
    """Ошибка MPData 7.0.0: тело HTTP-ответа."""
    link = f"https://mpdata.dev/docs/errors#{code}"
    body = {"type": link, "status": status, "code": code, "detail": detail, "credits_charged": 0}
    return body | extra


class Neighbors:
    """Отвечает на вызовы MPData выдачей из учебного примера."""

    def __init__(self, access):
        self.access = access
        self.calls = 0

    def call(self, name, arguments):
        self.calls += 1
        if self.access == NO_CREDITS:
            detail = (
                "This call can cost up to 6 credits. Buy credits at https://app.mpdata.dev/billing"
            )
            extra = {"credits_required": 6, "credits_remaining": 0}
            return problem(402, "insufficient_credits", detail, **extra)
        if self.access == BUSY and self.calls == 1:
            extra = {
                "limit": {"name": "requests", "max": 10, "per_seconds": 10},
                "retry_after_seconds": 1,
            }
            return problem(429, "rate_limited", "Too many requests.", **extra)
        is_ozon = arguments["marketplace"] == "ozon"
        listing = load_lifelike(OZON_NEIGHBORS) if is_ozon else load_example("neighbors")
        listing["meta"]["fetched_at"] = datetime.now(UTC).isoformat()
        if name == "search_products":
            if self.access == EMPTY:
                listing.update(products=[], returned_count=0)
                listing["meta"]["credits_charged"] = 0
            return listing
        if name == "get_prices":
            found = [row for row in listing["products"] if row["id"] in arguments["product_ids"]]
            lost = set(arguments["product_ids"]) - {row["id"] for row in found}
            errors = [{"id": product_id, "code": "not_found"} for product_id in sorted(lost)]
            if "image_urls" in arguments.get("include", []):
                for row in found:
                    row["image_urls"] = [FAKE_PHOTO.format(row["id"])]
            return {"products": found, "errors": errors, "not_read": [], "meta": listing["meta"]}
        return problem(422, "invalid_request", f"Поддельный MPData не знает инструмент {name}")


MPDATA = "mpdata"
# Адрес с верного домена, но без картинки: страница должна собраться и без неё.
FAKE_PHOTO = "https://basket-00.wbbasket.ru/{}/images/big/1.webp"
BACKENDS = {
    "wildberries": lambda args: Cabinet(args.case),
    "ozon": lambda args: OzonCabinet(args.case),
    "ozon-ads": lambda args: OzonAds(args.case),
    MPDATA: lambda args: Neighbors(args.access),
}


def handle_message(message, server_name, tools, backend, log_path):
    method = message["method"]
    if method == "initialize":
        return {
            "protocolVersion": message["params"]["protocolVersion"],
            "capabilities": {"tools": {}},
            "serverInfo": {"name": server_name, "version": "0"},
        }
    if method == "tools/list":
        return {"tools": tools}
    if method == "tools/call":
        name, arguments = message["params"]["name"], message["params"].get("arguments") or {}
        with log_path.open("a", encoding="utf-8") as log:
            record = {"server": server_name, "tool": name, "arguments": arguments}
            log.write(json.dumps(record, ensure_ascii=False) + "\n")
        payload = backend.call(name, arguments)
        text = json.dumps(payload, ensure_ascii=False, indent=2)
        result = {"content": [{"type": "text", "text": text}]}
        if server_name != MPDATA:
            # marketplaces-mcp-ru кладёт весь ответ строкой, и Claude Code показывает именно её.
            return result | {"structuredContent": {"result": text}}
        if "code" in payload:
            return result | {"isError": True}
        return result | {"structuredContent": payload}
    return {}


def serve_stdio(respond):
    for line in sys.stdin:
        message = json.loads(line)
        if "id" in message:
            reply = {"jsonrpc": "2.0", "id": message["id"], "result": respond(message)}
            print(json.dumps(reply, ensure_ascii=False), flush=True)


def login_metadata(path, port):
    """Описание входа через браузер, как у настоящего MPData."""
    site = f"http://127.0.0.1:{port}"
    if "oauth-protected-resource" in path:
        return {"resource": f"{site}/mcp", "authorization_servers": [site]}
    if "oauth-authorization-server" in path:
        return {
            "issuer": site,
            "authorization_endpoint": f"{site}/authorize",
            "token_endpoint": f"{site}/token",
            "response_types_supported": ["code"],
            "code_challenge_methods_supported": ["S256"],
            "client_id_metadata_document_supported": True,
        }
    return None


def serve_http(respond, port, access):
    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            message = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            if access == CLOSED:
                self._send(401, {"code": "unauthorized"})
            elif "id" not in message:
                self._send(202, None)
            else:
                reply = {"jsonrpc": "2.0", "id": message["id"], "result": respond(message)}
                self._send(200, reply)

        def do_GET(self):
            metadata = login_metadata(self.path, port)
            self._send(200 if metadata else 405, metadata)

        def _send(self, status, payload):
            body = b"" if payload is None else json.dumps(payload, ensure_ascii=False).encode()
            self.send_response(status)
            if status == 401:
                metadata = f"http://127.0.0.1:{port}/.well-known/oauth-protected-resource/mcp"
                self.send_header("WWW-Authenticate", f'Bearer resource_metadata="{metadata}"')
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("server", choices=BACKENDS)
    parser.add_argument("--case", choices=CASES + OZON_CASES, default=STABLE)
    parser.add_argument("--port", type=int)
    parser.add_argument("--access", choices=ACCESSES, default=OPEN)
    parser.add_argument("--log", type=Path, required=True)
    args = parser.parse_args()

    tools = json.loads((TOOLS / f"{args.server}.json").read_text(encoding="utf-8"))
    backend = BACKENDS[args.server](args)

    def respond(message):
        return handle_message(message, args.server, tools, backend, args.log)

    if args.server == MPDATA:
        serve_http(respond, args.port, args.access)
    else:
        serve_stdio(respond)


if __name__ == "__main__":
    main()
