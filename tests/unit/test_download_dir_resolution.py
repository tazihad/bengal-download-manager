import os
from unittest.mock import patch


def test_get_user_downloads_dir_prefers_qstandardpaths():
    from core.utils import get_user_downloads_dir

    with patch("PyQt6.QtCore.QStandardPaths.writableLocation", return_value="/home/alice/Hämtningar"):
        assert get_user_downloads_dir() == "/home/alice/Hämtningar"


def test_get_user_downloads_dir_falls_back_to_xdg_user_dirs(tmp_path, monkeypatch):
    from core.utils import get_user_downloads_dir

    home = tmp_path / "home"
    cfg = home / ".config"
    cfg.mkdir(parents=True)
    (cfg / "user-dirs.dirs").write_text('XDG_DOWNLOAD_DIR="$HOME/Hämtningar"\n', encoding="utf-8")
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SNAP_REAL_HOME", raising=False)

    with patch("PyQt6.QtCore.QStandardPaths.writableLocation", return_value=""):
        assert get_user_downloads_dir() == str(home / "Hämtningar")


def test_get_user_downloads_dir_falls_back_to_downloads(tmp_path, monkeypatch):
    from core.utils import get_user_downloads_dir

    home = tmp_path / "home"
    home.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.delenv("SNAP_REAL_HOME", raising=False)

    with patch("PyQt6.QtCore.QStandardPaths.writableLocation", return_value=""):
        assert get_user_downloads_dir() == str(home / "Downloads")


def test_normalize_flatpak_download_path_remaps_old_fallback(monkeypatch, tmp_path):
    from core import config

    monkeypatch.setenv("FLATPAK_ID", "bd.com.zihad.BengalDownloadManager")
    monkeypatch.setattr(config, "get_user_home_dir", lambda: "/home/alice")
    monkeypatch.setattr(config, "get_user_downloads_dir", lambda: "/home/alice/Hämtningar")

    assert config._normalize_flatpak_download_path("/home/alice/Downloads/Compressed") == "/home/alice/Hämtningar/Compressed"
    assert config._normalize_flatpak_download_path("/home/alice/Downloads") == "/home/alice/Hämtningar"


def test_normalize_flatpak_download_path_keeps_custom_paths(monkeypatch):
    from core import config

    monkeypatch.setenv("FLATPAK_ID", "bd.com.zihad.BengalDownloadManager")
    monkeypatch.setattr(config, "get_user_home_dir", lambda: "/home/alice")
    monkeypatch.setattr(config, "get_user_downloads_dir", lambda: "/home/alice/Hämtningar")

    assert config._normalize_flatpak_download_path("/mnt/data/Downloads") == "/mnt/data/Downloads"
