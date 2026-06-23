import json, pytest
import scripts.astock.push as ph

def test_push_sent(monkeypatch, capsys, tmp_path):
    class _NS:
        def send(self, content): return True
    monkeypatch.setattr(ph, "NotificationService", lambda: _NS())
    f = tmp_path / "r.md"; f.write_text("# hi", encoding="utf-8")
    with pytest.raises(SystemExit) as ei:
        ph.main(["--file", str(f)])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["data"]["sent"] is True and ei.value.code == 0

def test_push_no_channel(monkeypatch, capsys):
    class _NS:
        def send(self, content): return False
    monkeypatch.setattr(ph, "NotificationService", lambda: _NS())
    with pytest.raises(SystemExit):
        ph.main(["--text", "hello"])
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] and out["data"]["sent"] is False and out["error"] == "no_channel"
