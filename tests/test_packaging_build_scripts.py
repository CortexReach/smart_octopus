# -*- coding: utf-8 -*-
"""Validation tests for backend packaging scripts."""

from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def test_windows_backend_build_script_collects_inksift_adapter() -> None:
    script = _read_text(REPO_ROOT / "scripts" / "build-backend.ps1")
    main_py = _read_text(REPO_ROOT / "main.py")

    assert "Checking InkSift adapter availability" in script
    assert "import inksift.octopus_adapter" in script
    assert "--collect-all" in script
    assert "inksift.octopus_adapter" in script
    assert "hiddenImports" in script
    assert "Verifying packaged InkSift importability" in script
    assert "OCTOPUS_PACKAGED_INKSIFT_IMPORT_PROBE" in script
    assert "Start-Process -FilePath $packagedEntry -Wait -PassThru" in script
    assert "$probeProcess.ExitCode" in script
    assert "& $packagedEntry" not in script
    assert "Packaged backend cannot import inksift.octopus_adapter" in script
    assert "OCTOPUS_PACKAGED_INKSIFT_IMPORT_PROBE" in main_py
    assert 'importlib.import_module("inksift.octopus_adapter")' in main_py


def test_macos_backend_build_script_collects_inksift_adapter() -> None:
    script = _read_text(REPO_ROOT / "scripts" / "build-backend-macos.sh")
    main_py = _read_text(REPO_ROOT / "main.py")

    assert "Checking InkSift adapter availability..." in script
    assert "import inksift.octopus_adapter" in script
    assert "--collect-all" in script
    assert "cmd+=(\"--collect-all\" \"inksift\")" in script
    assert "packaged_entry=\"${packaged_root}/stock_analysis\"" in script
    assert "--help" in script
    assert "OCTOPUS_PACKAGED_INKSIFT_IMPORT_PROBE=1" in script
    assert "inksift-packaged-import.log" in script
    assert "PathFinder.find_spec(" not in script
    assert "zipfile" not in script
    assert 'normalized.startswith("inksift/octopus_adapter.")' not in script
    assert "OCTOPUS_PACKAGED_INKSIFT_IMPORT_PROBE" in main_py
    assert 'importlib.import_module("inksift.octopus_adapter")' in main_py
