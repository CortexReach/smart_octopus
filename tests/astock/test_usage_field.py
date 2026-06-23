import textwrap
from src.agent.skills.base import load_skill_from_yaml

def _write(tmp_path, body):
    p = tmp_path / "s.yaml"; p.write_text(textwrap.dedent(body), encoding="utf-8"); return str(p)

def test_usage_defaults_to_analysis(tmp_path):
    p = _write(tmp_path, """
        name: t1
        display_name: 测试
        description: d
        instructions: hi
    """)
    assert load_skill_from_yaml(p).usage == "analysis"

def test_usage_selection_parsed(tmp_path):
    p = _write(tmp_path, """
        name: t2
        display_name: 测试
        description: d
        usage: selection
        instructions: hi
    """)
    assert load_skill_from_yaml(p).usage == "selection"

def test_usage_invalid_falls_back(tmp_path):
    p = _write(tmp_path, """
        name: t3
        display_name: 测试
        description: d
        usage: garbage
        instructions: hi
    """)
    assert load_skill_from_yaml(p).usage == "analysis"
