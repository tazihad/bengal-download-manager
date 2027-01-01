import os
import sys
import time
import json
import socket
import urllib.request
import platform
import shutil
import tarfile
import subprocess
import re
import logging
import mimetypes
from urllib.parse import urlparse, unquote, parse_qs

def is_debug_mode() -> bool:
    """Returns True if debug mode is active via CLI flag or environment variables."""
    return "--debug" in sys.argv or os.environ.get("DEBUG") == "1" or os.environ.get("BENGAL_DEBUG") == "1"


def is_verbose_mode() -> bool:
    """Returns True if verbose mode is active via CLI flag (--verbose) or environment variables."""
    return (
        "--verbose" in sys.argv
        or os.environ.get("VERBOSE") == "1"
        or os.environ.get("BENGAL_VERBOSE") == "1"
        or os.environ.get("BENGAL_VERBOSE_IPC") == "1"
    )


def setup_logging(debug=False, verbose=False):
    """
    Configures application-wide logging levels and formatting.
    When debug=True (--debug flag), enables verbose DEBUG logs with file/line context.
    When verbose=True (--verbose flag), enables full unrestricted diagnostic logs.
    """
    if debug:
        os.environ["BENGAL_DEBUG"] = "1"
        os.environ["DEBUG"] = "1"
    if verbose:
        os.environ["BENGAL_VERBOSE"] = "1"
        os.environ["VERBOSE"] = "1"

    active_debug = debug or verbose or is_debug_mode() or is_verbose_mode()
    log_level = logging.DEBUG if active_debug else logging.INFO
    log_format = "[%(asctime)s] [%(levelname)s] [%(name)s:%(lineno)d] %(message)s" if active_debug else "[%(asctime)s] [%(levelname)s] %(message)s"
    
    logging.basicConfig(
        level=log_level,
        format=log_format,
        datefmt="%H:%M:%S",
        handlers=[logging.StreamHandler(sys.stdout)],
        force=True
    )
    logger = logging.getLogger("bengal")
    logger.setLevel(log_level)
    if active_debug:
        logger.debug("=== BENGAL DOWNLOAD MANAGER DEBUG LOGGING ENABLED ===")
        if verbose or is_verbose_mode():
            logger.debug("=== VERBOSE LOGGING ENABLED (UNRESTRICTED) ===")
        logger.debug("Python Version: %s", sys.version)
        logger.debug("Platform: %s", platform.platform())
        logger.debug("Process PID: %d", os.getpid())
    return logger


def set_linux_process_name(name: str = "bengal-download") -> None:
    """Sets the process or thread comm name in /proc/self/comm (visible in top, htop, and task managers)."""
    if sys.platform.startswith("linux"):
        try:
            import ctypes
            libc = ctypes.CDLL("libc.so.6", use_errno=True)
            # PR_SET_NAME = 15 (sets /proc/self/comm, max 15 characters + null byte)
            name_bytes = name[:15].encode("utf-8")
            libc.prctl(15, ctypes.c_char_p(name_bytes), 0, 0, 0)
        except Exception:
            pass
        try:
            import setproctitle
            setproctitle.setproctitle(name)
        except Exception:
            pass


def format_bytes(size: float, precision: int = 2) -> str:
    """Format bytes into human readable string (B, KB, MB, GB, TB)."""
    try:
        s = float(size)
    except (ValueError, TypeError):
        return "0 B"
    if s <= 0:
        return "0 B"
    units = ["B", "KB", "MB", "GB", "TB", "PB"]
    idx = 0
    while s >= 1024.0 and idx < len(units) - 1:
        s /= 1024.0
        idx += 1
    if idx == 0:
        return f"{int(s)} B"
    return f"{s:.{precision}f} {units[idx]}"


# Re-export size and time parsing helpers from categories domain
from core.categories import parse_size_to_bytes, parse_time_to_sec


def get_process_memory() -> int:
    """
    Returns current process resident set size (RSS) memory in bytes.
    Cross-platform support (Linux /proc/self/status or resource, Windows psapi, macOS resource).
    """
    system = platform.system()
    if system == "Linux":
        try:
            if os.path.exists("/proc/self/status"):
                with open("/proc/self/status", "r") as f:
                    for line in f:
                        if line.startswith("VmRSS:"):
                            return int(line.split()[1]) * 1024
        except Exception:
            pass
    elif system == "Windows":
        try:
            import ctypes
            from ctypes import wintypes
            class PROCESS_MEMORY_COUNTERS(ctypes.Structure):
                _fields_ = [
                    ('cb', wintypes.DWORD),
                    ('PageFaultCount', wintypes.DWORD),
                    ('PeakWorkingSetSize', ctypes.c_size_t),
                    ('WorkingSetSize', ctypes.c_size_t),
                    ('QuotaPeakPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaPeakNonPagedPoolUsage', ctypes.c_size_t),
                    ('QuotaNonPagedPoolUsage', ctypes.c_size_t),
                    ('PagefileUsage', ctypes.c_size_t),
                    ('PeakPagefileUsage', ctypes.c_size_t)
                ]
            counters = PROCESS_MEMORY_COUNTERS()
            counters.cb = ctypes.sizeof(PROCESS_MEMORY_COUNTERS)
            handle = ctypes.windll.kernel32.GetCurrentProcess()
            if ctypes.windll.psapi.GetProcessMemoryInfo(handle, ctypes.byref(counters), counters.cb):
                return int(counters.WorkingSetSize)
        except Exception:
            pass

    try:
        import resource
        usage = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        if system == "Darwin":
            return int(usage)
        return int(usage) * 1024
    except Exception:
        return 0


