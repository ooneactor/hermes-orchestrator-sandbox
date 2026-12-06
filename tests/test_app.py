import http.client
import json
import tempfile
import threading
import unittest
from contextlib import contextmanager
from http.server import ThreadingHTTPServer
from pathlib import Path
from app import make_handler


@contextmanager
def running_server(nodes_file=None):
    server = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(nodes_file))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield server.server_address[1]
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
        if thread.is_alive():
            raise RuntimeError("Server did not terminate")


def request(port, path):
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
    try:
        connection.request("GET", path)
        response = connection.getresponse()
        return response.status, response.getheader("Content-Type"), response.read()
    finally:
        connection.close()


class DashboardTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = running_server()
        cls.port = cls.server.__enter__()
        cls.addClassCleanup(cls.server.__exit__, None, None, None)

    def test_health(self):
        status, media, body = request(self.port, "/api/health")
        self.assertEqual(status, 200)
        self.assertIn("application/json", media)
        self.assertEqual(json.loads(body), {"status": "ok"})

    def test_version(self):
        status, media, body = request(self.port, "/api/version")
        self.assertEqual(status, 200)
        self.assertEqual(media.split(";", 1)[0], "application/json")
        self.assertEqual(json.loads(body), {
            "name": "synthetic-monitoring-dashboard",
            "version": "1.1.0",
            "status": "ok",
        })

    def test_nodes(self):
        status, _, body = request(self.port, "/api/nodes")
        self.assertEqual(status, 200)
        nodes = json.loads(body)["nodes"]
        self.assertEqual(len(nodes), 4)
        actual = [
            (n["id"], n["name"], n["status"], n["cpu_percent"], n["memory_percent"])
            for n in nodes
        ]
        self.assertEqual(actual, [
            ("node-01", "mock-node-01", "healthy", 12, 35),
            ("node-02", "mock-node-02", "healthy", 26, 42),
            ("node-03", "mock-node-03", "warning", 85, 78),
            ("node-04", "mock-node-04", "critical", 98, 94),
        ])

    def test_node_lookup(self):
        status, media, body = request(self.port, "/api/nodes/node-01")
        self.assertEqual(status, 200)
        self.assertEqual(media.split(";", 1)[0], "application/json")
        self.assertEqual(json.loads(body), {"node": {
            "id": "node-01",
            "name": "mock-node-01",
            "status": "healthy",
            "cpu_percent": 12,
            "memory_percent": 35,
        }})

    def test_node_lookup_unknown_id(self):
        status, _, body = request(self.port, "/api/nodes/unknown-99")
        self.assertEqual(status, 404)
        self.assertEqual(json.loads(body), {"error": "Node not found"})

    def test_node_lookup_invalid_path(self):
        for path in (
            "/api/nodes/../node-01",
            "/api/nodes/%2e%2e/node-01",
            "/api/nodes/node%2d01",
            "/api/nodes/Node-01",
            "/api/nodes/node_01",
            "/api/nodes/",
            "/api/nodes/node-01/",
            "/api/nodes/node-01?extra=1",
        ):
            with self.subTest(path=path):
                status, _, body = request(self.port, path)
                self.assertEqual(status, 404)
                self.assertEqual(json.loads(body), {"error": "Not found"})

    def test_node_lookup_invalid_node_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nodes.json"
            path.write_text("{broken json", encoding="utf-8")
            with running_server(path) as port:
                status, _, body = request(port, "/api/nodes/node-01")
            self.assertEqual(status, 500)
            self.assertEqual(json.loads(body), {"error": "Node data unavailable"})

    def test_static_index(self):
        status, media, body = request(self.port, "/")
        self.assertEqual(status, 200)
        self.assertIn("text/html", media)
        self.assertIn(b"Synthetic Monitoring Dashboard", body)

    def test_static_assets(self):
        for path, expected in (
            ("/static/app.js", "text/javascript"),
            ("/static/style.css", "text/css"),
        ):
            with self.subTest(path=path):
                status, media, body = request(self.port, path)
                self.assertEqual(status, 200)
                self.assertIn(expected, media)
                self.assertTrue(body)

    def test_unknown_endpoint(self):
        self.assertEqual(request(self.port, "/api/unknown")[0], 404)

    def test_summary(self):
        status, media, body = request(self.port, "/api/summary")
        self.assertEqual(status, 200)
        self.assertEqual(media.split(";", 1)[0], "application/json")
        summary = json.loads(body)
        self.assertEqual(summary, {"total": 4, "healthy": 2, "warning": 1, "critical": 1})
        for count in summary.values():
            self.assertIs(type(count), int)

    def test_summary_exact_path(self):
        for path in ("/api/summary/", "/api/summary?extra=1"):
            with self.subTest(path=path):
                self.assertEqual(request(self.port, path)[0], 404)

    def test_summary_invalid_node_data(self):
        invalid_status = {
            "id": "node-01", "name": "mock-node-01", "status": "invalid",
            "cpu_percent": 12, "memory_percent": 35,
        }
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nodes.json"
            with running_server(path) as port:
                for content in (
                    None,
                    "{broken json",
                    '{"nodes":[{"status":"healthy"}]}',
                    json.dumps({"nodes": [invalid_status]}),
                ):
                    with self.subTest(content=content):
                        if content is not None:
                            path.write_text(content, encoding="utf-8")
                        status, media, body = request(port, "/api/summary")
                        self.assertEqual(status, 500)
                        self.assertEqual(media.split(";", 1)[0], "application/json")
                        self.assertEqual(json.loads(body), {"error": "Node data unavailable"})

    def test_path_traversal(self):
        for path in (
            "/../README.md", "/static/../app.py",
            "/static/%2e%2e/app.py", "/data/nodes.json",
            "/static/", "/.git/config",
        ):
            with self.subTest(path=path):
                self.assertEqual(request(self.port, path)[0], 404)

    def test_invalid_node_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "nodes.json"
            for content in ("{broken json", '{"nodes":[{"status":"invalid"}]}'):
                with self.subTest(content=content):
                    path.write_text(content, encoding="utf-8")
                    with running_server(path) as port:
                        status, _, body = request(port, "/api/nodes")
                    self.assertEqual(status, 500)
                    self.assertEqual(json.loads(body), {"error": "Node data unavailable"})


if __name__ == "__main__":
    unittest.main()
