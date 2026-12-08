import gzip
import http.server
import threading
import unittest

import support  # noqa: F401

import innerpy
from innerpy.transport import UrllibTransport


class Handler(http.server.BaseHTTPRequestHandler):
    hits = {}

    def log_message(self, *args):
        pass

    def do_GET(self):
        count = Handler.hits[self.path] = Handler.hits.get(self.path, 0) + 1
        if self.path == "/flaky" and count < 3:
            self.send_response(503)
            self.end_headers()
        elif self.path == "/limited":
            self.send_response(429)
            self.end_headers()
        elif self.path == "/missing":
            self.send_response(404)
            self.end_headers()
        elif self.path == "/gzip":
            body = gzip.compress(b"zipped")
            self.send_response(200)
            self.send_header("Content-Encoding", "gzip")
            self.end_headers()
            self.wfile.write(body)
        else:
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b"ok " + (self.headers.get("Cookie") or "").encode())

    def do_POST(self):
        length = int(self.headers.get("Content-Length") or 0)
        data = self.rfile.read(length)
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b"echo:" + data)


class TransportTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        cls.base = "http://127.0.0.1:%d" % cls.server.server_address[1]
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown()

    def setUp(self):
        Handler.hits.clear()
        self.sleeps = []
        self.transport = UrllibTransport(proxy=None, retries=2, backoff=1, sleep=self.sleeps.append, cookies={"a": "b"})
        # Never use the environment's proxy for the local test server.
        import urllib.request

        self.transport._opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def test_get_and_cookies(self):
        self.assertEqual(self.transport.request(self.base + "/"), b"ok SOCS=CAI; a=b")

    def test_post(self):
        self.assertEqual(self.transport.request(self.base + "/", data=b"hi"), b"echo:hi")

    def test_retries_server_errors_with_backoff(self):
        self.assertEqual(self.transport.request(self.base + "/flaky")[:2], b"ok")
        self.assertEqual(self.sleeps, [1, 2])

    def test_rate_limit_is_not_retried(self):
        with self.assertRaises(innerpy.RateLimitedError) as caught:
            self.transport.request(self.base + "/limited")
        self.assertEqual(caught.exception.status, 429)
        self.assertEqual(Handler.hits["/limited"], 1)

    def test_client_errors_are_not_retried(self):
        with self.assertRaises(innerpy.NetworkError) as caught:
            self.transport.request(self.base + "/missing")
        self.assertEqual(caught.exception.status, 404)
        self.assertEqual(Handler.hits["/missing"], 1)

    def test_gzip(self):
        self.assertEqual(self.transport.request(self.base + "/gzip"), b"zipped")

    def test_connection_failure_is_network_error(self):
        with self.assertRaises(innerpy.NetworkError) as caught:
            self.transport.request("http://127.0.0.1:1/")
        self.assertIsNone(caught.exception.status)
        self.assertEqual(len(self.sleeps), 2)


if __name__ == "__main__":
    unittest.main()