def resolve_filename(url, headers):
    """
    JDownloader-style robust filename resolution:
    1. Content-Disposition header (RFC 5987 filename* > filename)
    2. URL query parameters (response-content-disposition, rscd, filename, file, name)
    3. URL path (last segment, filtering out raw UUIDs/hashes)
    4. Extension correction (replace script extensions or missing extensions with MIME type)
    5. Unknown MIME types and valid filenames preserved as-is
    6. Fallback to 'downloaded_file'
    """
    filename = None
    
    def _parse_cd(cd_str):
        if not cd_str or not isinstance(cd_str, str):
            return None
        # RFC 5987 filename*
        cd_match = re.search(r"filename\*=UTF-8''([^\"';]+)", cd_str, re.IGNORECASE)
        if not cd_match:
            # Standard filename
            cd_match = re.search(r'filename=["\']?([^"\';\r\n]+)', cd_str, re.IGNORECASE)
        if cd_match:
            fn = unquote(cd_match.group(1).strip())
            fn = os.path.basename(fn) # Sanitization
            if fn and not (
                re.match(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', fn, re.I) or
                re.match(r'^[0-9a-f]{32,64}$', fn, re.I)
            ):
                return fn
        return None

    # --- 1. Content-Disposition Header (Highest Priority) ---
    cd = headers.get("Content-Disposition")
    if cd:
        filename = _parse_cd(cd)

    # --- 2. Query Parameters (Cloud Storage / Presigned URL / S3 / Azure CDN) ---
    effective_url = headers.get("Location") or url
    if not filename and effective_url:
        try:
            parsed = urlparse(effective_url)
            if parsed.query:
                qs = parse_qs(parsed.query)
                for key in ["response-content-disposition", "rscd", "content-disposition"]:
                    for val in qs.get(key, []):
                        fn = _parse_cd(val)
                        if fn:
                            filename = fn
                            break
                    if filename:
                        break
                if not filename:
                    for key in ["filename", "file", "name", "file_name"]:
                        for val in qs.get(key, []):
                            val_clean = os.path.basename(unquote(val.strip()))
                            if val_clean and val_clean not in ["", "/", "."] and not (
                                re.match(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', val_clean, re.I) or
                                re.match(r'^[0-9a-f]{32,64}$', val_clean, re.I) or
                                val_clean.isdigit()
                            ):
                                filename = val_clean
                                break
                        if filename:
                            break
        except Exception:
            pass

    # --- 3. URL Path Extraction ---
    if not filename and effective_url:
        try:
            parsed = urlparse(effective_url)
            path = unquote(parsed.path)
            path = path.rstrip('/')
            basename = os.path.basename(path)
            
            if basename and basename not in ["", "/", "."] and not (
                re.match(r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$', basename, re.I) or
                re.match(r'^[0-9a-f]{32,64}$', basename, re.I) or
                basename.isdigit()
            ):
                filename = basename
        except Exception:
            pass

    # --- 4. MIME-type Extension Detection / Correction ---
    content_type = headers.get("Content-Type", "").split(';')[0].strip().lower()
    real_extension = None
    if content_type:
        mime_map = {
            'application/vnd.android.package-archive': '.apk',
            'application/x-msdownload': '.exe',
            'application/octet-stream': '.bin',
            'application/x-executable': '.exe',
            'application/x-msdos-program': '.exe',
            'application/x-msi': '.msi',
            'application/zip': '.zip',
            'application/x-7z-compressed': '.7z',
            'application/x-rar-compressed': '.rar',
            'application/x-tar': '.tar',
            'application/gzip': '.tar.gz',
            'application/x-gzip': '.tar.gz',
            'application/x-bzip2': '.tar.bz2',
            'application/x-xz': '.tar.xz',
            'application/pdf': '.pdf',
            'application/json': '.json',
            'application/xml': '.xml',
            'image/jpeg': '.jpg',
            'image/png': '.png',
            'image/webp': '.webp',
            'image/gif': '.gif',
            'image/svg+xml': '.svg',
            'video/mp4': '.mp4',
            'video/x-matroska': '.mkv',
            'video/webm': '.webm',
            'audio/mpeg': '.mp3',
            'audio/ogg': '.ogg',
            'audio/flac': '.flac',
            'audio/wav': '.wav'
        }
        real_extension = mime_map.get(content_type)
        if not real_extension:
            try:
                exts = mimetypes.guess_all_extensions(content_type)
                if exts:
                    if '.apk' in exts: real_extension = '.apk'
                    elif '.exe' in exts: real_extension = '.exe'
                    elif '.zip' in exts: real_extension = '.zip'
                    elif '.jpg' in exts: real_extension = '.jpg'
                    else: real_extension = exts[0]
            except Exception:
                pass

    if not filename:
        filename = "downloaded_file"
        if real_extension and real_extension != '.bin':
            filename += real_extension
    else:
        # CORRECTION LOGIC:
        # If we have a filename but its extension is a script (.php, .asp) or missing, 
        # replace/append with the real one. Unknown MIME types leave filename as is.
        script_exts = ['.php', '.asp', '.aspx', '.jsp', '.cfm', '.cgi', '.pl', '.html', '.htm']
        base, current_ext = os.path.splitext(filename)
        current_ext = current_ext.lower()
        
        if real_extension:
            if current_ext in script_exts:
                filename = base + real_extension
            elif not current_ext and real_extension != '.bin':
                filename = base + real_extension
            elif current_ext == '.bin' and real_extension != '.bin':
                # .bin is often a generic fallback, prefer specific extensions
                filename = base + real_extension

    if filename and len(filename.encode('utf-8')) > 180:
        base, ext = os.path.splitext(filename)
        base_bytes = base.encode('utf-8')[:150].decode('utf-8', errors='ignore').strip()
        filename = f"{base_bytes}{ext}"

    return filename

def get_file_type_description(filename: str, content_type: str = None) -> str:
    """
    Returns a human-friendly file type description based on file extension and MIME type.
    Example: 'ChromePublic.apk' -> 'APK File'
             'archive.zip' -> 'ZIP Archive'
             'setup.exe' -> 'Executable Application'
    """
    if not filename:
        return "Unknown Type"

    clean_name = filename.split("?")[0].split("#")[0].strip()
    ext = os.path.splitext(clean_name)[1].lower()

    if clean_name.lower().endswith(".tar.gz") or clean_name.lower().endswith(".tgz"):
        return "TAR GZ Archive"
    if clean_name.lower().endswith(".tar.bz2") or clean_name.lower().endswith(".tbz2"):
        return "TAR BZ2 Archive"
    if clean_name.lower().endswith(".tar.xz") or clean_name.lower().endswith(".txz"):
        return "TAR XZ Archive"

    type_map = {
        # Programs & Installers
        ".apk": "APK File",
        ".exe": "Executable Application",
        ".msi": "Windows Installer Package",
        ".deb": "Debian Package",
        ".rpm": "RPM Package",
        ".appimage": "AppImage Package",
        ".flatpak": "Flatpak Bundle",
        ".snap": "Snap Package",
        ".sh": "Shell Script",
        ".bin": "Binary File",
        ".bat": "Batch File",
        ".cmd": "Command Script",
        ".dmg": "macOS Disk Image",
        ".pkg": "macOS Installer Package",
        ".jar": "Java Executable Archive",
        ".iso": "Disc Image File",
        ".img": "Disk Image File",

        # Archives
        ".zip": "ZIP Archive",
        ".rar": "RAR Archive",
        ".7z": "7-Zip Archive",
        ".tar": "TAR Archive",
        ".gz": "GZ Compressed Archive",
        ".bz2": "BZip2 Compressed Archive",
        ".xz": "XZ Compressed Archive",

        # Documents
        ".pdf": "PDF Document",
        ".doc": "Word Document",
        ".docx": "Word Document",
        ".xls": "Excel Spreadsheet",
        ".xlsx": "Excel Spreadsheet",
        ".ppt": "PowerPoint Presentation",
        ".pptx": "PowerPoint Presentation",
        ".txt": "Text Document",
        ".csv": "CSV Document",
        ".rtf": "Rich Text Document",
        ".odt": "OpenDocument Text",
        ".ods": "OpenDocument Spreadsheet",

        # Audio
        ".mp3": "MP3 Audio",
        ".wav": "WAV Audio",
        ".flac": "FLAC Audio",
        ".aac": "AAC Audio",
        ".ogg": "Ogg Audio",
        ".m4a": "M4A Audio",
        ".wma": "WMA Audio",
        ".opus": "Opus Audio",

        # Video
        ".mp4": "MP4 Video",
        ".mkv": "MKV Video",
        ".avi": "AVI Video",
        ".mov": "QuickTime Video",
        ".webm": "WebM Video",
        ".flv": "FLV Video",
        ".wmv": "WMV Video",
        ".m4v": "M4V Video",

        # Images
        ".png": "PNG Image",
        ".jpg": "JPEG Image",
        ".jpeg": "JPEG Image",
        ".gif": "GIF Image",
        ".webp": "WebP Image",
        ".svg": "SVG Vector Image",
        ".bmp": "Bitmap Image",
        ".ico": "Icon File",

        # Code & Web
        ".json": "JSON File",
        ".xml": "XML File",
        ".html": "HTML Document",
        ".htm": "HTML Document",
        ".css": "CSS Stylesheet",
        ".js": "JavaScript File",
        ".ts": "TypeScript File",
        ".py": "Python Script",
        ".torrent": "BitTorrent File",
    }

    if ext in type_map:
        return type_map[ext]

    if ext and len(ext) > 1 and len(ext) <= 6 and ext[1:].isalnum():
        return f"{ext[1:].upper()} File"

    if content_type:
        clean_mime = content_type.split(";")[0].strip().lower()
        mime_desc_map = {
            "application/vnd.android.package-archive": "APK File",
            "application/octet-stream": "Binary File",
            "application/pdf": "PDF Document",
            "application/zip": "ZIP Archive",
            "application/x-tar": "TAR Archive",
            "application/x-rar-compressed": "RAR Archive",
            "application/x-7z-compressed": "7-Zip Archive",
            "text/plain": "Text Document",
            "text/html": "HTML Document",
        }
        if clean_mime in mime_desc_map:
            return mime_desc_map[clean_mime]

    return "Unknown Type"

def get_unique_filepath(filepath, existing_paths=None, existing_names=None, force_suffix=False):
    """
    Returns a unique file path by appending (1), (2), etc. if the file exists on disk
    or in the given existing_paths / existing_names sets.
    """
    base_dir = os.path.dirname(filepath)
    filename = os.path.basename(filepath)
    base, ext = os.path.splitext(filename)

    paths_set = set(os.path.normpath(p).lower() for p in existing_paths) if existing_paths else set()
    names_set = set(n.lower() for n in existing_names) if existing_names else set()

    def _is_taken(target_fn):
        target_fp = os.path.join(base_dir, target_fn)
        if os.path.exists(target_fp):
            return True
        if os.path.normpath(target_fp).lower() in paths_set:
            return True
        if target_fn.lower() in names_set:
            return True
        return False

    if not force_suffix and not _is_taken(filename):
        return filepath

    import re
    m = re.match(r"^(.*?)\s*\((\d+)\)$", base)
    if m:
        root_base = m.group(1)
        counter = int(m.group(2)) + 1
    else:
        root_base = base
        counter = 1

    candidate_name = f"{root_base} ({counter}){ext}"
    while _is_taken(candidate_name):
        counter += 1
        candidate_name = f"{root_base} ({counter}){ext}"

    return os.path.join(base_dir, candidate_name)


def get_user_home_dir() -> str:
    """
    Returns the real host user home directory.
    Under Snap confinement, $HOME points to $SNAP_USER_DATA (/home/<user>/snap/<snap>/<rev>).
    $SNAP_REAL_HOME contains the real host user home directory (/home/<user>).
    """
    real_home = os.environ.get("SNAP_REAL_HOME")
    if real_home and os.path.isdir(real_home):
        return real_home
    return os.path.expanduser("~")


def get_user_downloads_dir() -> str:
    """
    Returns the user's default Downloads directory.
    Checks XDG user dirs (~/.config/user-dirs.dirs) with real home support for Snap/Flatpak,
    falling back to ~/Downloads under the real user home.
    """
    home = get_user_home_dir()

    # 1. Check XDG user-dirs configuration in user's real home
    user_dirs_file = os.path.join(home, ".config", "user-dirs.dirs")
    if os.path.isfile(user_dirs_file):
        try:
            with open(user_dirs_file, "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    line = line.strip()
                    if line.startswith("XDG_DOWNLOAD_DIR"):
                        parts = line.split("=", 1)
                        if len(parts) == 2:
                            val = parts[1].strip().strip('"').strip("'")
                            val = val.replace("$HOME", home).replace("${HOME}", home)
                            if val:
                                return os.path.abspath(val)
        except Exception:
            pass

    # 2. Fallback to ~/Downloads under real home
    return os.path.join(home, "Downloads")


def get_data_dir():
    home = os.path.expanduser("~")
    base = os.environ.get('XDG_DATA_HOME') or os.path.join(home, '.local', 'share')
    path = os.path.join(base, 'bengal-download-manager')
    os.makedirs(path, exist_ok=True)
    return path

def get_config_dir():
    home = os.path.expanduser("~")
    base = os.environ.get('XDG_CONFIG_HOME') or os.path.join(home, '.config')
    path = os.path.join(base, 'bengal-download-manager')
    os.makedirs(path, exist_ok=True)
    return path

def get_cache_dir():
    home = os.path.expanduser("~")
    base = os.environ.get('XDG_CACHE_HOME') or os.path.join(home, '.cache')
    path = os.path.join(base, 'bengal-download-manager')
    os.makedirs(path, exist_ok=True)
    return path


def get_subprocess_temp_dir():
    """
    Returns a persistent, user-writable temporary directory for external tools.

    PyInstaller ``--onefile`` binaries (notably the standalone ``yt-dlp`` build)
    unpack ~90 MB into ``$TMPDIR`` on every invocation. Inside Flatpak/Snap the
    default ``/tmp`` is RAM-backed tmpfs, so repeated or killed invocations can
    exhaust the runtime directory. Routing subprocess temp files into the
    XDG cache directory keeps them on persistent host storage instead.
    """
    path = os.path.join(get_cache_dir(), 'tmp')
    os.makedirs(path, exist_ok=True)
    return path


def ensure_process_temp_dir():
    """Points this process's default temp directory at the persistent cache temp dir."""
    os.environ["TMPDIR"] = get_subprocess_temp_dir()


def load_proxy_config():
    path = os.path.join(get_config_dir(), "proxy.json")
    default = {
        "mode": "no_proxy",
        "type": "http",
        "host": "",
        "port": 8080,
        "auth": False,
        "user": "",
        "password": ""
    }
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                return json.load(f)
        except: pass
    return default

def save_proxy_config(data):
    path = os.path.join(get_config_dir(), "proxy.json")
    try:
        with open(path, "w") as f:
            json.dump(data, f, indent=4)
    except: pass

def load_extension_config():
    path = os.path.join(get_config_dir(), "extension.json")
    default = {
        "protocol": "ws",
        "host": "localhost",
        "port": 56800,
        "token": "",
        "max_connections": 8,
        "ipc_port": 56900
    }
    if os.path.exists(path):
        try:
            with open(path, "r") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    merged = default.copy()
                    merged.update(loaded)
                    try:
                        conn = int(merged.get("max_connections", 8))
                        merged["max_connections"] = max(1, min(32, conn))
                    except (ValueError, TypeError):
                        merged["max_connections"] = 8
                    try:
                        ipc_p = int(merged.get("ipc_port", 56900))
                        merged["ipc_port"] = max(1024, min(65535, ipc_p))
                    except (ValueError, TypeError):
                        merged["ipc_port"] = 56900
                    return merged
        except: pass
    return default

def save_extension_config(data):
    path = os.path.join(get_config_dir(), "extension.json")
    try:
        with open(path, "w") as f:
            json.dump(data, f, indent=4)
    except: pass

def is_socks_proxy_config(proxy_config=None) -> bool:
    """
    Returns True if proxy configuration is manually set to a SOCKS proxy type.
    """
    if proxy_config is None:
        proxy_config = load_proxy_config()
    if not isinstance(proxy_config, dict) or proxy_config.get("mode") != "manual":
        return False
    host = str(proxy_config.get("host") or "").strip()
    if not host:
        return False
    ptype = str(proxy_config.get("type") or "http").lower()
    return ptype in ("socks4", "socks4a", "socks5", "socks5h")


def get_upstream_proxy_url(proxy_config=None) -> str:
    """
    Returns full upstream proxy URI formatted for the configured protocol
    (http, https, socks4, socks5), or empty string if no manual proxy configured.
    """
    if proxy_config is None:
        proxy_config = load_proxy_config()

    if not isinstance(proxy_config, dict) or proxy_config.get("mode") != "manual":
        return ""

    host = str(proxy_config.get("host") or "").strip()
    if not host:
        return ""

    ptype = str(proxy_config.get("type") or "http").lower()
    if ptype not in ("http", "https", "socks4", "socks4a", "socks5", "socks5h"):
        ptype = "http"

    try:
        default_port = 1080 if "socks" in ptype else 8080
        port = int(proxy_config.get("port") or default_port)
    except (ValueError, TypeError):
        port = 1080 if "socks" in ptype else 8080

    user = str(proxy_config.get("user") or "")
    password = str(proxy_config.get("password") or "")

    from urllib.parse import quote

    if proxy_config.get("auth") and user:
        encoded_user = quote(user, safe="")
        if ptype.startswith("socks4"):
            # SOCKS4 only supports user identification without password
            return f"{ptype}://{encoded_user}@{host}:{port}"
        elif password:
            encoded_pass = quote(password, safe="")
            return f"{ptype}://{encoded_user}:{encoded_pass}@{host}:{port}"
        else:
            return f"{ptype}://{encoded_user}@{host}:{port}"
    else:
        return f"{ptype}://{host}:{port}"


def get_aria2_proxy_url(proxy_config=None) -> str:
    """
    Returns native proxy URI for Aria2 (--all-proxy option), or empty string if no proxy configured.
    Format: [http|https]://[user:password@]host:port
    Note: For SOCKS proxies, Aria2 requires a local HTTP-to-SOCKS bridge.
    """
    if proxy_config is None:
        proxy_config = load_proxy_config()

    if not isinstance(proxy_config, dict) or proxy_config.get("mode") != "manual":
        return ""

    host = str(proxy_config.get("host") or "").strip()
    if not host:
        return ""

    ptype = str(proxy_config.get("type") or "http").lower()
    if ptype not in ("http", "https"):
        # For non-HTTP proxies, Aria2 cannot connect directly
        return ""

    try:
        port = int(proxy_config.get("port") or 8080)
    except (ValueError, TypeError):
        port = 8080

    user = str(proxy_config.get("user") or "")
    password = str(proxy_config.get("password") or "")

    if proxy_config.get("auth") and user and password:
        from urllib.parse import quote
        encoded_user = quote(user, safe="")
        encoded_pass = quote(password, safe="")
        return f"{ptype}://{encoded_user}:{encoded_pass}@{host}:{port}"
    else:
        return f"{ptype}://{host}:{port}"

def call_aria2_rpc(method, params=None, port=56800, token=""):
    """
    Ultra-robust raw socket RPC caller. 
    Bypasses ALL high-level proxy handlers (urllib, requests, pysocks) by 
    writing directly to a TCP socket.
    """
    import socket
    import json
    import os

    if params is None: params = []
    rpc_params = [f"token:{token}"] + params if token else params
    
    payload_dict = {
        "jsonrpc": "2.0",
        "id": "bengal-raw",
        "method": method,
        "params": rpc_params
    }
    payload = json.dumps(payload_dict).encode('utf-8')
    
    host = "127.0.0.1"
    request = (
        f"POST /jsonrpc HTTP/1.1\r\n"
        f"Host: {host}:{port}\r\n"
        f"Content-Type: application/json\r\n"
        f"Content-Length: {len(payload)}\r\n"
        f"Connection: close\r\n"
        f"\r\n"
    ).encode('utf-8') + payload
    
    debug_active = is_debug_mode()
    rpc_logger = logging.getLogger("bengal.engine.rpc")
    if debug_active and method != "aria2.tellStatus":
        rpc_logger.debug("[Aria2RPC] >>> Call: %s (port=%s, params_count=%d)", method, port, len(params))

    s = None
    try:
        # Use low-level socket to avoid high-level library proxy logic
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(3.0)
        s.connect((host, port))
        s.sendall(request)
        
        response = b""
        while True:
            try:
                chunk = s.recv(4096)
                if not chunk: break
                response += chunk
            except socket.timeout:
                break
        
        if not response:
            if debug_active and method != "aria2.tellStatus":
                rpc_logger.debug("[Aria2RPC] <<< No response from aria2 on port %s for %s", port, method)
            return None
        
        resp_str = response.decode('utf-8', errors='ignore')
        body_start = resp_str.find("\r\n\r\n")
        if body_start != -1:
            body = resp_str[body_start + 4:].strip()
            if body:
                j_start = body.find('{')
                j_end = body.rfind('}')
                if j_start != -1 and j_end != -1:
                    try:
                        payload = json.loads(body[j_start:j_end + 1])
                        if "result" in payload:
                            parsed_res = payload["result"]
                            if debug_active and method != "aria2.tellStatus":
                                rpc_logger.debug("[Aria2RPC] <<< Success for %s: %s", method, str(parsed_res)[:200])
                            return parsed_res
                        if "error" in payload:
                            err = payload.get("error") or {}
                            err_code = err.get("code")
                            err_msg = err.get("message")
                            if debug_active and method != "aria2.tellStatus":
                                rpc_logger.debug("[Aria2RPC] <<< RPC error for %s (code=%s): %s", method, err_code, err_msg)
                            return None
                    except Exception as parse_err:
                        if debug_active and method != "aria2.tellStatus":
                            rpc_logger.debug("[Aria2RPC] <<< JSON parse error for %s: %s", method, parse_err)

        if debug_active and method != "aria2.tellStatus":
            rpc_logger.debug("[Aria2RPC] <<< HTTP error response for %s: %s", method, resp_str[:200])
        return None
    except Exception as e:
        if debug_active and method != "aria2.tellStatus":
            rpc_logger.debug("[Aria2RPC] <<< Connection error on %s: %s", method, e)
        return None
    finally:
        if s:
            try: s.shutdown(socket.SHUT_RDWR); s.close()
            except: pass

def get_system_arch():
    """Returns normalized architecture name: x86_64, aarch64, etc."""
    raw = platform.machine().lower()
    if raw in ["x86_64", "amd64"]:
        return "x86_64"
    elif raw in ["aarch64", "arm64"]:
        return "aarch64"
    elif raw in ["i386", "i686"]:
        return "i686"
    return raw

def find_aria2():
    """
    Non-blocking check for aria2c binary.
    Prioritizes bundled embedded binaries, Flatpak sandbox paths, and local assets before falling back to system PATH.
    """
    arch = get_system_arch()
    
    # 1. PyInstaller bundled location (sys._MEIPASS)
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        for candidate in [
            os.path.join(meipass, "assets", "bin", "linux", arch, "aria2c"),
            os.path.join(meipass, "assets", "bin", arch, "aria2c"),
            os.path.join(meipass, "assets", "bin", "aria2c"),
            os.path.join(meipass, "bin", "aria2c")
        ]:
            if os.path.exists(candidate) and os.access(candidate, os.X_OK):
                return candidate

    # 2. Flatpak & Snap sandbox locations
    snap_root = os.environ.get("SNAP")
    snap_candidates = []
    if snap_root:
        snap_candidates = [
            os.path.join(snap_root, "usr", "bin", "aria2c"),
            os.path.join(snap_root, "bin", "aria2c"),
            os.path.join(snap_root, "share", "bengal-download-manager", "assets", "bin", "linux", arch, "aria2c"),
            os.path.join(snap_root, "share", "bengal-download-manager", "assets", "bin", arch, "aria2c"),
            os.path.join(snap_root, "assets", "bin", "linux", arch, "aria2c"),
            os.path.join(snap_root, "assets", "bin", arch, "aria2c"),
        ]

    for candidate in [
        "/app/bin/aria2c",
        f"/app/share/bengal-download-manager/assets/bin/linux/{arch}/aria2c",
        f"/app/share/bengal-download-manager/assets/bin/{arch}/aria2c",
        *snap_candidates
    ]:
        if os.path.exists(candidate) and os.access(candidate, os.X_OK):
            return candidate

    # 3. Source repository / local asset directory
    # __file__ is src/core/utils.py -> root_dir is repo root
    src_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    root_dir = os.path.dirname(src_dir)
    for candidate in [
        os.path.join(root_dir, "assets", "bin", "linux", arch, "aria2c"),
        os.path.join(root_dir, "assets", "bin", arch, "aria2c"),
        os.path.join(root_dir, "assets", "bin", "aria2c"),
        os.path.join(src_dir, "assets", "bin", "linux", arch, "aria2c"),
        os.path.join(src_dir, "assets", "bin", arch, "aria2c")
    ]:
        if os.path.exists(candidate) and os.access(candidate, os.X_OK):
            return candidate

    # 4. System PATH
    system_aria2 = shutil.which("aria2c")
    if system_aria2:
        return system_aria2

    # 5. Application data directory / local user bin
    data_dir = get_data_dir()
    for candidate in [
        os.path.join(data_dir, "bin", "aria2c"),
        os.path.expanduser("~/.local/bin/aria2c")
    ]:
        if os.path.exists(candidate) and os.access(candidate, os.X_OK):
            return candidate

    return None

def ensure_aria2():
    eng_logger = logging.getLogger("bengal.engine")
    debug_active = is_debug_mode()
    found = find_aria2()
    if found:
        if debug_active:
            eng_logger.debug("[Aria2Setup] Found existing aria2c binary: %s", found)
        return found
    
    data_dir = get_data_dir()
    bin_dir = os.path.join(data_dir, "bin")
    os.makedirs(bin_dir, exist_ok=True)
    local_aria2 = os.path.join(bin_dir, "aria2c")
    
    try:
        arch = get_system_arch()
        if arch == "x86_64":
            url = "https://github.com/abcfy2/aria2-static-build/releases/download/1.37.0/aria2-x86_64-linux-musl_static.zip"
        elif arch == "aarch64":
            url = "https://github.com/abcfy2/aria2-static-build/releases/download/1.37.0/aria2-aarch64-linux-musl_static.zip"
        elif arch == "i686":
            url = "https://github.com/abcfy2/aria2-static-build/releases/download/1.37.0/aria2-i686-linux-musl_static.zip"
        else:
            if debug_active:
                eng_logger.warning("[Aria2Setup] Unsupported system architecture: %s", arch)
            return None
            
        if debug_active:
            eng_logger.debug("[Aria2Setup] Downloading static aria2c (%s) from %s", arch, url)
        temp_file = os.path.join(data_dir, "aria2.zip")
        req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
        with urllib.request.urlopen(req) as resp:
            with open(temp_file, "wb") as out:
                out.write(resp.read())
        
        import zipfile
        with zipfile.ZipFile(temp_file, "r") as z:
            for name in z.namelist():
                if name.endswith("aria2c"):
                    data = z.read(name)
                    with open(local_aria2, "wb") as out:
                        out.write(data)
                    break
        os.remove(temp_file)
        os.chmod(local_aria2, 0o755)
        
        local_bin = os.path.expanduser("~/.local/bin")
        os.makedirs(local_bin, exist_ok=True)
        symlink_path = os.path.join(local_bin, "aria2c")
        if not os.path.exists(symlink_path):
            try: os.symlink(local_aria2, symlink_path)
            except: pass
        if debug_active:
            eng_logger.debug("[Aria2Setup] Successfully installed aria2c at %s", local_aria2)
        return local_aria2
    except Exception as e:
        if debug_active:
            eng_logger.error("[Aria2Setup] Failed to acquire aria2c: %s", e)
        return None

def get_clean_env(extra_paths=None):
    """
    Returns a copy of the environment with PyInstaller, Qt, and Python paths completely sanitized.
    Ensures external binaries and scripts (e.g. yt-dlp, python3, ffmpeg, aria2c) load host system libraries.
    """
    clean_env = os.environ.copy()

    # 1. Collect all PyInstaller bundle paths (e.g. /tmp/_MEIxxxxxx)
    mei_dirs = set()
    meipass = getattr(sys, '_MEIPASS', None)
    if meipass:
        mei_dirs.add(os.path.abspath(meipass))

    for k, v in list(clean_env.items()):
        if "_MEI" in v or "_mei" in v:
            for part in v.split(os.pathsep):
                if "_MEI" in part or "_mei" in part:
                    mei_dirs.add(os.path.abspath(part))

    # 2. Hard clear PyInstaller, loader, and Qt specific environment keys.
    # Exception: inside a snap, LD_LIBRARY_PATH contains only $SNAP/… paths (set by
    # snapd and the GNOME extension). aria2c and other snap-packaged binaries are
    # dynamically linked against these snap-internal libs (libaria2.so.0, libstdc++,
    # etc.) and will exit with code 127 if LD_LIBRARY_PATH is stripped.
    # The step-4 MEI-path scrub below still removes any stray _MEI entries.
    _in_snap = bool(os.environ.get("SNAP"))
    keys_to_clear = [
        *([] if _in_snap else ["LD_LIBRARY_PATH", "LD_LIBRARY_PATH_ORIG", "ORIG_LD_LIBRARY_PATH"]),
        "LD_PRELOAD", "LD_AUDIT",
        "DYLD_LIBRARY_PATH", "DYLD_LIBRARY_PATH_ORIG", "DYLD_FALLBACK_LIBRARY_PATH", "DYLD_FRAMEWORK_PATH",
        "QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH",
        "PYTHONHOME", "PYTHONPATH", "PYTHONEXECUTABLE", "_MEIPASS2"
    ]
    for key in keys_to_clear:
        clean_env.pop(key, None)

    # 3. Restore original LD_LIBRARY_PATH only if it does NOT point to any MEIPASS directory
    for orig_key in ("LD_LIBRARY_PATH_ORIG", "ORIG_LD_LIBRARY_PATH"):
        orig_val = os.environ.get(orig_key, "")
        if orig_val:
            safe_parts = [
                p for p in orig_val.split(os.pathsep)
                if p and not any(m in p for m in ("_MEI", "_mei")) and not any(p.startswith(d) for d in mei_dirs)
            ]
            if safe_parts:
                clean_env["LD_LIBRARY_PATH"] = os.pathsep.join(safe_parts)
            break

    # 4. Scrub ALL remaining environment variables from containing any MEIPASS paths
    for k, v in list(clean_env.items()):
        if any(m in v for m in ("_MEI", "_mei")) or any(d in v for d in mei_dirs):
            parts = v.split(os.pathsep)
            filtered = [
                p for p in parts
                if p and not any(m in p for m in ("_MEI", "_mei")) and not any(p.startswith(d) for d in mei_dirs)
            ]
            if filtered:
                clean_env[k] = os.pathsep.join(filtered)
            else:
                clean_env.pop(k, None)

    # 5. Prepend extra tool paths to PATH if provided
    if extra_paths:
        clean_env["PATH"] = f"{extra_paths}:{clean_env.get('PATH', '')}"

    # 6. Route subprocess temp files (especially PyInstaller onefile yt-dlp
    #    extraction) to persistent cache storage rather than RAM-backed /tmp.
    clean_env["TMPDIR"] = get_subprocess_temp_dir()

    return clean_env

def open_file_generic(path):
    """
    Robustly opens a file or directory using the OS default application.
    On Linux, clears environment variables to ensure child processes use system libraries.
    """
    if not path or not os.path.exists(path):
        return False

    path = os.path.abspath(path)
    clean_env = get_clean_env()

    try:
        if platform.system() == 'Windows':
            os.startfile(path)
        elif platform.system() == 'Darwin':
            subprocess.Popen(['open', path], env=clean_env)
        else:
            # Linux / Unix: Use xdg-open for system-wide defaults
            subprocess.Popen(['xdg-open', path], env=clean_env)
        return True
    except Exception:
        return False

def open_with(path):
    """
    Shows the OS-native "Open With" dialog for the given path.
    Uses XDG Desktop Portal OpenFile method via gdbus with stdin file descriptor redirection
    to force the modern native XDG Desktop Portal App Picker dialog.
    """
    if not path or not os.path.exists(path):
        return False

    path = os.path.abspath(path)
    clean_env = get_clean_env()

    # Windows
    if platform.system() == 'Windows':
        subprocess.Popen(['rundll32.exe', 'shell32.dll,OpenAs_RunDLL', os.path.normpath(path)])
        return True

    # macOS
    if platform.system() == 'Darwin':
        subprocess.Popen(['open', path], env=clean_env)
        return True

    # Linux / Unix
    # 1. Primary Method: XDG Desktop Portal OpenFile via gdbus with stdin file descriptor redirection (forces native XDG portal file picker)
    if shutil.which("gdbus"):
        try:
            cmd = [
                "gdbus", "call", "--session", 
                "--dest", "org.freedesktop.portal.Desktop", 
                "--object-path", "/org/freedesktop/portal/desktop", 
                "--method", "org.freedesktop.portal.OpenURI.OpenFile", 
                "", "0", '{"ask": <true>}'
            ]
            with open(path, "rb") as f:
                res = subprocess.run(cmd, stdin=f, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env)
                if res.returncode == 0:
                    return True
        except Exception:
            pass

    # 2. Fallback: XDG Desktop Portal OpenURI via gdbus
    from PyQt6.QtCore import QUrl
    uri = QUrl.fromLocalFile(path).toString()
    if shutil.which("gdbus"):
        try:
            cmd = [
                "gdbus", "call", "--session", 
                "--dest", "org.freedesktop.portal.Desktop", 
                "--object-path", "/org/freedesktop/portal/desktop", 
                "--method", "org.freedesktop.portal.OpenURI.OpenURI", 
                "", uri, "{'ask': <true>}"
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env)
            if res.returncode == 0:
                return True
        except Exception:
            pass

    # 2. Try XDG Desktop Portal via dbus-send fallback
    if shutil.which("dbus-send"):
        try:
            cmd = [
                "dbus-send", "--session", "--print-reply",
                "--dest=org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.OpenURI.OpenURI",
                "string:", f"string:{uri}", "dict:string:variant:ask,boolean:true"
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env)
            if res.returncode == 0:
                return True
        except Exception:
            pass

    # 3. Try xdg-open / mimeopen fallback
    if shutil.which("xdg-open"):
        try:
            subprocess.Popen(['xdg-open', path], env=clean_env)
            return True
        except Exception:
            pass

    if shutil.which("mimeopen"):
        try:
            term = shutil.which("x-terminal-emulator") or shutil.which("gnome-terminal") or shutil.which("konsole")
            if term:
                subprocess.Popen([term, "-e", f"mimeopen -d '{path}'"], env=clean_env)
            else:
                subprocess.Popen(["mimeopen", "-d", path], env=clean_env)
            return True
        except Exception:
            pass

    return False

def _dbus_filemanager_show(path, is_dir=False, clean_env=None):
    """Triggers default session file manager via DBus org.freedesktop.FileManager1."""
    try:
        from PyQt6.QtCore import QUrl
        uri = QUrl.fromLocalFile(path).toString()
        method = "ShowFolders" if is_dir else "ShowItems"

        if shutil.which("gdbus"):
            res = subprocess.run(
                [
                    "gdbus", "call", "--session",
                    "--dest", "org.freedesktop.FileManager1",
                    "--object-path", "/org/freedesktop/FileManager1",
                    "--method", f"org.freedesktop.FileManager1.{method}",
                    f"[\"{uri}\"]", ""
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=clean_env,
                timeout=1.5
            )
            if res.returncode == 0:
                return True

        if shutil.which("dbus-send"):
            res = subprocess.run(
                [
                    "dbus-send", "--session", "--dest=org.freedesktop.FileManager1",
                    "--type=method_call", "/org/freedesktop/FileManager1",
                    f"org.freedesktop.FileManager1.{method}",
                    f"array:string:{uri}", "string:"
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=clean_env,
                timeout=1.5
            )
            if res.returncode == 0:
                return True
    except Exception:
        pass
    return False


def _portal_open_directory(dir_path, clean_env=None):
    """Opens directory via XDG Desktop Portal OpenDirectory method using file descriptor passing."""
    if not shutil.which("gdbus") or not os.path.isdir(dir_path):
        return False
    try:
        fd = os.open(dir_path, os.O_RDONLY | getattr(os, "O_DIRECTORY", 0) | getattr(os, "O_CLOEXEC", 0))
        try:
            res = subprocess.run(
                [
                    "gdbus", "call", "--session",
                    "--dest", "org.freedesktop.portal.Desktop",
                    "--object-path", "/org/freedesktop/portal/desktop",
                    "--method", "org.freedesktop.portal.OpenURI.OpenDirectory",
                    "", "0", "{'ask': <false>}"
                ],
                stdin=fd,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                env=clean_env,
                timeout=2.0
            )
            return res.returncode == 0
        finally:
            os.close(fd)
    except Exception:
        return False


def show_in_folder(path):
    """
    If path is a file, opens the folder containing it and selects (highlights) it in the default file manager.
    If path is a directory, opens the directory in the default file manager.
    If the file does not exist but its parent folder does, opens the parent folder.
    Ensures only the user's default configured file manager is opened once without multiple spawns.
    """
    if not path:
        return

    path = os.path.abspath(path)

    # Determine target file and target folder
    if not os.path.exists(path):
        parent_dir = os.path.dirname(path) if os.path.dirname(path) else path
        if os.path.exists(parent_dir):
            path = parent_dir
        else:
            return

    clean_env = get_clean_env()

    # Case A: Directory path
    if os.path.isdir(path):
        if platform.system() == 'Windows':
            try:
                os.startfile(path)
            except Exception:
                pass
            return
        elif platform.system() == 'Darwin':
            try:
                subprocess.Popen(['open', path], env=clean_env)
            except Exception:
                pass
            return
        else:
            # Linux / Unix: Target ONLY the default file manager
            # 1. DBus FileManager1 ShowFolders (default active session file manager)
            if _dbus_filemanager_show(path, is_dir=True, clean_env=clean_env):
                return

            # 2. XDG Desktop Portal OpenDirectory (sandboxed Flatpak / Portal default handler)
            if _portal_open_directory(path, clean_env=clean_env):
                return

            # 3. Default MIME handler via xdg-open / gio open
            if shutil.which("gio"):
                try:
                    subprocess.Popen(['gio', 'open', path], env=clean_env)
                    return
                except Exception:
                    pass

            if shutil.which("xdg-open"):
                try:
                    subprocess.Popen(['xdg-open', path], env=clean_env)
                    return
                except Exception:
                    pass

            # 4. Final Qt fallback
            try:
                from PyQt6.QtCore import QUrl
                from PyQt6.QtGui import QDesktopServices
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))
            except Exception:
                pass
            return

    # Case B: File path (highlight / select item in default file manager)
    if platform.system() == 'Windows':
        try:
            win_path = os.path.normpath(path)
            subprocess.Popen(['explorer.exe', '/select,', win_path])
        except Exception:
            pass
        return

    elif platform.system() == 'Darwin':
        try:
            subprocess.Popen(['open', '-R', path], env=clean_env)
        except Exception:
            pass
        return

    else:
        # Linux / Unix: Target ONLY the default file manager
        # 1. DBus FileManager1 ShowItems (highlights item in default session file manager)
        if _dbus_filemanager_show(path, is_dir=False, clean_env=clean_env):
            return

        parent = os.path.dirname(path) if not os.path.isdir(path) else path

        # 2. Query default configured file manager via XDG MIME and launch only that default binary
        try:
            proc = subprocess.Popen(
                ['xdg-mime', 'query', 'default', 'inode/directory'],
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env
            )
            output, _ = proc.communicate()
            output = output.strip().lower()

            fm_select_map = {
                "dolphin": ['dolphin', '--select', path],
                "nautilus": ['nautilus', '--select', path],
                "caja": ['caja', '--select', path],
                "nemo": ['nemo', '--select', path],
                "thunar": ['thunar', parent],
                "pcmanfm-qt": ['pcmanfm-qt', '--select', path],
                "pcmanfm": ['pcmanfm', '--select', path],
                "konqueror": ['konqueror', '--select', path],
            }
            for fm_key, fm_cmd in fm_select_map.items():
                if fm_key in output and shutil.which(fm_cmd[0]):
                    try:
                        subprocess.Popen(fm_cmd, env=clean_env)
                        return
                    except Exception:
                        pass
                    break  # Stop if the user's default FM was found but failed to spawn
        except Exception:
            pass

        # 3. XDG Desktop Portal OpenDirectory on parent folder (sandboxed Flatpak / Portal fallback)
        if _portal_open_directory(parent, clean_env=clean_env):
            return

        # 4. Open parent directory via default MIME tools
        if shutil.which("gio"):
            try:
                subprocess.Popen(['gio', 'open', parent], env=clean_env)
                return
            except Exception:
                pass

        if shutil.which("xdg-open"):
            try:
                subprocess.Popen(['xdg-open', parent], env=clean_env)
                return
            except Exception:
                pass

        # 5. Final Qt fallback
        try:
            from PyQt6.QtCore import QUrl
            from PyQt6.QtGui import QDesktopServices
            QDesktopServices.openUrl(QUrl.fromLocalFile(parent))
        except Exception:
            pass






def choose_portal_save_path(title="Save File As", filename="file", folder=""):
    """
    Triggers XDG Desktop Portal FileChooser.SaveFile via DBus to open the native XDG Portal File Picker.
    Returns the chosen destination file path string, "" if user cancelled, or None if portal unavailable.
    """
    # 1. Primary Method: Native QtDBus (QDBusConnection)
    try:
        from PyQt6.QtDBus import QDBusConnection, QDBusMessage
        from PyQt6.QtCore import QByteArray, QEventLoop, QObject, pyqtSlot

        bus = QDBusConnection.sessionBus()
        if bus.isConnected():
            msg = QDBusMessage.createMethodCall(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.FileChooser",
                "SaveFile"
            )

            options = {"current_name": filename}
            if folder and os.path.exists(folder):
                abs_folder = os.path.abspath(folder)
                options["current_folder"] = QByteArray(abs_folder.encode('utf-8'))

            msg.setArguments(["", title, options])
            reply = bus.call(msg)

            if reply.type() != QDBusMessage.MessageType.ErrorMessage and reply.arguments():
                request_handle = reply.arguments()[0]
                chosen_path = ""
                loop = QEventLoop()

                class PortalReceiver(QObject):
                    @pyqtSlot(QDBusMessage)
                    def on_response(self, response_msg):
                        nonlocal chosen_path
                        args = response_msg.arguments()
                        if len(args) >= 2 and args[0] == 0:
                            results = args[1]
                            if isinstance(results, dict) and "uris" in results:
                                uris = results["uris"]
                                if uris:
                                    target_uri = uris[0]
                                    chosen_path = unquote(urlparse(target_uri).path)
                        loop.quit()

                receiver = PortalReceiver()
                connected = bus.connect(
                    "org.freedesktop.portal.Desktop",
                    request_handle,
                    "org.freedesktop.portal.Request",
                    "Response",
                    receiver.on_response
                )
                if connected:
                    loop.exec()
                    bus.disconnect(
                        "org.freedesktop.portal.Desktop",
                        request_handle,
                        "org.freedesktop.portal.Request",
                        "Response",
                        receiver.on_response
                    )
                    return chosen_path
    except Exception:
        pass

    # 2. Fallback: gdbus command-line tool
    if not shutil.which("gdbus"):
        return None

    clean_env = get_clean_env()

    options = f'{{"current_name": <"{filename}">}}'
    if folder and os.path.exists(folder):
        abs_folder = os.path.abspath(folder)
        options = f'{{"current_name": <"{filename}">, "current_folder": <@ay b"{abs_folder}\\0">}}'

    cmd = [
        'gdbus', 'call', '--session',
        '--dest', 'org.freedesktop.portal.Desktop',
        '--object-path', '/org/freedesktop/portal/desktop',
        '--method', 'org.freedesktop.portal.FileChooser.SaveFile',
        '', title, options
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env)
        match = re.search(r"'/org/freedesktop/portal/desktop/request/[^']+'", res.stdout)
        if not match:
            return None
        req_path = match.group(0).strip("'")
    except Exception:
        return None

    try:
        monitor_cmd = ['gdbus', 'monitor', '--session', '--dest', 'org.freedesktop.portal.Desktop', '--object-path', req_path]
        if shutil.which("stdbuf"):
            monitor_cmd = ['stdbuf', '-oL'] + monitor_cmd

        monitor = subprocess.Popen(
            monitor_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1, env=clean_env
        )

        chosen_path = ""
        start_time = time.time()
        accumulated = ""
        reading_response = False

        while time.time() - start_time < 300: # Wait up to 5 minutes
            line = monitor.stdout.readline()
            if not line:
                break
            if "Response" in line or reading_response:
                reading_response = True
                accumulated += " " + line.strip()
                if "file://" in accumulated:
                    uri_match = re.search(r"file://[^\s'\">\]]+", accumulated)
                    if uri_match:
                        raw_uri = uri_match.group(0)
                        chosen_path = unquote(urlparse(raw_uri).path)
                    break
                if ")" in line and "Response" not in line:
                    break

        try:
            monitor.kill()
        except Exception:
            pass

        return chosen_path
    except Exception:
        return None

def choose_portal_folder_path(title="Select Directory", folder=""):
    """
    Triggers XDG Desktop Portal FileChooser.OpenFile with directory=true via DBus to open native XDG Portal Directory Picker.
    Returns the chosen folder path string, "" if user cancelled, or None if portal unavailable.
    """
    # 1. Primary Method: Native QtDBus (QDBusConnection)
    try:
        from PyQt6.QtDBus import QDBusConnection, QDBusMessage
        from PyQt6.QtCore import QByteArray, QEventLoop, QObject, pyqtSlot

        bus = QDBusConnection.sessionBus()
        if bus.isConnected():
            msg = QDBusMessage.createMethodCall(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.FileChooser",
                "OpenFile"
            )

            options = {"directory": True}
            if folder and os.path.exists(folder):
                abs_folder = os.path.abspath(folder)
                options["current_folder"] = QByteArray(abs_folder.encode('utf-8'))

            msg.setArguments(["", title, options])
            reply = bus.call(msg)

            if reply.type() != QDBusMessage.MessageType.ErrorMessage and reply.arguments():
                request_handle = reply.arguments()[0]
                chosen_path = ""
                loop = QEventLoop()

                class PortalReceiver(QObject):
                    @pyqtSlot(QDBusMessage)
                    def on_response(self, response_msg):
                        nonlocal chosen_path
                        args = response_msg.arguments()
                        if len(args) >= 2 and args[0] == 0:
                            results = args[1]
                            if isinstance(results, dict) and "uris" in results:
                                uris = results["uris"]
                                if uris:
                                    target_uri = uris[0]
                                    chosen_path = unquote(urlparse(target_uri).path)
                        loop.quit()

                receiver = PortalReceiver()
                connected = bus.connect(
                    "org.freedesktop.portal.Desktop",
                    request_handle,
                    "org.freedesktop.portal.Request",
                    "Response",
                    receiver.on_response
                )
                if connected:
                    loop.exec()
                    bus.disconnect(
                        "org.freedesktop.portal.Desktop",
                        request_handle,
                        "org.freedesktop.portal.Request",
                        "Response",
                        receiver.on_response
                    )
                    return chosen_path
    except Exception:
        pass

    # 2. Fallback: gdbus command-line tool
    if not shutil.which("gdbus"):
        return None

    clean_env = get_clean_env()

    options = '{"directory": <true>}'
    if folder and os.path.exists(folder):
        abs_folder = os.path.abspath(folder)
        options = f'{{"directory": <true>, "current_folder": <@ay b"{abs_folder}\\0">}}'

    cmd = [
        'gdbus', 'call', '--session',
        '--dest', 'org.freedesktop.portal.Desktop',
        '--object-path', '/org/freedesktop/portal/desktop',
        '--method', 'org.freedesktop.portal.FileChooser.OpenFile',
        '', title, options
    ]
    try:
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=clean_env)
        match = re.search(r"'/org/freedesktop/portal/desktop/request/[^']+'", res.stdout)
        if not match:
            return None
        req_path = match.group(0).strip("'")
    except Exception:
        return None

    try:
        monitor_cmd = ['gdbus', 'monitor', '--session', '--dest', 'org.freedesktop.portal.Desktop', '--object-path', req_path]
        if shutil.which("stdbuf"):
            monitor_cmd = ['stdbuf', '-oL'] + monitor_cmd

        monitor = subprocess.Popen(
            monitor_cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, bufsize=1, env=clean_env
        )

        chosen_path = ""
        start_time = time.time()
        accumulated = ""
        reading_response = False

        while time.time() - start_time < 300: # Wait up to 5 minutes
            line = monitor.stdout.readline()
            if not line:
                break
            if "Response" in line or reading_response:
                reading_response = True
                accumulated += " " + line.strip()
                if "file://" in accumulated:
                    uri_match = re.search(r"file://[^\s'\">\]]+", accumulated)
                    if uri_match:
                        raw_uri = uri_match.group(0)
                        chosen_path = unquote(urlparse(raw_uri).path)
                    break
                if ")" in line and "Response" not in line:
                    break

        try:
            monitor.kill()
        except Exception:
            pass

        return chosen_path
    except Exception:
        return None


def choose_portal_open_file_path(title="Select File", folder=""):
    """
    Triggers XDG Desktop Portal FileChooser.OpenFile via DBus to open native XDG Portal File Picker.
    Returns the chosen file path string, "" if user cancelled, or None if portal unavailable.
    """
    try:
        from PyQt6.QtDBus import QDBusConnection, QDBusMessage
        from PyQt6.QtCore import QByteArray, QEventLoop, QObject, pyqtSlot

        bus = QDBusConnection.sessionBus()
        if bus.isConnected():
            msg = QDBusMessage.createMethodCall(
                "org.freedesktop.portal.Desktop",
                "/org/freedesktop/portal/desktop",
                "org.freedesktop.portal.FileChooser",
                "OpenFile"
            )

            options = {"directory": False}
            if folder and os.path.exists(folder):
                abs_folder = os.path.abspath(folder)
                options["current_folder"] = QByteArray(abs_folder.encode('utf-8'))

            msg.setArguments(["", title, options])
            reply = bus.call(msg)

            if reply.type() != QDBusMessage.MessageType.ErrorMessage and reply.arguments():
                request_handle = reply.arguments()[0]
                chosen_path = ""
                loop = QEventLoop()

                class PortalReceiver(QObject):
                    @pyqtSlot(QDBusMessage)
                    def on_response(self, response_msg):
                        nonlocal chosen_path
                        args = response_msg.arguments()
                        if len(args) >= 2 and args[0] == 0:
                            results = args[1]
                            if isinstance(results, dict) and "uris" in results:
                                uris = results["uris"]
                                if uris:
                                    target_uri = uris[0]
                                    chosen_path = unquote(urlparse(target_uri).path)
                        loop.quit()

                receiver = PortalReceiver()
                connected = bus.connect(
                    "org.freedesktop.portal.Desktop",
                    request_handle,
                    "org.freedesktop.portal.Request",
                    "Response",
                    receiver.on_response
                )
                if connected:
                    loop.exec()
                    bus.disconnect(
                        "org.freedesktop.portal.Desktop",
                        request_handle,
                        "org.freedesktop.portal.Request",
                        "Response",
                        receiver.on_response
                    )
                    return chosen_path
    except Exception:
        pass
    return None


LEGACY_AUTOSTART_FILENAMES = (
    "bd.com.zihad.BengalDownloadManager.desktop",
    "bengal-download-manager.desktop",
    "io.github.tazihad.bengal-download-manager.desktop",
)


def get_autostart_filepath():
    autostart_dir = os.path.expanduser("~/.config/autostart")
    filename = "bd.com.zihad.BengalDownloadManager.desktop"

    # If running inside Snap, synchronize with the active snap.yaml declaration if present
    snap_dir = os.environ.get("SNAP")
    if snap_dir:
        filename = f"{os.environ.get('SNAP_NAME', 'bengal-download-manager')}.desktop"
        meta_yaml = os.path.join(snap_dir, "meta", "snap.yaml")
        if os.path.exists(meta_yaml):
            try:
                with open(meta_yaml, "r", encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if line.startswith("autostart:"):
                            val = line.split(":", 1)[1].strip()
                            if val:
                                filename = val
                                break
            except Exception:
                pass

    return os.path.join(autostart_dir, filename)


def _update_settings_file(updates: dict) -> bool:
    """
    Merge `updates` into settings.json without clobbering unrelated keys.

    Returns False (without writing) when an existing settings file cannot be
    parsed, so a malformed file is never replaced by a partial payload.
    """
    try:
        cfg_path = os.path.join(get_config_dir(), "settings.json")
    except Exception:
        return False
    cfg_data = {}
    if os.path.exists(cfg_path):
        try:
            with open(cfg_path, "r", encoding="utf-8") as f:
                loaded = json.load(f)
        except Exception:
            return False
        if not isinstance(loaded, dict):
            return False
        cfg_data = loaded

    cfg_data.update(updates)

    try:
        tmp_path = f"{cfg_path}.tmp"
        with open(tmp_path, "w", encoding="utf-8") as f:
            json.dump(cfg_data, f)
        os.replace(tmp_path, cfg_path)
        return True
    except Exception:
        return False


def _can_write_autostart_entry(filepath: str) -> bool:
    """Checks whether the autostart directory is writable (false inside a Flatpak sandbox)."""
    parent = os.path.dirname(filepath)
    try:
        os.makedirs(parent, exist_ok=True)
    except Exception:
        return False
    return os.access(parent, os.W_OK)


def is_autostart_enabled():
    if is_running_in_flatpak():
        try:
            cfg_path = os.path.join(get_config_dir(), "settings.json")
            if os.path.exists(cfg_path):
                with open(cfg_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    val = data.get("autostart_enabled") if isinstance(data, dict) else None
                    # Treat null/absent as "unknown" and fall through to the
                    # desktop entry checks instead of reporting a false negative.
                    if val is not None:
                        return bool(val)
        except Exception:
            pass
    filepath = get_autostart_filepath()
    if os.path.exists(filepath):
        return True
    autostart_dir = os.path.dirname(filepath)
    for legacy_name in LEGACY_AUTOSTART_FILENAMES:
        if os.path.exists(os.path.join(autostart_dir, legacy_name)):
            return True
    return False


def get_executable_command(start_minimized=False):
    min_flag = " --minimized" if start_minimized else ""

    # 1. Check if running from AppImage
    appimage_path = os.environ.get("APPIMAGE")
    if appimage_path and os.path.exists(appimage_path):
        return f'"{appimage_path}"{min_flag}'

    # 2. Check if running inside Flatpak
    if os.path.exists("/.flatpak-info") or os.environ.get("FLATPAK_ID"):
        flatpak_id = os.environ.get("FLATPAK_ID", "bd.com.zihad.BengalDownloadManager")
        return f'flatpak run {flatpak_id}{min_flag}'

    # 3. Check if running inside Snap
    if os.environ.get("SNAP") or os.environ.get("SNAP_NAME"):
        snap_name = os.environ.get("SNAP_NAME", "bengal-download-manager")
        return f'{snap_name}{min_flag}'

    # 4. Check if running as PyInstaller binary / frozen executable
    if getattr(sys, 'frozen', False):
        return f'"{sys.executable}"{min_flag}'

    # 5. Standard Python / dev environment
    main_py = os.path.abspath(sys.argv[0])
    return f'"{sys.executable}" "{main_py}"{min_flag}'


def is_running_in_flatpak() -> bool:
    """Checks whether the application is currently running inside a Flatpak sandbox."""
    return os.path.exists("/.flatpak-info") or bool(os.environ.get("FLATPAK_ID"))


def is_running_in_snap() -> bool:
    """Checks whether the application is currently running inside a Snap sandbox."""
    return bool(os.environ.get("SNAP"))


def is_user_flatpak() -> bool:
    """Detects whether the running Flatpak instance is installed as user or system."""
    if os.path.exists("/.flatpak-info"):
        try:
            with open("/.flatpak-info", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    if line.startswith("app-path="):
                        val = line.split("=", 1)[1].strip()
                        if ".local/share/flatpak" in val or "/home/" in val or "/var/home/" in val:
                            return True
                        elif "/var/lib/flatpak" in val:
                            return False
        except Exception:
            pass
    real_home = get_user_home_dir()
    user_app = os.path.join(real_home, ".local", "share", "flatpak", "app", "bd.com.zihad.BengalDownloadManager")
    if os.path.exists(user_app):
        return True
    return False


def get_flatpak_autostart_icon() -> str:
    """
    Resolves the canonical Flatpak icon on the host for autostart .desktop entries.
    Returns the user installation icon if installed with --user, or the system icon
    if installed system-wide.
    """
    home = get_user_home_dir()
    if is_user_flatpak():
        user_candidates = [
            os.path.join(home, ".local", "share", "flatpak", "exports", "share", "icons", "hicolor", "scalable", "apps", "bd.com.zihad.BengalDownloadManager.svg"),
            os.path.join(home, ".local", "share", "flatpak", "exports", "share", "icons", "hicolor", "512x512", "apps", "bd.com.zihad.BengalDownloadManager.png"),
            os.path.join(home, ".local", "share", "flatpak", "exports", "share", "icons", "hicolor", "256x256", "apps", "bd.com.zihad.BengalDownloadManager.png"),
            os.path.join(home, ".local", "share", "flatpak", "exports", "share", "icons", "hicolor", "128x128", "apps", "bd.com.zihad.BengalDownloadManager.png"),
        ]
        for p in user_candidates:
            if os.path.exists(p):
                return p
        return user_candidates[0]
    else:
        sys_candidates = [
            "/var/lib/flatpak/exports/share/icons/hicolor/scalable/apps/bd.com.zihad.BengalDownloadManager.svg",
            "/var/lib/flatpak/exports/share/icons/hicolor/512x512/apps/bd.com.zihad.BengalDownloadManager.png",
            "/var/lib/flatpak/exports/share/icons/hicolor/256x256/apps/bd.com.zihad.BengalDownloadManager.png",
            "/var/lib/flatpak/exports/share/icons/hicolor/128x128/apps/bd.com.zihad.BengalDownloadManager.png",
        ]
        for p in sys_candidates:
            if os.path.exists(p):
                return p
        return sys_candidates[0]


FLATPAK_AUTOSTART_EXECUTABLE = "bengal-download-manager"
FLATPAK_AUTOSTART_SETTINGS_KEY = "flatpak_autostart"


def get_flatpak_autostart_commandline(start_minimized: bool = False) -> list:
    """
    Returns the command line the XDG Background portal should execute inside
    the Flatpak sandbox when starting the application at login.

    The portal rewrites this into
    ``flatpak run --command=bengal-download-manager <app-id> [--minimized]``.
    """
    commandline = [FLATPAK_AUTOSTART_EXECUTABLE]
    if start_minimized:
        commandline.append("--minimized")
    return commandline


def get_flatpak_autostart_state(enabled: bool, start_minimized: bool, registered: bool) -> dict:
    """
    Builds the ``flatpak_autostart`` settings block that records what the
    Background portal actually accepted, so startup drift can be detected and
    repaired without guessing from the sandbox-invisible host entry.
    """
    return {
        "registered": bool(registered),
        "commandline": (
            get_flatpak_autostart_commandline(start_minimized)
            if registered and enabled
            else []
        ),
        "updated_at": int(time.time()),
    }


def _set_flatpak_autostart_portal(enabled: bool, start_minimized: bool = False) -> bool:
    """
    Configures autostart via the XDG Desktop Background Portal (org.freedesktop.portal.Background)
    and synchronizes the autostart .desktop entry with the appropriate system or user Flatpak icon.
    """
    portal_success = False
    commandline = get_flatpak_autostart_commandline(start_minimized)
    reason = (
        "Launch Bengal Download Manager on system startup"
        if enabled
        else "Disable Bengal Download Manager autostart"
    )

    # 1. Try invoking via gdbus CLI (which correctly marshals 'as' commandline arrays).
    #    A frozen/PyInstaller build exports LD_LIBRARY_PATH=/tmp/_MEI..., which makes
    #    the system gdbus load the bundled (ABI-mismatched) GLib and abort before it
    #    can reach the portal. Always hand the child a sanitized environment.
    if shutil.which("gdbus"):
        try:
            cmd = [
                "gdbus", "call", "--session",
                "--dest", "org.freedesktop.portal.Desktop",
                "--object-path", "/org/freedesktop/portal/desktop",
                "--method", "org.freedesktop.portal.Background.RequestBackground",
                "",
            ]
            if enabled:
                formatted_args = ", ".join(f"'{arg}'" for arg in commandline)
                body = (
                    f"{{'reason': <'{reason}'>, "
                    f"'autostart': <true>, 'commandline': <[{formatted_args}]>, "
                    f"'dbus-activatable': <false>}}"
                )
            else:
                body = (
                    f"{{'reason': <'{reason}'>, "
                    "'autostart': <false>, 'dbus-activatable': <false>}"
                )

            res = subprocess.run(
                cmd + [body],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
                env=get_clean_env(),
            )
            if res.returncode == 0:
                portal_success = True
            elif getattr(res, "stderr", ""):
                print(f"Portal Background gdbus call failed: {res.stderr.strip()}")
        except Exception as e:
            print(f"Failed to call portal Background via gdbus: {e}")

    # 2. Fallback to PyQt6 QDBus if gdbus is not present or failed. The
    #    commandline option must be included here as well: dropping it makes the
    #    portal write Exec=flatpak run <app-id> with no --minimized argument.
    if not portal_success:
        try:
            from PyQt6.QtDBus import QDBusConnection, QDBusMessage
            from PyQt6.QtCore import QVariant

            bus = QDBusConnection.sessionBus()
            if bus.isConnected():
                msg = QDBusMessage.createMethodCall(
                    "org.freedesktop.portal.Desktop",
                    "/org/freedesktop/portal/desktop",
                    "org.freedesktop.portal.Background",
                    "RequestBackground"
                )
                opts = {
                    "reason": QVariant(reason),
                    "autostart": QVariant(bool(enabled)),
                    "dbus-activatable": QVariant(False),
                }
                if enabled:
                    opts["commandline"] = QVariant(commandline)
                msg.setArguments(["", opts])
                reply = bus.call(msg)
                if reply.type() != QDBusMessage.MessageType.ErrorMessage:
                    portal_success = True
        except Exception as e:
            print(f"Failed to call portal Background via QDBus: {e}")

    if not portal_success:
        print("Warning: could not register autostart with org.freedesktop.portal.Background")

    # 3. Synchronize the host autostart .desktop entry and inject the Flatpak logo.
    # Inside a standard sandbox this directory is not writable, so the portal owns
    # the entry; only attempt the sync where the path is actually accessible.
    filepath = get_autostart_filepath()
    autostart_dir = os.path.dirname(filepath)
    if enabled:
        if not _can_write_autostart_entry(filepath):
            return portal_success
        try:
            os.makedirs(autostart_dir, exist_ok=True)
            icon_path = get_flatpak_autostart_icon()
            exec_cmd = f"flatpak run bd.com.zihad.BengalDownloadManager{' --minimized' if start_minimized else ''}"

            if os.path.exists(filepath):
                with open(filepath, "r", encoding="utf-8") as f:
                    content = f.read()

                lines = content.splitlines()
                has_icon = False
                has_exec = False
                new_lines = []
                for line in lines:
                    if line.startswith("Icon="):
                        new_lines.append(f"Icon={icon_path}")
                        has_icon = True
                    elif line.startswith("Exec="):
                        new_lines.append(f"Exec={exec_cmd}")
                        has_exec = True
                    elif line.startswith("Name=") and ("bd.com.zihad" in line):
                        new_lines.append("Name=Bengal Download Manager")
                    else:
                        new_lines.append(line)

                if not has_icon:
                    inserted = False
                    final_lines = []
                    for line in new_lines:
                        final_lines.append(line)
                        if line.strip() == "[Desktop Entry]":
                            final_lines.append(f"Icon={icon_path}")
                            inserted = True
                    if not inserted:
                        final_lines.append(f"Icon={icon_path}")
                    new_lines = final_lines

                if not has_exec:
                    new_lines.append(f"Exec={exec_cmd}")

                with open(filepath, "w", encoding="utf-8") as f:
                    f.write("\n".join(new_lines) + "\n")
            else:
                desktop_content = f"""[Desktop Entry]
Type=Application
Name=Bengal Download Manager
Comment=High-performance multi-threaded download manager
Exec={exec_cmd}
Icon={icon_path}
Terminal=false
StartupWMClass=bd.com.zihad.BengalDownloadManager
Categories=Network;FileTransfer;
X-GNOME-Autostart-enabled=true
X-XDP-Autostart=bd.com.zihad.BengalDownloadManager
X-Flatpak=bd.com.zihad.BengalDownloadManager
"""
                with open(filepath, "w", encoding="utf-8") as f:
                    f.write(desktop_content)

            os.chmod(filepath, 0o755)
        except Exception as e:
            print(f"Failed to set flatpak autostart entry: {e}")
    else:
        if _can_write_autostart_entry(filepath):
            try:
                if os.path.exists(filepath):
                    os.remove(filepath)
            except Exception as e:
                print(f"Failed to remove autostart file {filepath}: {e}")

    return portal_success


def set_autostart_enabled(enabled, start_minimized=False):
    enabled = bool(enabled)
    start_minimized = bool(start_minimized) if enabled else False

    if is_running_in_flatpak():
        success = _set_flatpak_autostart_portal(enabled, start_minimized=start_minimized)
        # Record both the requested state and what the portal actually accepted.
        # `registered` is what the startup drift repair consults, so a failed
        # call is retried on the next launch instead of leaving a silent stale
        # entry behind.
        _update_settings_file({
            "autostart_enabled": enabled,
            "start_minimized": start_minimized,
            FLATPAK_AUTOSTART_SETTINGS_KEY: get_flatpak_autostart_state(
                enabled, start_minimized, success
            ),
        })
        return success

    # Persist autostart state in settings.json for all environments. This also
    # clears the stale "start minimized" flag when autostart is turned off.
    _update_settings_file({
        "autostart_enabled": bool(enabled),
        "start_minimized": bool(start_minimized) if enabled else False,
    })

    filepath = get_autostart_filepath()
    autostart_dir = os.path.dirname(filepath)
    if enabled:
        exec_cmd = get_executable_command(start_minimized)
        wmclass = "bd.com.zihad.BengalDownloadManager"
        icon_val = "bd.com.zihad.BengalDownloadManager"
        if os.environ.get("SNAP"):
            snap_instance = os.environ.get("SNAP_INSTANCE_NAME") or os.environ.get("SNAP_NAME", "bengal-download-manager")
            snap_app = os.environ.get("SNAP_APP_NAME", "bengal-download-manager")
            wmclass = f"{snap_instance}_{snap_app}"
            icon_val = f"/snap/{snap_instance}/current/meta/gui/icon.png"

        desktop_content = f"""[Desktop Entry]
Type=Application
Name=Bengal Download Manager
Comment=High-performance multi-threaded download manager
Exec={exec_cmd}
Icon={icon_val}
Terminal=false
StartupWMClass={wmclass}
Categories=Network;FileTransfer;
X-GNOME-Autostart-enabled=true
"""
        try:
            os.makedirs(autostart_dir, exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(desktop_content)
            os.chmod(filepath, 0o755)

            # Clean up any legacy or duplicate autostart desktop entries in this directory
            # (In snap environments, unmatched .desktop files cause snap-userd to abort startup)
            active_name = os.path.basename(filepath)
            for legacy_name in LEGACY_AUTOSTART_FILENAMES:
                if legacy_name != active_name:
                    legacy_path = os.path.join(autostart_dir, legacy_name)
                    if os.path.exists(legacy_path):
                        try:
                            os.remove(legacy_path)
                        except Exception:
                            pass
            return True
        except Exception as e:
            print(f"Failed to write autostart file: {e}")
            return False
    else:
        # Remove target autostart file and any legacy autostart entries
        success = True
        for name in LEGACY_AUTOSTART_FILENAMES:
            target = os.path.join(autostart_dir, name)
            if os.path.exists(target):
                try:
                    os.remove(target)
                except Exception as e:
                    print(f"Failed to remove autostart file {target}: {e}")
                    success = False
        if os.path.exists(filepath):
            try:
                os.remove(filepath)
            except Exception as e:
                print(f"Failed to remove autostart file {filepath}: {e}")
                success = False
        return success


def sync_flatpak_autostart(on_update=None) -> bool:
    """
    Repairs a drifted or missing Flatpak Background portal registration.

    Older builds could fall back to a QDBus call that omitted the
    ``commandline`` option, leaving the host entry as ``flatpak run <app-id>``
    without ``--minimized``. Comparing the recorded command line with the
    desired one lets an upgraded build repair that entry once on next launch.

    ``on_update`` (optional) receives the refreshed ``flatpak_autostart``
    block so a running MainWindow can keep its in-memory settings in sync.

    Returns True only when a repair call was issued and accepted.
    """
    if not is_running_in_flatpak():
        return False

    try:
        cfg_path = os.path.join(get_config_dir(), "settings.json")
        with open(cfg_path, "r", encoding="utf-8") as f:
            settings = json.load(f)
    except Exception:
        return False

    if not isinstance(settings, dict) or not settings.get("autostart_enabled"):
        return False

    start_minimized = bool(settings.get("start_minimized"))
    desired_commandline = get_flatpak_autostart_commandline(start_minimized)
    recorded = settings.get(FLATPAK_AUTOSTART_SETTINGS_KEY)
    if not isinstance(recorded, dict):
        recorded = {}

    if recorded.get("registered") and recorded.get("commandline") == desired_commandline:
        return False

    success = _set_flatpak_autostart_portal(True, start_minimized=start_minimized)
    state = get_flatpak_autostart_state(True, start_minimized, success)
    _update_settings_file({FLATPAK_AUTOSTART_SETTINGS_KEY: state})
    if callable(on_update):
        try:
            on_update(state)
        except Exception:
            pass
    return success


POPULAR_MEDIA_DOMAINS = {
    # YouTube & Shorts
    "youtube.com", "www.youtube.com", "m.youtube.com", "youtu.be", "youtube-nocookie.com",
    # Twitter / X
    "twitter.com", "www.twitter.com", "x.com", "www.x.com", "vxtwitter.com", "fxtwitter.com", "fixupx.com", "t.co",
    # Facebook & Reels
    "facebook.com", "www.facebook.com", "m.facebook.com", "fb.watch", "fb.com", "www.fb.com",
    # TikTok
    "tiktok.com", "www.tiktok.com", "m.tiktok.com", "vm.tiktok.com", "vt.tiktok.com",
    # Instagram & Reels
    "instagram.com", "www.instagram.com", "instagr.am",
    # Vimeo
    "vimeo.com", "www.vimeo.com", "player.vimeo.com",
    # Dailymotion
    "dailymotion.com", "www.dailymotion.com", "dai.ly",
    # Twitch
    "twitch.tv", "www.twitch.tv", "m.twitch.tv", "clips.twitch.tv",
    # Reddit
    "reddit.com", "www.reddit.com", "old.reddit.com", "v.redd.it",
    # Other popular media sites
    "bilibili.com", "www.bilibili.com",
    "soundcloud.com", "www.soundcloud.com", "m.soundcloud.com",
    "pinterest.com", "www.pinterest.com", "pin.it",
    "streamable.com", "www.streamable.com",
    "vk.com", "www.vk.com",
    "rumble.com", "www.rumble.com",
    "kick.com", "www.kick.com",
    "bitchute.com", "www.bitchute.com",
    "odysee.com", "www.odysee.com",
    "ok.ru", "www.ok.ru",
    "bandcamp.com", "www.bandcamp.com",
    "mixcloud.com", "www.mixcloud.com"
}


GENERIC_MEDIA_TITLES = {
    "facebook", "fb", "youtube", "yt", "instagram", "tiktok", "twitter", "x",
    "reddit", "vimeo", "dailymotion", "twitch", "bilibili", "soundcloud",
    "rumble", "kick", "streamable", "pinterest", "video", "videos", "watch",
    "reel", "reels", "shorts", "clip", "media", "media stream", "video stream",
    "untitled", "untitled media", "master", "index", "videoplayback", "stream",
    "unknown", "post", "status", "media_download"
}


def is_generic_media_title(title: str) -> bool:
    """
    Returns True if the title is absent, empty, too short, or a generic platform name / placeholder.
    """
    if not title or not isinstance(title, str):
        return True
    t = title.strip().lower()
    if not t or len(t) < 2:
        return True
    if t in GENERIC_MEDIA_TITLES:
        return True
    base, _ = os.path.splitext(t)
    if base in GENERIC_MEDIA_TITLES:
        return True
    if re.match(r"^\(\d+\)\s*(facebook|twitter|x|instagram|notifications|reddit)", t):
        return True
    if re.match(r"^(facebook|twitter|instagram)\s*[-–—|]", t):
        return True
    return False


def is_media_downloader_url(data):
    """
    Checks if the provided URL string originates from a popular media/video source
    supported by yt-dlp, or represents an HLS/DASH streaming manifest (.m3u8, .mpd).
    """
    if not data:
        return False
    parts = str(data).split("|")
    raw_url = parts[0].strip()
    if len(parts) > 4 and parts[4] in ("1", "true", "True"):
        try:
            parsed = urlparse(raw_url)
            netloc = parsed.netloc.lower().split(":")[0]
            if any(netloc == d or netloc.endswith("." + d) for d in POPULAR_MEDIA_DOMAINS):
                return is_canonical_media_page_url(raw_url)
        except Exception:
            pass
        return True
    try:
        parsed = urlparse(raw_url)
        netloc = parsed.netloc.lower()
        if ":" in netloc:
            netloc = netloc.split(":")[0]
        if not netloc:
            return False
        for domain in POPULAR_MEDIA_DOMAINS:
            if netloc == domain or netloc.endswith("." + domain):
                return is_canonical_media_page_url(raw_url)
        clean_url = raw_url.lower().split("?")[0].split("#")[0]
        if (clean_url.endswith((".m3u8", ".mpd", ".m4s")) or
            ".m3u8" in raw_url.lower() or
            ".mpd" in raw_url.lower() or
            "/videoplayback" in raw_url.lower() or
            "/hls/" in raw_url.lower() or
            "/hls2/" in raw_url.lower() or
            "/dash/" in raw_url.lower()):
            return True
    except Exception:
        pass
    return False


def is_canonical_media_page_url(data: str) -> bool:
    """
    Checks if a URL is a specific video/media page (with video ID/path),
    and NOT just a root domain, home feed, or landing page (e.g. https://www.tiktok.com/).
    """
    if not data:
        return False
    raw_url = str(data).split("|")[0].strip()
    try:
        parsed = urlparse(raw_url)
        path = parsed.path.rstrip("/").lower()
        query = parsed.query.lower()
        netloc = parsed.netloc.lower()
        if ":" in netloc:
            netloc = netloc.split(":")[0]

        # Bare root or feed pages are NEVER single media pages
        if not path or path in ("", "/", "/foryou", "/following", "/explore", "/live", "/home", "/feed"):
            if not query or not ("v=" in query or "video_id=" in query or "watch" in query):
                return False

        # Short link and clip domains are always canonical video links if they have a path
        if any(short in netloc for short in ("vt.tiktok.com", "vm.tiktok.com", "fb.watch", "youtu.be", "dai.ly", "pin.it", "v.redd.it", "clips.twitch.tv")):
            return len(path) > 1

        # Platform specific checks:
        if "tiktok.com" in netloc:
            return "/video/" in path or "/v/" in path or bool(re.search(r"/\d{18,20}", path))
        if "facebook.com" in netloc:
            return "/reel/" in path or "/watch" in path or "/videos/" in path or "v=" in query
        if "instagram.com" in netloc:
            return "/reel/" in path or "/p/" in path or "/tv/" in path or "/reels/" in path
        if "twitter.com" in netloc or "x.com" in netloc:
            return "/status/" in path
        if "youtube.com" in netloc:
            return "v=" in query or "/shorts/" in path or "/embed/" in path or "/watch" in path
        if "reddit.com" in netloc:
            return "/comments/" in path

        # For generic sites, if path has more than just '/'
        return len(path) > 1
    except Exception:
        return False


def sanitize_media_url(data: str) -> str:
    """
    Sanitizes media URLs by stripping tracking, dynamic search, and autogenerated
    mix/radio parameters (e.g. YouTube Mix/Radio &list=RD..., &start_radio=1,
    &pp=..., &si=..., &feature=...) while preserving genuine playlists (/playlist?list=PL...)
    and video parameters.
    """
    if not data:
        return ""
    raw_url = str(data).split("|", 1)[0].strip()
    try:
        from urllib.parse import parse_qs, urlencode, urlunparse
        parsed = urlparse(raw_url)
        domain = parsed.netloc.lower()
        if ":" in domain:
            domain = domain.split(":")[0]
        if "youtube.com" in domain or "youtu.be" in domain:
            qs = parse_qs(parsed.query, keep_blank_values=True)
            if "v" in qs or "shorts" in parsed.path:
                if "list" in qs:
                    lists = qs["list"]
                    # WL = Watch Later (private / auth-only)
                    if any(l == "WL" for l in lists):
                        del qs["list"]
                qs.pop("start_radio", None)
                qs.pop("pp", None)
                qs.pop("si", None)
                qs.pop("feature", None)
                qs.pop("index", None)
                clean_query = urlencode(qs, doseq=True)
                return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, clean_query, parsed.fragment))
            elif "youtu.be" in domain:
                qs = parse_qs(parsed.query, keep_blank_values=True)
                qs.pop("si", None)
                qs.pop("feature", None)
                clean_query = urlencode(qs, doseq=True)
                return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, clean_query, parsed.fragment))
        elif "tiktok.com" in domain:
            qs = parse_qs(parsed.query, keep_blank_values=True)
            for k in ["is_from_webapp", "sender_device", "share_app_id", "share_item_id", "share_link_id"]:
                qs.pop(k, None)
            clean_query = urlencode(qs, doseq=True)
            return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, clean_query, parsed.fragment))
    except Exception:
        pass
    return raw_url


def is_playlist_url(data: str) -> bool:
    """Checks whether the URL contains a valid playlist identifier."""
    if not data or not isinstance(data, str):
        return False
    from urllib.parse import urlparse, parse_qs
    try:
        parsed = urlparse(data.strip())
        qs = parse_qs(parsed.query)
        if "list" in qs and qs["list"]:
            lists = qs["list"]
            # Exclude special user-private lists that cannot be downloaded without cookies (WL = Watch Later)
            if any(l == "WL" for l in lists):
                return False
            return True
        if "/playlist" in parsed.path:
            return True
    except Exception:
        pass
    return False


def is_mixed_media_url(data: str) -> bool:
    """Checks whether the URL contains BOTH a video identifier and a playlist identifier."""
    if not data or not isinstance(data, str):
        return False
    from urllib.parse import urlparse, parse_qs
    try:
        parsed = urlparse(data.strip())
        domain = parsed.netloc.lower()
        if "youtube.com" in domain or "youtu.be" in domain:
            qs = parse_qs(parsed.query)
            has_video = bool("v" in qs or "/watch" in parsed.path or "/shorts/" in parsed.path or "youtu.be" in domain)
            has_playlist = bool("list" in qs and qs["list"])
            if has_playlist:
                lists = qs["list"]
                if any(l == "WL" for l in lists):
                    return False
            return has_video and has_playlist
    except Exception:
        pass
    return False


def strip_playlist_from_url(data: str) -> str:
    """Strips playlist parameters from a mixed URL, returning the pure single video URL."""
    if not data or not isinstance(data, str):
        return ""
    from urllib.parse import urlparse, parse_qs, urlencode, urlunparse
    try:
        parsed = urlparse(data.strip())
        qs = parse_qs(parsed.query, keep_blank_values=True)
        qs.pop("list", None)
        qs.pop("index", None)
        clean_query = urlencode(qs, doseq=True)
        return urlunparse((parsed.scheme, parsed.netloc, parsed.path, parsed.params, clean_query, parsed.fragment))
    except Exception:
        return data


def extract_playlist_id(data: str) -> str:
    """Extracts the playlist ID string from a playlist URL."""
    if not data or not isinstance(data, str):
        return ""
    from urllib.parse import urlparse, parse_qs
    try:
        parsed = urlparse(data.strip())
        qs = parse_qs(parsed.query)
        if "list" in qs and qs["list"]:
            return qs["list"][0]
    except Exception:
        pass
    return ""


def extract_playlist_from_url(data: str) -> str:
    """Returns the canonical playlist URL from a mixed or playlist URL."""
    pl_id = extract_playlist_id(data)
    if pl_id:
        if pl_id.startswith("RD"):
            return data
        return f"https://www.youtube.com/playlist?list={pl_id}"
    return data


def sanitize_media_filename(title: str, ext: str = ".mp4", max_len: int = 90) -> str:
    """
    Sanitize and truncate media title to avoid filesystem errors (e.g. Errno 36 File name too long)
    and ensure consistent filename resolution across the app while preserving counter suffixes.
    """
    if not title:
        title = "media"
    clean_base = re.sub(r'[\\/*?:"<>|]', "_", str(title)).strip()
    if not clean_base:
        clean_base = "media"

    # Extract any existing tags or duplicate counter suffixes like " [id] [1080p]", " (1)", " [id] (1)"
    pattern = r'^(.*?)(\s*(?:\[[^\]]+\]|\(\d+\))+(?:\s*(?:\[[^\]]+\]|\(\d+\)))*)$'
    m = re.search(pattern, clean_base)
    if m and m.group(2).strip():
        main_part, suffix = m.group(1), m.group(2)
        eff_limit = max(10, max_len - len(suffix.encode("utf-8")))
        while len(main_part.encode("utf-8")) > eff_limit:
            main_part = main_part.encode("utf-8")[:eff_limit].decode("utf-8", errors="ignore").rstrip("_ ").strip()
            if not main_part:
                main_part = "media"
                break
        clean_base = f"{main_part}{suffix}"
    else:
        while len(clean_base.encode("utf-8")) > max_len:
            clean_base = clean_base.encode("utf-8")[:max_len].decode("utf-8", errors="ignore").rstrip("_ ").strip()
            if not clean_base:
                clean_base = "media"
                break

    if clean_base.lower().endswith(".auto"):
        clean_base = clean_base[:-5].rstrip("_ ").strip() or "media"
    elif clean_base.lower().endswith(".best"):
        clean_base = clean_base[:-5].rstrip("_ ").strip() or "media"

    clean_ext = (ext or "").lower().strip()
    if not clean_ext or clean_ext in (".auto", ".best", "auto", "best"):
        ext = ".mp4"
    elif not ext.startswith("."):
        ext = f".{ext}"
    return f"{clean_base}{ext}"


def sanitize_media_folder_name(name: str, max_len: int = 90) -> str:
    """
    Sanitize folder/directory name (such as playlist titles) to avoid filesystem errors
    and ensure directory names never have media file extensions appended (e.g. '.mp4').
    """
    if not name:
        name = "Playlist"
    clean_base = re.sub(r'[\\/*?:"<>|]', "_", str(name)).strip()
    clean_base = clean_base.strip(". ")
    if not clean_base:
        clean_base = "Playlist"

    while len(clean_base.encode("utf-8")) > max_len:
        clean_base = clean_base.encode("utf-8")[:max_len].decode("utf-8", errors="ignore").rstrip("_ .").strip()
        if not clean_base:
            clean_base = "Playlist"
            break

    known_exts = (".mp4", ".mkv", ".webm", ".avi", ".mov", ".flv", ".mp3", ".m4a", ".opus", ".flac", ".wav", ".auto", ".best")
    for _ext in known_exts:
        if clean_base.lower().endswith(_ext):
            clean_base = clean_base[:-len(_ext)].rstrip("_ .").strip() or "Playlist"
            break

    return clean_base


def get_unique_media_filepath(save_dir: str, filename: str) -> str:
    """
    Ensures a unique filepath for media downloads. Checks across all potential
    media extensions (.mp4, .mkv, .webm, .mp3, .m4a, .flv, .avi) to prevent
    yt-dlp from skipping downloads when re-downloading different qualities of the same media.
    """
    base_name, ext = os.path.splitext(filename)
    if base_name.lower().endswith(".auto"):
        base_name = base_name[:-5].rstrip("_ ").strip() or "media"
    elif base_name.lower().endswith(".best"):
        base_name = base_name[:-5].rstrip("_ ").strip() or "media"

    clean_ext = (ext or "").lower().strip()
    if not clean_ext or clean_ext in (".auto", ".best", "auto", "best"):
        ext = ".mp4"

    media_exts = [ext, ".mp4", ".mkv", ".webm", ".mp3", ".m4a", ".flv", ".avi"]

    def _exists(stem):
        return any(os.path.exists(os.path.join(save_dir, f"{stem}{e}")) for e in media_exts)

    cand_path = os.path.join(save_dir, f"{base_name}{ext}")
    counter = 1
    current_stem = base_name
    while _exists(current_stem):
        current_stem = f"{base_name} ({counter})"
        cand_path = os.path.join(save_dir, f"{current_stem}{ext}")
        counter += 1

    return cand_path


def advance_semantic_version(x: int, y: int, z: int) -> tuple[int, int, str]:
    """
    Advances the patch version. When patch version reaches or exceeds 99,
    rolls over minor version (y + 1) and resets patch to '00'.
    Patch numbers are 2-digit zero-padded (e.g. '01', '02', ..., '99').
    e.g. (0, 2, 1) -> (0, 2, '02')
         (0, 2, 2) -> (0, 2, '03')
         (0, 2, 99) -> (0, 3, '00')
         (0, 3, 0) -> (0, 3, '01')
    """
    if z >= 99:
        return x, y + 1, "00"
    return x, y, f"{z + 1:02d}"


def determine_next_release_tag(
    manual_tag: str = "",
    ref: str = "refs/heads/dev",
    tags_list: list[str] | None = None
) -> tuple[str, str]:
    """
    Determines next git tag and version string based on existing tags and git branch ref.
    Alpha releases on non-main branches use upcoming advance version tags (e.g. 0.1.79 -> 0.1.80-alpha.1).
    """
    pattern = re.compile(r"^v?([0-9]+)\.([0-9]+)\.([0-9]+)(?:-([a-zA-Z]+)\.([0-9]+))?$")
    if manual_tag:
        tag = manual_tag if manual_tag.startswith("v") else f"v{manual_tag}"
        version = tag[1:] if tag.startswith("v") else tag
        return tag, version

    if tags_list is None:
        try:
            tags_list = subprocess.check_output(["git", "tag", "-l"]).decode("utf-8").split("\n")
        except Exception:
            tags_list = []

    parsed = []
    existing_tags = set()
    for t in tags_list:
        t_clean = t.strip()
        if not t_clean:
            continue
        existing_tags.add(t_clean)
        m = pattern.match(t_clean)
        if m:
            x = int(m.group(1))
            y = int(m.group(2))
            z = int(m.group(3))
            z_raw = m.group(3)
            suffix = m.group(4) or ""
            is_stable = (suffix == "")
            n = int(m.group(5)) if m.group(5) else 0
            parsed.append((x, y, z, is_stable, n, z_raw, suffix, t_clean))

    if not parsed:
        latest = (0, 1, 0, False, 0, "00", "alpha", "v0.1.00-alpha.0")
    else:
        parsed.sort(key=lambda item: (item[0], item[1], item[2], item[3], item[4]))
        latest = parsed[-1]

    x, y, z, is_stable, n, z_raw, suffix, latest_tag = latest
    suffix = suffix or "alpha"

    is_main = (ref == "refs/heads/main")

    if is_main:
        if not is_stable:
            tag = f"v{x}.{y}.{z:02d}"
        else:
            nx, ny, nz = advance_semantic_version(x, y, z)
            tag = f"v{nx}.{ny}.{nz}"

        while tag in existing_tags:
            m = pattern.match(tag)
            if m:
                tx, ty, tz = int(m.group(1)), int(m.group(2)), int(m.group(3))
                nx, ny, nz = advance_semantic_version(tx, ty, tz)
                tag = f"v{nx}.{ny}.{nz}"
            else:
                break
    else:
        if not is_stable:
            next_n = n + 1
            tag = f"v{x}.{y}.{z:02d}-{suffix}.{next_n}"
        else:
            nx, ny, nz = advance_semantic_version(x, y, z)
            tag = f"v{nx}.{ny}.{nz}-alpha.1"

        while tag in existing_tags:
            m = pattern.match(tag)
            if m:
                tx, ty, tz = int(m.group(1)), int(m.group(2)), int(m.group(3))
                tsuffix = m.group(4) or "alpha"
                tn = int(m.group(5)) if m.group(5) else 0
                tag = f"v{tx}.{ty}.{tz:02d}-{tsuffix}.{tn + 1}"
            else:
                break

    version = tag[1:] if tag.startswith("v") else tag
    return tag, version


def wrap_url_tooltip(url: str, max_line_len: int = 80) -> str:
    """
    Wraps long URLs for display in tooltips so they do not exceed screen width.
    Breaks preferentially after natural URL delimiters (&, ?, /, =, ;) when
    approaching max_line_len, or hard breaks at max_line_len if no delimiter exists.
    """
    if not url:
        return ""
    if len(url) <= max_line_len:
        return url

    delimiters = {'?', '&', '/', '=', ';', '#'}
    lines = []
    current_line = []
    current_len = 0
    min_break_len = max(40, max_line_len - 25)

    for i, c in enumerate(url):
        current_line.append(c)
        current_len += 1

        if c in delimiters and current_len >= min_break_len:
            # Avoid breaking inside the protocol scheme (e.g. http://)
            if c == '/' and i >= 1 and url[i - 1] == '/' and i >= 2 and url[i - 2] == ':':
                continue
            if c == '/' and i + 1 < len(url) and url[i + 1] == '/':
                continue
            lines.append("".join(current_line))
            current_line = []
            current_len = 0
        elif current_len >= max_line_len:
            lines.append("".join(current_line))
            current_line = []
            current_len = 0

    if current_line:
        lines.append("".join(current_line))

    return "\n".join(lines)




