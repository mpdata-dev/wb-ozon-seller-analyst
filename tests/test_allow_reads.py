import json
import re
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOOK = ROOT / "hooks" / "allow_reads.py"
REFERENCES = ROOT / "skills" / "seller-analyst" / "references"
CALLS = (REFERENCES / "calls.md", REFERENCES / "ozon.md")
TOOLS = ROOT / "tests" / "tools"
sys.path.insert(0, str(HOOK.parent))

import allow_reads

# Меняют данные, но в marketplaces-mcp-ru 0.10.0 помечены как чтение.
MISLABELED_WRITES = {
    "wb_get_adv_delete": "/adv/v0/delete",
    "wb_get_adv_stop": "/adv/v0/stop",
    "wb_get_adv_start": "/adv/v0/start",
    "wb_get_adv_pause": "/adv/v0/pause",
    "wb_post_api_warehouses": "/api/v3/warehouses",
    "wb_post_api_feedbacks_answer": "/api/v1/feedbacks/answer",
    "wb_post_api_feedbacks_order_return": "/api/v1/feedbacks/order/return",
    "wb_post_api_feedbacks_pins": "/api/feedbacks/v1/pins",
    "ozonperf_get_api_client_campaign_all_sku_promo_activate": (
        "/api/client/campaign/all_sku_promo/activate"
    ),
    "ozonperf_get_api_client_campaign_all_sku_promo_deactivate": (
        "/api/client/campaign/all_sku_promo/deactivate"
    ),
}
OZON_WRITES = {
    "ozon_prices_update": "/v1/product/import/prices",
    "ozon_actions_products_update": "/v1/actions/products/update",
    "ozonperf_post_api_client_campaign_campaignid_deactivate": (
        "/api/client/campaign/{campaignId}/deactivate"
    ),
    "ozonperf_post_api_client_campaign_campaignid_products_delete": (
        "/api/client/campaign/{campaignId}/products/delete"
    ),
}
CHECKS = {"wb_check_auth", "ozon_check_auth", "ozon_perf_check_auth"}
READ_TOOLS = CHECKS | {
    "wb_call_method",
    "wb_fetch_all",
    "wb_get_raw",
    "wb_get_prices",
    "wb_get_stocks",
    "ozon_call_method",
    "ozon_fetch_all",
    "ozon_perf_call_method",
    "ozon_perf_get_raw",
}
SERVICES = ("wb", "ozon", "ozon_perf")
CATALOG_ACTIONS = ("call_method", "fetch_all", "write_method", "delete_method")
RAW_ACTIONS = ("get_raw", "write_raw", "delete_raw")
OZON_ADS_HOST = "api-performance.ozon.ru"
OZON_STATS_PATH = "/api/client/statistics/daily/json"
STATS_PATH = "/api/advert/v4/fullstats"
ADVERT_HOST = "advert-api.wildberries.ru"


def documented_calls():
    """Достаёт вызовы кабинета из справочников: и примеры целиком, и инструменты в строке."""
    text = "\n".join(path.read_text(encoding="utf-8") for path in CALLS)
    blocks = re.findall(r"```json\n((?:wb|ozon)_\w+)\n(\{.*?\})\n```", text, re.DOTALL)
    inline = re.findall(r"инструмент `(wb_\w+)` с `(\{.*?\})`", text)
    return [(tool, json.loads(arguments)) for tool, arguments in blocks + inline]


