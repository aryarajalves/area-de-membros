import importlib.util
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_DIR.parent
CHECK_LIMITS_PATH = REPO_ROOT / "scripts" / "check_limits.py"


def _load_check_limits_module():
    spec = importlib.util.spec_from_file_location("check_limits", CHECK_LIMITS_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_check_limits_ignores_frontend_backups_refactor(tmp_path, monkeypatch, capsys):
    """Garante que backups em frontend/src/backups_refactor não gerem falsos alertas."""
    if not CHECK_LIMITS_PATH.exists():
        return

    src_dir = tmp_path / "frontend" / "src"
    backups_dir = src_dir / "backups_refactor"
    components_dir = src_dir / "components"
    backups_dir.mkdir(parents=True)
    components_dir.mkdir(parents=True)
    (tmp_path / "backend").mkdir(parents=True)

    (backups_dir / "App.backup.jsx").write_text("\n".join(["// line"] * 520), encoding="utf-8")
    (components_dir / "ActiveLarge.jsx").write_text("\n".join(["// line"] * 510), encoding="utf-8")
    (components_dir / "ActiveOk.jsx").write_text("\n".join(["// line"] * 120), encoding="utf-8")

    monkeypatch.chdir(tmp_path)
    mod = _load_check_limits_module()
    mod.check_files()

    out = capsys.readouterr().out
    assert "App.backup.jsx" not in out
    assert "ActiveLarge.jsx" in out
    assert "ActiveOk.jsx" not in out
