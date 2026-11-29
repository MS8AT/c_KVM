#!/usr/bin/env python3
"""Deterministic regression checks for the OSKVM Streamable HTTP contract."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from windows_desktop_mcp import select_http_response  # noqa: E402


class StreamableHttpContractTests(unittest.TestCase):
    def test_notification_returns_202_without_body(self) -> None:
        request = {"jsonrpc": "2.0", "method": "notifications/initialized"}
        response = {"jsonrpc": "2.0", "id": None, "result": {}}

        status, payload = select_http_response(request, response)

        self.assertEqual(status, 202)
        self.assertIsNone(payload)

    def test_request_returns_200_with_json_rpc_body(self) -> None:
        request = {"jsonrpc": "2.0", "id": 1, "method": "initialize"}
        response = {"jsonrpc": "2.0", "id": 1, "result": {}}

        status, payload = select_http_response(request, response)

        self.assertEqual(status, 200)
        self.assertIs(payload, response)


if __name__ == "__main__":
    unittest.main(verbosity=2)
