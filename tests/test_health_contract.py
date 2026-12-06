import json
import threading
import unittest
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from app import make_handler


class HealthContractTests(unittest.TestCase):
    def setUp(self):
        data_file = Path(__file__).resolve().parent.parent / "data" / "nodes.json"
        handler = make_handler(data_file)
        self.server = ThreadingHTTPServer(("127.0.0.1", 0), handler)
        self.port = self.server.server_address[1]
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)

    def test_health_returns_json_ok_status(self):
        url = f"http://127.0.0.1:{self.port}/api/health"
        with urllib.request.urlopen(url, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            self.assertIn("application/json", resp.headers.get("Content-Type", ""))
            payload = json.loads(resp.read().decode("utf-8"))
        self.assertEqual(payload.get("status"), "ok")

    def test_nodes_returns_non_empty_node_list(self):
        url = f"http://127.0.0.1:{self.port}/api/nodes"
        with urllib.request.urlopen(url, timeout=5) as resp:
            self.assertEqual(resp.status, 200)
            payload = json.loads(resp.read().decode("utf-8"))
        self.assertIsInstance(payload.get("nodes"), list)
        self.assertGreater(len(payload["nodes"]), 0)


if __name__ == "__main__":
    unittest.main()
