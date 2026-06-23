# -*- coding: utf-8 -*-
"""Copilot read-only artifact API tests."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from fastapi.testclient import TestClient

from api.app import create_app


class CopilotApiTest(unittest.TestCase):
    def setUp(self) -> None:
        self._auth_patch = patch(
            "api.middlewares.auth.is_auth_enabled", return_value=False
        )
        self._auth_patch.start()
        self._static = TemporaryDirectory()
        self.client = TestClient(create_app(static_dir=Path(self._static.name)))
        self._cfg = TemporaryDirectory()
        self._reports = TemporaryDirectory()
        self._cfg_patch = patch(
            "api.v1.endpoints.copilot.ASTOCK_CONFIG_DIR",
            Path(self._cfg.name),
        )
        self._reports_patch = patch(
            "api.v1.endpoints.copilot.REPORTS_DIR",
            Path(self._reports.name),
        )
        self._cfg_patch.start()
        self._reports_patch.start()

    def tearDown(self) -> None:
        self._cfg_patch.stop()
        self._reports_patch.stop()
        self._auth_patch.stop()
        self._cfg.cleanup()
        self._reports.cleanup()
        self._static.cleanup()

    def test_portfolio_default(self) -> None:
        resp = self.client.get("/api/v1/copilot/portfolio")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["cash"], 1000000.0)
        self.assertEqual(body["positions"], [])

    def test_portfolio_with_position(self) -> None:
        data = {
            "cash": 500000.0,
            "initial_cash": 1000000.0,
            "positions": {
                "600519": {"qty": 100, "avg_cost": 1700.0, "strategy": "chan"}
            },
            "trades": [{"code": "600519", "side": "buy"}],
        }
        (Path(self._cfg.name) / "paper_account.json").write_text(
            json.dumps(data), encoding="utf-8"
        )
        resp = self.client.get("/api/v1/copilot/portfolio")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["cash"], 500000.0)
        self.assertEqual(len(body["positions"]), 1)
        self.assertEqual(body["positions"][0]["code"], "600519")
        self.assertEqual(body["positions"][0]["qty"], 100)

    def test_portfolio_surfaces_marks(self) -> None:
        data = {
            "cash": 958200.0,
            "initial_cash": 1000000.0,
            "positions": {
                "601975": {
                    "qty": 10000,
                    "avg_cost": 4.18,
                    "strategy": "bottom_volume",
                    "last_mark": 4.51,
                    "unrealized": 3300.0,
                }
            },
            "trades": [],
            "total_unrealized": 3300.0,
            "marked_at": "2026-06-21T19:00:49+08:00",
        }
        (Path(self._cfg.name) / "paper_account.json").write_text(
            json.dumps(data), encoding="utf-8"
        )
        resp = self.client.get("/api/v1/copilot/portfolio")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["total_unrealized"], 3300.0)
        self.assertEqual(body["marked_at"], "2026-06-21T19:00:49+08:00")
        pos = body["positions"][0]
        self.assertEqual(pos["last_mark"], 4.51)
        self.assertEqual(pos["unrealized"], 3300.0)

    def test_portfolio_without_marks_is_null(self) -> None:
        """未标记的持仓 last_mark/unrealized/marked_at 应为 null，兼容旧账本。"""
        data = {
            "cash": 500000.0,
            "initial_cash": 1000000.0,
            "positions": {"600519": {"qty": 100, "avg_cost": 1700.0}},
            "trades": [],
        }
        (Path(self._cfg.name) / "paper_account.json").write_text(
            json.dumps(data), encoding="utf-8"
        )
        resp = self.client.get("/api/v1/copilot/portfolio")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertIsNone(body["marked_at"])
        self.assertIsNone(body["positions"][0]["last_mark"])
        self.assertIsNone(body["positions"][0]["unrealized"])

    def test_calibration(self) -> None:
        lines = [
            json.dumps({"payload": {"confidence": 0.4}}),
            json.dumps({"payload": {"confidence": 0.7}}),
        ]
        (Path(self._cfg.name) / "journal.jsonl").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
        resp = self.client.get("/api/v1/copilot/journal/calibration")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["count"], 2)
        by_label = {b["label"]: b["count"] for b in body["buckets"]}
        self.assertEqual(by_label.get("中(0.3-0.6)"), 1)
        self.assertEqual(by_label.get("高(0.6-1.0)"), 1)

    def test_calibration_with_sidecar(self) -> None:
        # journal 行带 seq；sidecar 按 seq 关联 outcome。
        lines = [
            json.dumps({"seq": 0, "payload": {"confidence": 0.7}}),
            json.dumps({"seq": 1, "payload": {"confidence": 0.65}}),
            json.dumps({"seq": 2, "payload": {"confidence": 0.4}}),
        ]
        (Path(self._cfg.name) / "journal.jsonl").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
        scores = {
            "0": {"outcome": "hit", "confidence": 0.7, "horizon": 5},
            "1": {"outcome": "miss", "confidence": 0.65, "horizon": 5},
            # seq 2（中桶）无评分 → 中桶 hit_rate 应为 None
        }
        (Path(self._cfg.name) / "journal_scores.json").write_text(
            json.dumps(scores), encoding="utf-8"
        )
        resp = self.client.get("/api/v1/copilot/journal/calibration")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertTrue(body["scored"])
        self.assertEqual(body["count"], 3)
        by_label = {b["label"]: b for b in body["buckets"]}
        high = by_label["高(0.6-1.0)"]
        self.assertEqual(high["count"], 2)
        self.assertEqual(high["hits"], 1)
        self.assertAlmostEqual(high["hit_rate"], 0.5)
        mid = by_label["中(0.3-0.6)"]
        self.assertEqual(mid["count"], 1)
        self.assertEqual(mid["hits"], 0)
        self.assertIsNone(mid["hit_rate"])

    def test_calibration_empty_sidecar_keeps_scored_false(self) -> None:
        # 现有无 sidecar 语义：scored 仍为 False，桶仍有 count。
        lines = [
            json.dumps({"seq": 0, "payload": {"confidence": 0.4}}),
            json.dumps({"seq": 1, "payload": {"confidence": 0.7}}),
        ]
        (Path(self._cfg.name) / "journal.jsonl").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
        (Path(self._cfg.name) / "journal_scores.json").write_text(
            "{}", encoding="utf-8"
        )
        resp = self.client.get("/api/v1/copilot/journal/calibration")
        body = resp.json()
        self.assertFalse(body["scored"])
        by_label = {b["label"]: b["count"] for b in body["buckets"]}
        self.assertEqual(by_label.get("中(0.3-0.6)"), 1)

    def test_calibration_bucket_boundaries_and_unlabeled(self) -> None:
        """钉住半开区间边界、越界/缺失→未标注、bool 置信度被排除。"""
        lines = [
            json.dumps({"payload": {"confidence": 0.3}}),   # 中(0.3-0.6) 下边界
            json.dumps({"payload": {"confidence": 0.6}}),   # 高(0.6-1.0) 下边界
            json.dumps({"payload": {"confidence": 1.5}}),   # 越界 → 未标注
            json.dumps({"payload": {"confidence": -0.1}}),  # 越界 → 未标注
            json.dumps({"payload": {"note": "无置信度"}}),    # 缺失 → 未标注
            json.dumps({"payload": {"confidence": True}}),  # 布尔被排除 → 未标注
        ]
        (Path(self._cfg.name) / "journal.jsonl").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
        resp = self.client.get("/api/v1/copilot/journal/calibration")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        by_label = {b["label"]: b["count"] for b in body["buckets"]}
        self.assertEqual(by_label.get("中(0.3-0.6)"), 1)
        self.assertEqual(by_label.get("高(0.6-1.0)"), 1)
        self.assertEqual(by_label.get("低(0-0.3)"), 0)
        # 越界(1.5,-0.1) + 缺失 + 布尔(True) 共 4 条进入「未标注」桶。
        self.assertEqual(by_label.get("未标注"), 4)

    def test_calibration_missing(self) -> None:
        resp = self.client.get("/api/v1/copilot/journal/calibration")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["count"], 0)
        self.assertEqual(body["buckets"], [])

    def test_reports_no_date(self) -> None:
        resp = self.client.get("/api/v1/copilot/reports")
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["dates"], [])

    def test_reports_with_date(self) -> None:
        day = Path(self._reports.name) / "2026-06-21"
        day.mkdir(parents=True)
        (day / "x.md").write_text("hello report", encoding="utf-8")
        resp = self.client.get("/api/v1/copilot/reports?date=2026-06-21")
        self.assertEqual(resp.status_code, 200, resp.text)
        body = resp.json()
        self.assertEqual(body["date"], "2026-06-21")
        self.assertEqual(len(body["reports"]), 1)
        self.assertEqual(body["reports"][0]["content"], "hello report")

    def test_reports_bad_date(self) -> None:
        resp = self.client.get("/api/v1/copilot/reports?date=bad")
        self.assertEqual(resp.status_code, 400, resp.text)

    def test_reports_lists_only_date_dirs(self) -> None:
        base = Path(self._reports.name)
        (base / "2026-06-20").mkdir(parents=True)
        (base / "_screenshots").mkdir(parents=True)  # 非日期目录不应出现在 dates
        (base / "notes").mkdir(parents=True)
        resp = self.client.get("/api/v1/copilot/reports")
        self.assertEqual(resp.status_code, 200, resp.text)
        self.assertEqual(resp.json()["dates"], ["2026-06-20"])


if __name__ == "__main__":
    unittest.main()
