from pathlib import Path
from unittest.mock import patch

from launcher_app.ai import local_ai
from tools import fetch_llamacpp


def test_pinned_runtime_version_matches_fetch_script():
    assert local_ai.PINNED_RUNTIME_VERSION == fetch_llamacpp.DEFAULT_VERSION


def test_runtime_auto_install_respects_setting_and_manual_override(monkeypatch, tmp_path):
    exe = tmp_path / "llama-server"
    calls = []

    def fake_resolve(backend="auto"):
        return str(exe), "cpu"

    def fake_ensure(version=None, variant="cpu", **kwargs):
        calls.append((version, variant))
        exe.write_text("server")
        return str(tmp_path)

    monkeypatch.setattr(local_ai, "resolve_server_exe", fake_resolve)
    monkeypatch.setattr(fetch_llamacpp, "ensure_runtime", fake_ensure)

    with patch("settings.load_settings", return_value={"ai_local_auto_download": True}):
        assert local_ai.ensure_runtime_installed(manual=False) is True
    assert calls == [(local_ai.PINNED_RUNTIME_VERSION, "cpu")]

    exe.unlink()
    calls.clear()
    with patch("settings.load_settings", return_value={"ai_local_auto_download": False}):
        assert local_ai.ensure_runtime_installed(manual=False) is False
    assert calls == []

    with patch("settings.load_settings", return_value={"ai_local_auto_download": False}):
        assert local_ai.ensure_runtime_installed(manual=True) is True
    assert calls == [(local_ai.PINNED_RUNTIME_VERSION, "cpu")]


def test_ensure_runtime_downloads_pinned_asset_with_progress_and_cleans_archive(monkeypatch, tmp_path):
    monkeypatch.setattr(fetch_llamacpp, "current_os_name", lambda: "windows")
    monkeypatch.setattr(fetch_llamacpp, "current_arch", lambda: "x86_64")
    monkeypatch.setattr(fetch_llamacpp, "runtime_llama_dir", lambda: str(tmp_path))
    asset = fetch_llamacpp._asset_name(fetch_llamacpp.DEFAULT_VERSION, "windows", "x86_64", "cpu")
    progress = []

    def fake_download(url, archive, progress_callback=None):
        progress.append(url)
        Path(archive).write_bytes(b"archive")
        if progress_callback:
            progress_callback(10, 10)

    monkeypatch.setattr(fetch_llamacpp, "_download", fake_download)
    monkeypatch.setattr(fetch_llamacpp, "_sha256", lambda _path: fetch_llamacpp.ASSET_SHA256[asset])
    monkeypatch.setattr(fetch_llamacpp, "_extract", lambda archive, dest, os_name: ["llama-server.exe"])
    monkeypatch.setattr(fetch_llamacpp, "verify_runtime", lambda dest, os_name, execute=False: [])

    directory = fetch_llamacpp.ensure_runtime(fetch_llamacpp.DEFAULT_VERSION, "cpu")
    assert directory == str(tmp_path)
    assert progress[0].endswith(f"/releases/download/{fetch_llamacpp.DEFAULT_VERSION}/{asset}")
    assert not (tmp_path / asset).exists()
