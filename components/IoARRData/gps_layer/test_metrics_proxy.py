"""Security tests for the monitoring-only IoARRData metrics proxy."""

from __future__ import annotations

import argparse
from contextlib import closing
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import threading
import unittest
from unittest.mock import patch

from ioarrdata_common.metrics_proxy import (
    MetricsProxyServer,
    host_header,
    loopback_metrics_url,
    loopback_ready_url,
)


class _UpstreamHandler(BaseHTTPRequestHandler):
    def do_GET(self) -> None:  # noqa: N802
        if self.path == "/metrics/" and self.headers.get("Host") == "ioarrdata-gps":
            body = b"ioarrdata_test_metric 1\n"
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        if (
            self.path == "/health/ready/"
            and self.headers.get("Host") == "ioarrdata-gps"
        ):
            body = b'{"status":"ok","database":"available"}\n'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_error(404)

    def log_message(self, format: str, *args: object) -> None:
        del format, args


class MetricsProxyTests(unittest.TestCase):
    def setUp(self) -> None:
        self.upstream = ThreadingHTTPServer(("127.0.0.1", 0), _UpstreamHandler)
        upstream_thread = threading.Thread(
            target=self.upstream.serve_forever, daemon=True
        )
        upstream_thread.start()
        upstream = f"http://127.0.0.1:{self.upstream.server_port}"
        self.proxy = MetricsProxyServer(
            ("127.0.0.1", 0),
            f"{upstream}/metrics/",
            f"{upstream}/health/ready/",
            "ioarrdata-gps",
            1.0,
        )
        proxy_thread = threading.Thread(target=self.proxy.serve_forever, daemon=True)
        proxy_thread.start()

    def tearDown(self) -> None:
        self.proxy.shutdown()
        self.proxy.server_close()
        self.upstream.shutdown()
        self.upstream.server_close()

    def test_proxy_exposes_metrics_but_never_application_paths(self) -> None:
        with closing(
            HTTPConnection("127.0.0.1", self.proxy.server_port, timeout=2)
        ) as client:
            client.request("GET", "/metrics")
            with client.getresponse() as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.read(), b"ioarrdata_test_metric 1\n")
            client.request("GET", "/readyz")
            with client.getresponse() as response:
                self.assertEqual(response.status, 200)
            client.request("GET", "/api/wildfi/gps/")
            with client.getresponse() as response:
                self.assertEqual(response.status, 404)

    def test_proxy_does_not_follow_upstream_redirects(self) -> None:
        paths: list[str] = []

        def redirect(handler: _UpstreamHandler) -> None:
            paths.append(handler.path)
            handler.send_response(302)
            handler.send_header("Location", "/health/ready/")
            handler.end_headers()

        with (
            patch.object(_UpstreamHandler, "do_GET", redirect),
            closing(
                HTTPConnection("127.0.0.1", self.proxy.server_port, timeout=2)
            ) as client,
        ):
            client.request("GET", "/metrics")
            with client.getresponse() as response:
                self.assertEqual(response.status, 503)
        self.assertEqual(paths, ["/metrics/"])

    def test_upstream_must_be_explicit_loopback_metrics_path(self) -> None:
        self.assertEqual(
            loopback_metrics_url("http://127.0.0.1:7001/metrics/"),
            "http://127.0.0.1:7001/metrics/",
        )
        self.assertEqual(
            loopback_ready_url("http://127.0.0.1:7001/health/ready/"),
            "http://127.0.0.1:7001/health/ready/",
        )
        for value in (
            "https://127.0.0.1:7001/metrics/",
            "http://@127.0.0.1:7001/metrics/",
            "http://127.0.0.1:7001/metrics/;extra",
            "http://ioarrdata-gps:7001/metrics/",
            "http://127.0.0.1:7001/api/wildfi/gps/",
        ):
            with (
                self.subTest(value=value),
                self.assertRaises(
                    argparse.ArgumentTypeError,
                ),
            ):
                loopback_metrics_url(value)
        for value in (
            "https://127.0.0.1:7001/health/ready/",
            "http://ioarrdata-gps:7001/health/ready/",
            "http://127.0.0.1:7001/metrics/",
        ):
            with (
                self.subTest(value=value),
                self.assertRaises(
                    argparse.ArgumentTypeError,
                ),
            ):
                loopback_ready_url(value)
        self.assertEqual(host_header("ioarrdata-gps"), "ioarrdata-gps")
        for value in ("", "IoARRData GPS", "-ioarrdata"):
            with (
                self.subTest(value=value),
                self.assertRaises(
                    argparse.ArgumentTypeError,
                ),
            ):
                host_header(value)


if __name__ == "__main__":
    unittest.main()
