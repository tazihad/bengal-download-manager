import os
import re
import json
from .utils import get_config_dir, get_cache_dir, get_user_downloads_dir, get_user_home_dir

def get_default_categories():
    downloads = get_user_downloads_dir()
    return {
        "General": {
            "path": downloads,
            "extensions": "plj"
        },
        "Compressed": {
            "path": os.path.join(downloads, "Compressed"),
            "extensions": "7z ace arj bz2 gz gzip lzh rar sea sit sitx tar zip xz bz bz2 lzma war ear"
        },
        "Documents": {
            "path": os.path.join(downloads, "Documents"),
            "extensions": "pdf pps ppt doc docx xls xlsx pptx odt ods odp rtf csv ppsx dot"
        },
        "Music": {
            "path": os.path.join(downloads, "Music"),
            "extensions": "aac aif m4a mp3 mpa ogg wav wma"
        },
        "Programs": {
            "path": os.path.join(downloads, "Programs"),
            "extensions": "exe msi msu bin deb rpm appimage flatpak snap apk sh bat cmd run dmg pkg jar"
        },
        "Video": {
            "path": os.path.join(downloads, "Video"),
            "extensions": "3gp asf avi m4v mkv mov mp4 mpe mpeg mpg ogv rmvb wmv"
        },
        "Disk Images": {
            "path": os.path.join(downloads, "Images"),
            "extensions": "img iso"
        },
        "Images": {
            "path": os.path.join(downloads, "Pictures"),
            "extensions": "tif tiff"
        }
    }

DEFAULT_CATEGORIES = get_default_categories()

def _normalize_snap_path(path: str) -> str:
    """Normalize snap internal download path to real user download path if running in Snap or migrated."""
    if not path or not isinstance(path, str):
        return path

    snap_user_data = os.environ.get("SNAP_USER_DATA")
    real_home = os.environ.get("SNAP_REAL_HOME")
    if snap_user_data and real_home and path.startswith(snap_user_data):
        rel = os.path.relpath(path, snap_user_data)
        return os.path.normpath(os.path.join(real_home, rel))

    # Pattern for snap user paths: /home/<user>/snap/<snap_name>/<rev>/Downloads...
    m = re.match(r"^/home/[^/]+/snap/[^/]+/[^/]+/Downloads(/.*)?$", path)
    if m:
        downloads_base = get_user_downloads_dir()
        sub = m.group(1) or ""
        sub = sub.lstrip("/")
        return os.path.join(downloads_base, sub) if sub else downloads_base

    return path


def _normalize_flatpak_download_path(path: str) -> str:
    """Remap old Flatpak fallback paths (~/Downloads/...) to the real XDG download dir.

    On non-English locales, the sandbox exposes the localized download directory
    (e.g. ~/Hämtningar) but older versions fell back to ~/Downloads, which is an
    unexported ephemeral tmpfs path inside Flatpak.
    """
    if not path or not isinstance(path, str):
        return path
    if not (os.path.exists("/.flatpak-info") or os.environ.get("FLATPAK_ID")):
        return path

    real_dl = os.path.abspath(get_user_downloads_dir())
    bad_base = os.path.abspath(os.path.join(get_user_home_dir(), "Downloads"))
    if real_dl == bad_base:
        return path

    norm = os.path.abspath(path)
    if norm == bad_base:
        return real_dl
    bad_prefix = bad_base + os.sep
    if norm.startswith(bad_prefix):
        return os.path.join(real_dl, norm[len(bad_prefix):])
    return path

def load_category_config():
    path = os.path.join(get_config_dir(), "categories.json")
    defaults = get_default_categories()
    data = {"categories": defaults, "temp_dir": os.path.join(get_cache_dir(), "downloads")}
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                loaded = json.load(f)
                if "categories" not in loaded or not isinstance(loaded["categories"], dict):
                    loaded["categories"] = {}
                for cat, default_val in defaults.items():
                    if cat not in loaded["categories"]:
                        loaded["categories"][cat] = default_val
                    else:
                        cat_path = loaded["categories"][cat].get("path", "")
                        cat_path = _normalize_snap_path(cat_path)
                        loaded["categories"][cat]["path"] = _normalize_flatpak_download_path(cat_path)
                if "temp_dir" not in loaded or not loaded["temp_dir"]:
                    loaded["temp_dir"] = os.path.join(get_cache_dir(), "downloads")
                return loaded
        except:
            pass
    return data

def save_category_config(data):
    path = os.path.join(get_config_dir(), "categories.json")
    try:
        with open(path, "w") as f:
            json.dump(data, f, indent=4)
    except Exception:
        pass
