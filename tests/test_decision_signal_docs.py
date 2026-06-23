# -*- coding: utf-8 -*-
"""Runtime contract test for #1390 DecisionSignal: not exposed in Web settings."""

from __future__ import annotations

from src.services.system_config_service import SystemConfigService


def test_decision_signal_has_no_web_settings_schema_entry() -> None:
    schema = SystemConfigService().get_schema()
    field_keys = {
        field["key"]
        for category in schema["categories"]
        for field in category["fields"]
    }

    assert not any(key.startswith("DECISION_SIGNAL") for key in field_keys)
