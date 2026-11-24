import importlib.util
import json
from pathlib import Path
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

ROOT = Path(__file__).resolve().parents[1]
def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

mcp = load("mcp_server")
entry = load("entrypoint")

class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(("127.0.0.1", 0), mcp.make_handler("test-token"))
        cls.url = "http://127.0.0.1:" + str(cls.server.server_port)
        cls.thread = threading.Thread(target=cls.server.serve_forever)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()
        cls.thread.join()
        cls.server.server_close()

    def rpc(self, method, params=None, notification=False, token="test-token"):
        body = {"jsonrpc": "2.0", "method": method, "params": params or {}}
        if not notification:
            body["id"] = 1
        req = urllib.request.Request(self.url + "/mcp", data=json.dumps(body).encode(), headers={"Authorization": "Bearer " + token, "Content-Type": "application/json", "Accept": "application/json, text/event-stream"})
        with urllib.request.urlopen(req, timeout=2) as response:
            data = response.read()
            return response.status, json.loads(data) if data else None

    def test_initialize(self):
        _, data = self.rpc("initialize", {"protocolVersion": "2025-03-26"})
        self.assertEqual(data["result"]["protocolVersion"], "2025-03-26")

    def test_tools(self):
        self.assertEqual(self.rpc("tools/list")[1]["result"]["tools"][0]["name"], "echo")

    def test_echo(self):
        result = self.rpc("tools/call", {"name": "echo", "arguments": {"text": "hello"}})[1]
        self.assertEqual(result["result"]["content"][0]["text"], "hello")

    def test_notification(self):
        self.assertEqual(self.rpc("notifications/initialized", notification=True), (202, None))

    def test_auth(self):
        with self.assertRaises(urllib.error.HTTPError) as error:
            self.rpc("tools/list", token="wrong")
        self.assertEqual(error.exception.code, 401)

    def test_unknown_method(self):
        self.assertEqual(self.rpc("unknown")[1]["error"]["code"], -32601)

    def test_health(self):
        with urllib.request.urlopen(self.url + "/health") as response:
            self.assertEqual(response.status, 200)

    def test_custom_configuration(self):
        config = entry.build_config({"OPENCODE_MCP_TOKEN": "local-token", "CUSTOM_OPENAI_ENDPOINT": "http://llm/v1", "CUSTOM_OPENAI_MODELS": "model-a,model-b", "CUSTOM_MCP_ENDPOINT": "https://mcp.example/mcp", "CUSTOM_MCP_TOKEN": "remote-token"})
        self.assertEqual(set(config["provider"]["custom_openai"]["models"]), {"model-a", "model-b"})
        self.assertEqual(config["mcp"]["custom"]["headers"]["Authorization"], "Bearer remote-token")
        self.assertIn("integrated", config["mcp"])

    def test_preserve_configuration(self):
        config = entry.build_config({"OPENCODE_MCP_TOKEN": "token", "OPENCODE_CONFIG_CONTENT": '{"model":"openai/existing"}'})
        self.assertEqual(config["model"], "openai/existing")

    def test_invalid_json(self):
        with self.assertRaises(ValueError):
            entry.build_config({"OPENCODE_MCP_TOKEN": "token", "OPENCODE_CONFIG_CONTENT": "broken"})

if __name__ == "__main__":
    unittest.main()
