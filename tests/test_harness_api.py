# -*- coding: utf-8 -*-
"""Web → Claude CLI harness 桥接 API 测试（离线，不真实调用 claude）。"""

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.app import create_app
import src.services.astock_harness as H


class HarnessApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self._auth_patch = patch(
            "api.middlewares.auth.is_auth_enabled", return_value=False
        )
        self._auth_patch.start()
        self._static = TemporaryDirectory()
        self.client = TestClient(create_app(static_dir=Path(self._static.name)))
        # 每个用例用独立 reports 目录 + 假 runner 的注册表，避免真实调用 claude。
        self._reports = TemporaryDirectory()

    def tearDown(self) -> None:
        self._auth_patch.stop()
        self._static.cleanup()
        self._reports.cleanup()

    def _install_registry(self, runner_fn):
        reg = H.HarnessJobRegistry(
            runner_fn=runner_fn,
            reports_dir=Path(self._reports.name),
            max_concurrency=1,
        )
        return patch("api.v1.endpoints.harness.get_harness_registry", return_value=reg), reg

    def test_run_503_when_harness_unavailable(self):
        with patch("api.v1.endpoints.harness.is_harness_available", return_value=False):
            resp = self.client.post("/api/v1/harness/run", json={"page": "analyze", "input": "600519"})
        self.assertEqual(resp.status_code, 503)
        self.assertIn("error", resp.json())

    def test_run_400_on_non_ashare(self):
        p, _reg = self._install_registry(lambda prompt, t: H.RunResult(0, "", ""))
        with patch("api.v1.endpoints.harness.is_harness_available", return_value=True), p:
            resp = self.client.post("/api/v1/harness/run", json={"page": "analyze", "input": "AAPL"})
        self.assertEqual(resp.status_code, 400)
        self.assertIn("not_ashare", resp.json()["error"])

    def test_run_enqueues_and_job_succeeds(self):
        def fake_runner(prompt, timeout):
            day = H._today()
            d = Path(self._reports.name) / day
            d.mkdir(parents=True, exist_ok=True)
            (d / "analyze_600519.md").write_text("# 报告", encoding="utf-8")
            return H.RunResult(0, "ok", "")

        p, reg = self._install_registry(fake_runner)
        with patch("api.v1.endpoints.harness.is_harness_available", return_value=True), p:
            resp = self.client.post("/api/v1/harness/run", json={"page": "analyze", "input": "600519"})
            self.assertEqual(resp.status_code, 200)
            job_id = resp.json()["id"]
            self.assertIn(resp.json()["status"], ("pending", "running", "succeeded"))
            reg.wait(job_id, timeout=5)
            status = self.client.get(f"/api/v1/harness/jobs/{job_id}")
            self.assertEqual(status.status_code, 200)
            body = status.json()
            self.assertEqual(body["status"], "succeeded")
            self.assertEqual(body["report_name"], "analyze_600519.md")

    def test_job_404(self):
        p, _reg = self._install_registry(lambda prompt, t: H.RunResult(0, "", ""))
        with p:
            resp = self.client.get("/api/v1/harness/jobs/does-not-exist")
        self.assertEqual(resp.status_code, 404)

    def test_run_400_on_unknown_page(self):
        p, _reg = self._install_registry(lambda prompt, t: H.RunResult(0, "", ""))
        with patch("api.v1.endpoints.harness.is_harness_available", return_value=True), p:
            resp = self.client.post("/api/v1/harness/run", json={"page": "bogus", "input": "x"})
        self.assertEqual(resp.status_code, 400)


if __name__ == "__main__":
    unittest.main()
