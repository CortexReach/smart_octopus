# -*- coding: utf-8 -*-
"""Custom strategy CRUD API tests."""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.app import create_app


class StrategiesApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self._auth_patch = patch(
            "api.middlewares.auth.is_auth_enabled", return_value=False
        )
        self._auth_patch.start()
        self._static = TemporaryDirectory()
        self.client = TestClient(create_app(static_dir=Path(self._static.name)))

    def tearDown(self) -> None:
        self._auth_patch.stop()
        self._static.cleanup()

    def test_list_includes_builtins(self) -> None:
        resp = self.client.get("/api/v1/strategies")
        self.assertEqual(resp.status_code, 200, resp.text)
        items = resp.json()["strategies"]
        by_name = {it["name"]: it for it in items}
        self.assertIn("chan_theory", by_name)
        self.assertTrue(by_name["chan_theory"]["builtin"])
        self.assertFalse(by_name["chan_theory"]["editable"])
        self.assertIn("premarket_catalyst", by_name)
        self.assertEqual(by_name["premarket_catalyst"]["usage"], "selection")

    def test_custom_crud(self) -> None:
        with TemporaryDirectory() as tmp:
            tmpdir = Path(tmp)
            with patch(
                "api.v1.endpoints.strategies._custom_dir", return_value=tmpdir
            ):
                payload = {
                    "name": "my_test_strat",
                    "display_name": "测试",
                    "description": "desc",
                    "category": "trend",
                    "usage": "selection",
                    "instructions": "hi",
                }
                # create
                resp = self.client.post("/api/v1/strategies", json=payload)
                self.assertEqual(resp.status_code, 200, resp.text)
                self.assertEqual(resp.json()["name"], "my_test_strat")
                self.assertTrue((tmpdir / "my_test_strat.yaml").exists())

                # get detail
                resp = self.client.get("/api/v1/strategies/my_test_strat")
                self.assertEqual(resp.status_code, 200, resp.text)
                detail = resp.json()
                self.assertEqual(detail["instructions"], "hi")
                self.assertTrue(detail["editable"])
                self.assertFalse(detail["builtin"])

                # duplicate create -> 409
                resp = self.client.post("/api/v1/strategies", json=payload)
                self.assertEqual(resp.status_code, 409, resp.text)

                # update custom
                payload2 = dict(payload, instructions="updated")
                resp = self.client.put(
                    "/api/v1/strategies/my_test_strat", json=payload2
                )
                self.assertEqual(resp.status_code, 200, resp.text)
                self.assertEqual(resp.json()["instructions"], "updated")

                # delete custom
                resp = self.client.delete("/api/v1/strategies/my_test_strat")
                self.assertEqual(resp.status_code, 200, resp.text)
                self.assertEqual(resp.json()["deleted"], "my_test_strat")
                self.assertFalse((tmpdir / "my_test_strat.yaml").exists())

    def test_builtin_readonly(self) -> None:
        with TemporaryDirectory() as tmp:
            with patch(
                "api.v1.endpoints.strategies._custom_dir",
                return_value=Path(tmp),
            ):
                payload = {
                    "name": "chan_theory",
                    "display_name": "x",
                    "instructions": "y",
                }
                resp = self.client.post("/api/v1/strategies", json=payload)
                self.assertEqual(resp.status_code, 409, resp.text)
                resp = self.client.delete("/api/v1/strategies/chan_theory")
                self.assertEqual(resp.status_code, 409, resp.text)

    def test_missing_detail_404(self) -> None:
        with TemporaryDirectory() as tmp:
            with patch(
                "api.v1.endpoints.strategies._custom_dir",
                return_value=Path(tmp),
            ):
                resp = self.client.get("/api/v1/strategies/nope_no_such")
                self.assertEqual(resp.status_code, 404, resp.text)

    def test_validate(self) -> None:
        bad = {
            "name": "x_strat",
            "display_name": "x",
            "instructions": "y",
            "usage": "garbage",
        }
        resp = self.client.post("/api/v1/strategies/validate", json=bad)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertFalse(body["valid"])
        self.assertTrue(body["errors"])

        good = dict(bad, usage="selection")
        resp = self.client.post("/api/v1/strategies/validate", json=good)
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertTrue(resp.json()["valid"])

    def test_validate_invalid_name_returns_inline_errors(self) -> None:
        """非法 name 不再被 schema 提前 422，而是走 /validate 的内联 errors 契约。"""
        for bad_name in ["", "Bad_Name", "中文名", "1abc"]:
            payload = {
                "name": bad_name,
                "display_name": "x",
                "description": "d",
                "usage": "analysis",
                "instructions": "y",
            }
            resp = self.client.post("/api/v1/strategies/validate", json=payload)
            self.assertEqual(resp.status_code, 200, f"{bad_name}: {resp.text}")
            body = resp.json()
            self.assertFalse(body["valid"], bad_name)
            self.assertTrue(body["errors"], bad_name)

    def test_create_rejects_invalid_name(self) -> None:
        with TemporaryDirectory() as tmp:
            with patch(
                "api.v1.endpoints.strategies._custom_dir", return_value=Path(tmp)
            ):
                payload = {
                    "name": "Bad-Name",
                    "display_name": "x",
                    "instructions": "y",
                }
                resp = self.client.post("/api/v1/strategies", json=payload)
                self.assertEqual(resp.status_code, 400, resp.text)
                self.assertEqual(resp.json()["error"], "invalid_name")

    def test_create_rejects_invalid_usage(self) -> None:
        """写入路径与 /validate 同口径拒绝非法 usage（此前可静默落盘）。"""
        with TemporaryDirectory() as tmp:
            with patch(
                "api.v1.endpoints.strategies._custom_dir", return_value=Path(tmp)
            ):
                payload = {
                    "name": "x_strat",
                    "display_name": "x",
                    "instructions": "y",
                    "usage": "garbage",
                }
                resp = self.client.post("/api/v1/strategies", json=payload)
                self.assertEqual(resp.status_code, 400, resp.text)
                self.assertEqual(resp.json()["error"], "invalid_usage")
                self.assertFalse((Path(tmp) / "x_strat.yaml").exists())

    def test_validate_missing_instructions_is_friendly(self) -> None:
        """缺失 instructions 时给出字段级中文提示，且不泄漏内部临时文件名。"""
        payload = {
            "name": "x_strat",
            "display_name": "x",
            "description": "d",
            "usage": "analysis",
            "instructions": "",
        }
        resp = self.client.post("/api/v1/strategies/validate", json=payload)
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertFalse(body["valid"])
        joined = " ".join(body["errors"])
        self.assertIn("instructions", joined)
        # 不得把底层临时文件名（tmp*.yaml）暴露给用户。
        self.assertNotIn(".yaml", joined)
        self.assertNotIn("tmp", joined.lower())


if __name__ == "__main__":
    unittest.main()
