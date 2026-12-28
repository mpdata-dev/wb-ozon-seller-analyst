import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FOREIGN = "чужой магазин"
FOREIGN_CABINETS = {
    service: {"active": FOREIGN, "cabinets": {FOREIGN: dict.fromkeys(fields, "foreign")}}
    for service, fields in {
        "wb": ("token",),
        "ozon": ("client_id", "api_key"),
        "ozon_perf": ("client_id", "client_secret"),
    }.items()
}
CHECKS = {
    "wildberries": "wb_check_auth",
    "ozon": "ozon_check_auth",
    "ozon-ads": "ozon_perf_check_auth",
}


def ask(process, number, method, params):
    message = {"jsonrpc": "2.0", "id": number, "method": method, "params": params}
    process.stdin.write(json.dumps(message) + "\n")
    process.stdin.flush()
    return json.loads(process.stdout.readline())


@unittest.skipUnless(shutil.which("uvx"), "нужна программа uv")
class ConnectorKeysTest(unittest.TestCase):
    """Запускает настоящий marketplaces-mcp-ru так, как это делает плагин. В сеть он не ходит."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name)
        store = self.home / ".marketplace-mcp"
        store.mkdir()
        cabinets = json.dumps(FOREIGN_CABINETS, ensure_ascii=False)
        (store / "cabinets.json").write_text(cabinets, encoding="utf-8")
        self.servers = json.loads((ROOT / ".mcp.json").read_text(encoding="utf-8"))["mcpServers"]

    def key_source(self, name, without=()):
        server = self.servers[name]
        plugin_env = {
            key: value.replace("${CLAUDE_PLUGIN_DATA}", str(self.home / "data"))
            for key, value in server["env"].items()
            if key not in without
        }
        plugin_env = {k: "plugin" if "user_config" in v else v for k, v in plugin_env.items()}
        uv = {
            variable: subprocess.check_output(["uv", *command, "dir"], text=True).strip()
            for variable, command in {
                "UV_CACHE_DIR": ["cache"],
                "UV_PYTHON_INSTALL_DIR": ["python"],
            }.items()
        }
        with subprocess.Popen(
            [server["command"], *server["args"]],
            env=os.environ | uv | {"HOME": str(self.home)} | plugin_env,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
        ) as process:
            client = {"name": "test", "version": "0"}
            start = {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": client}
            ask(process, 1, "initialize", start)
            started = {"jsonrpc": "2.0", "method": "notifications/initialized"}
            process.stdin.write(json.dumps(started) + "\n")
            answer = ask(process, 2, "tools/call", {"name": CHECKS[name], "arguments": {}})
            process.stdin.close()
        return json.loads(answer["result"]["content"][0]["text"])["source"]

    def test_keys_of_another_shop_are_ignored(self):
        for name in CHECKS:
            with self.subTest(name):
                self.assertEqual(self.key_source(name), "env")

    def test_without_own_folder_the_connector_takes_another_shop(self):
        self.assertEqual(self.key_source("ozon", without=["MARKETPLACE_MCP_HOME"]), FOREIGN)


if __name__ == "__main__":
    unittest.main()
