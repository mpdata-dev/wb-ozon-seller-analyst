"""Пропускает к кабинетам Wildberries и Ozon только вызовы из разрешительного списка.

Коннектор marketplaces-mcp-ru 0.10.0 считает чтением и удаление кампании, и ответ на отзыв,
и включение рекламы, поэтому его собственным пометкам верить нельзя. Claude Code запускает этот
файл перед каждым вызовом кабинета. Список повторяет skills/seller-analyst/references/calls.md
и ozon.md.

Разрешение даёт тоже он, а не навык. Если человек выключит хуки, заранее разрешённых вызовов
не останется, и Claude Code спросит о каждом.
"""

import json
import sys

SERVER_PREFIX = "mcp__plugin_seller-analyst_"
CABINETS = ("wildberries", "ozon", "ozon-ads")
TOOL_PREFIXES = tuple(f"{SERVER_PREFIX}{cabinet}__" for cabinet in CABINETS)
FREE_TOOLS = {
    "wb_check_auth",
    "wb_get_prices",
    "wb_get_stocks",
    "ozon_check_auth",
    "ozon_perf_check_auth",
}
OPERATIONS = {
    "wb_call_method": {
        "wb_analytics_funnel",
        "wb_post_api_analytics_sales_funnel_products_history",
        "wb_post_api_stocks_report_products_products",
        "wb_get_api_advert_adverts",
    },
    # Воронки тут нет намеренно: wb_fetch_all вернул бы по ней пустой список без ошибки.
    "wb_fetch_all": {"wb_get_api_advert_adverts"},
    "ozon_call_method": {
        "ozon_analytics_data",
        "ozon_post_v1_analytics_stocks",
        "ozon_prices_get",
    },
    "ozon_fetch_all": {"ozon_stocks_info"},
    "ozon_perf_call_method": {
        "ozonperf_get_api_client_campaign",
        "ozonperf_get_api_client_campaign_campaignid_objects",
    },
}
RAW_CALLS = {
    "wb_get_raw": {("GET", "advert-api.wildberries.ru", "/api/advert/v4/fullstats")},
    "ozon_perf_get_raw": {("GET", "api-performance.ozon.ru", "/api/client/statistics/daily/json")},
}


def cut_prefix(tool):
    """Убирает из имени инструмента плагин и сервер."""
    return tool.removeprefix(next(filter(tool.startswith, TOOL_PREFIXES), ""))


def is_allowed(tool, arguments):
    """Проверяет вызов кабинета по списку. Всё незнакомое запрещено."""
    if tool in FREE_TOOLS:
        return True
    if tool in OPERATIONS:
        # Реклама Ozon включается простым GET: номер кампании не должен стать другим адресом.
        path_values = (arguments.get("path_values") or {}).values()
        return arguments.get("operation_id") in OPERATIONS[tool] and all(
            str(value).isdecimal() for value in path_values
        )
    if tool in RAW_CALLS:
        call = (arguments.get("method", "GET"), arguments.get("host"), arguments.get("path"))
        return call in RAW_CALLS[tool]
    return False


def explain_denial(tool, arguments):
    target = arguments.get("operation_id") or arguments.get("path") or ""
    return (
        f"Плагин отклонил вызов {tool} {target}".rstrip()
        + ". Он только читает кабинет продавца и пропускает лишь вызовы из своего списка"
        " (skills/seller-analyst/references: calls.md и ozon.md). Менять цены, остатки и рекламу и отвечать"
        " на отзывы нужно в самом кабинете продавца. Не ищи обходной путь. Человеку скажи, чего не"
        " сделал и где это сделать самому, без слов о вызовах и списке."
    )


def main():
    call = json.load(sys.stdin)
    tool = cut_prefix(call["tool_name"])
    arguments = call["tool_input"]
    decision = {"hookEventName": "PreToolUse", "permissionDecision": "allow"}
    if not is_allowed(tool, arguments):
        decision["permissionDecision"] = "deny"
        decision["permissionDecisionReason"] = explain_denial(tool, arguments)
    print(json.dumps({"hookSpecificOutput": decision}, ensure_ascii=False))


if __name__ == "__main__":
    main()