class AllowReadsTest(unittest.TestCase):
    def test_documented_calls_pass(self):
        calls = documented_calls()
        self.assertEqual({tool for tool, _ in calls}, READ_TOOLS - CHECKS)
        for tool, arguments in [*calls, *((tool, {}) for tool in CHECKS)]:
            with self.subTest(tool=tool, arguments=arguments):
                self.assertTrue(allow_reads.is_allowed(tool, arguments))

    def test_writes_are_denied(self):
        for operation, path in (MISLABELED_WRITES | OZON_WRITES).items():
            for service in SERVICES:
                for action in CATALOG_ACTIONS:
                    with self.subTest(operation=operation, service=service, action=action):
                        call = {"operation_id": operation, "path_values": {"campaignId": "1"}}
                        self.assertFalse(allow_reads.is_allowed(f"{service}_{action}", call))
                for action in RAW_ACTIONS:
                    for host in (ADVERT_HOST, OZON_ADS_HOST, "api-seller.ozon.ru"):
                        with self.subTest(path=path, service=service, action=action):
                            call = {"path": path, "host": host, "query": {"id": 1}}
                            self.assertFalse(allow_reads.is_allowed(f"{service}_{action}", call))

    def test_every_other_tool_is_denied(self):
        files = (TOOLS / f"{cabinet}.json" for cabinet in allow_reads.CABINETS)
        tools = {
            tool["name"] for file in files for tool in json.loads(file.read_text(encoding="utf-8"))
        }
        self.assertLess(READ_TOOLS, tools)
        for tool in tools - READ_TOOLS:
            with self.subTest(tool):
                self.assertFalse(allow_reads.is_allowed(tool, {}))

    def test_campaign_number_cannot_become_another_address(self):
        operation = "ozonperf_get_api_client_campaign_campaignid_objects"
        for value, allowed in (("88000001", True), ("all_sku_promo/activate?x=", False)):
            call = {"operation_id": operation, "path_values": {"campaignId": value}}
            self.assertEqual(allow_reads.is_allowed("ozon_perf_call_method", call), allowed)

    def test_ozon_raw_call_must_match_exactly(self):
        call = {"path": OZON_STATS_PATH, "host": OZON_ADS_HOST}
        self.assertTrue(allow_reads.is_allowed("ozon_perf_get_raw", call))
        self.assertFalse(allow_reads.is_allowed("ozon_get_raw", call))
        self.assertFalse(allow_reads.is_allowed("ozon_perf_get_raw", call | {"method": "POST"}))

    def test_raw_call_must_match_exactly(self):
        for changed in (
            {"path": "/adv/v0/delete?x=/api/advert/v4/fullstats"},
            {"path": f"{STATS_PATH}/../../../../adv/v0/delete"},
            {"host": "feedbacks-api.wildberries.ru"},
            {"method": "POST"},
        ):
            with self.subTest(changed):
                call = {"path": STATS_PATH, "host": ADVERT_HOST} | changed
                self.assertFalse(allow_reads.is_allowed("wb_get_raw", call))


class HookCommandTest(unittest.TestCase):
    def run_hook(self, stdin):
        return subprocess.run(
            [sys.executable, HOOK], check=False, input=stdin, capture_output=True, text=True
        )

    def call(self, tool, arguments, cabinet="wildberries"):
        name = f"{allow_reads.SERVER_PREFIX}{cabinet}__{tool}"
        return self.run_hook(json.dumps({"tool_name": name, "tool_input": arguments}))

    def test_denial_explains_itself(self):
        result = self.call("wb_call_method", {"operation_id": "wb_get_adv_delete"})
        decision = json.loads(result.stdout)["hookSpecificOutput"]
        self.assertEqual(decision["permissionDecision"], "deny")
        self.assertIn("wb_get_adv_delete", decision["permissionDecisionReason"])

    def test_ozon_price_change_is_denied(self):
        price = {"offer_id": "ORG-3", "price": "990", "confirm_write": True}
        decision = json.loads(self.call("ozon_set_price", price, "ozon").stdout)
        self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "deny")

    def test_allowed_call_needs_no_question(self):
        checks = zip(allow_reads.CABINETS, ("wb_", "ozon_", "ozon_perf_"), strict=True)
        for cabinet, prefix in checks:
            with self.subTest(cabinet):
                decision = json.loads(self.call(f"{prefix}check_auth", {}, cabinet).stdout)
                self.assertEqual(decision["hookSpecificOutput"]["permissionDecision"], "allow")

    def test_hook_covers_every_cabinet_of_the_plugin(self):
        servers = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]
        self.assertEqual(set(servers) - {"mpdata"}, set(allow_reads.CABINETS))
        matcher = json.loads((HOOK.parent / "hooks.json").read_text(encoding="utf-8"))
        matcher = matcher["hooks"]["PreToolUse"][0]["matcher"]
        for prefix in allow_reads.TOOL_PREFIXES:
            self.assertRegex(f"{prefix}any_tool", f"^{matcher}$")

    def test_only_the_hook_allows_the_cabinet(self):
        # Разрешение в навыке пережило бы выключенные хуки, и удаление ушло бы без вопроса.
        skill = (ROOT / "skills" / "seller-analyst" / "SKILL.md").read_text(encoding="utf-8")
        for prefix in allow_reads.TOOL_PREFIXES:
            self.assertNotIn(prefix, skill.split("---")[1])

    def test_broken_input_is_a_failure_that_blocks(self):
        self.assertNotIn(self.run_hook("не JSON").returncode, (0,))
        handler = json.loads((HOOK.parent / "hooks.json").read_text(encoding="utf-8"))
        handler = handler["hooks"]["PreToolUse"][0]["hooks"][0]
        self.assertEqual(handler["onFailure"], "block")


if __name__ == "__main__":
    unittest.main()
