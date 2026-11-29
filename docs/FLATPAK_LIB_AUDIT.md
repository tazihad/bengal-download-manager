# Flatpak `/app/lib` Audit — What Is Unneeded

Audit of the Flathub 0.3.25 deployment:

```
/var/lib/flatpak/app/bd.com.zihad.BengalDownloadManager/current/active/files/lib/
```

See also [`FLATPAK_PYTHON_BLOAT.md`](FLATPAK_PYTHON_BLOAT.md) for the
`site-packages` analysis.

---

## Method

The installed app is a **frozen PyInstaller `--onedir` bundle**. Everything the
app needs at runtime lives in
`lib/bengal-download-manager/_internal/`. To decide what else under `lib/` is
unused I checked four things:

1. **Runtime environment inside the sandbox**

   ```
   $ flatpak run --command=sh bd.com.zihad.BengalDownloadManager \
       -c 'echo "LD_LIBRARY_PATH=$LD_LIBRARY_PATH"; echo "PYTHONPATH=$PYTHONPATH"'
   LD_LIBRARY_PATH=
   PYTHONPATH=
   ```

   `/app/lib` is not on the dynamic-loader path and `/app/lib/python3.13` is
   not on `sys.path`.

2. **PyInstaller's Qt runtime hook** (`PyInstaller/hooks/rthooks/pyi_rth_pyqt6.py`)
   forces Qt to use the bundle:

   ```python
   os.environ['QT_PLUGIN_PATH'] = os.path.join(sys._MEIPASS, 'PyQt6', 'Qt6', 'plugins')
   os.environ['QML2_IMPORT_PATH'] = os.path.join(sys._MEIPASS, 'PyQt6', 'Qt6', 'qml')
   ```

   So `/app/lib/plugins` and `/app/lib/qml` are never searched.

3. **ELF dependency audit** — 300 ELF files in the bundle, all `NEEDED`
   entries resolved against `_internal` plus the `org.kde.Platform` runtime:

   ```
   ELF files inspected: 300
   Distinct NEEDED libs not provided by _internal: 13
   (all 13 resolve from the runtime: libc, libm, libGL, libEGL, libxcb,
    libwayland-*, libdrm, ld-linux)

   libs resolved ONLY from /app/lib: (none)
   ```

4. **Source / binary references** — no `/app/lib` references exist in
   `src/` or in the frozen bundle; the only hard-coded sandbox paths are
   `/app/share/...` and `/app/bin/aria2c`. The latter is a fallback that never
   wins because `find_aria2()` checks `sys._MEIPASS/assets/bin/...` first.

The app also imports only `QtCore`, `QtDBus`, `QtGui`, `QtNetwork`, `QtSvg`,
`QtWidgets`, and `sip`; there is no `QtQml`, `QtQuick`, `QtPdf`, or
`QtWebEngine` import anywhere.

---

## Verdict per entry

| Path under `files/lib/` | Size (`du`) | Verdict | Why |
| --- | ---: | --- | --- |
| `bengal-download-manager/` | 261 MiB | **KEEP** | The frozen application bundle. |
| `python3.13/` | 43 MiB | **REMOVE** | Only contains `site-packages` (PyQt6 base payload + PyInstaller build tools). Not on `sys.path`; no ELF needs it; no source reference. |
| `x86_64-linux-gnu/` | 4.9 MiB | **REMOVE** | Only `libQt6Pdf*.so.6.11.2`. The app never imports `QtPdf` and the bundle contains no QtPdf. |
| `plugins/` | 148 KiB | **REMOVE** | `PyQt6/libpyqt6qmlplugin.so` + `imageformats/libqpdf.so`. No QML/Pdf usage; `QT_PLUGIN_PATH` points into `_internal`. |
| `qml/` | 156 KiB | **REMOVE** | `QtQuick/Pdf` QML modules only. `QML2_IMPORT_PATH` points into `_internal`; the app is QWidget-based. |
| `sbom/` | 164 KiB | **REMOVE** (optional) | SPDX files for QtPdf/QtWebEngine/QtWebView. WebEngine is removed at build time and Pdf is unused; no runtime purpose. |
| `libQt6Pdf*.so*` (9 symlinks) | 0 | **REMOVE** | Aliases into `x86_64-linux-gnu/`. |
| `python` (symlink) | 0 | **REMOVE** | Alias to `python3.13/`. |
| `debug/` | 0 | **KEEP** | Mount point for the `…Debug` extension (`directory=lib/debug`). |

**Total removable: ≈ 48 MiB on disk** (≈ 40 MiB apparent), about 15% of the
313 MiB app tree. The single biggest item is `python3.13/` (43 MiB).

Nothing in `lib/bengal-download-manager/` can be removed without breaking the
frozen app. Note that the bundle itself still duplicates the runtime (Python,
Qt, ICU, GTK); see the architectural options in
[`FLATPAK_PYTHON_BLOAT.md`](FLATPAK_PYTHON_BLOAT.md).

---

## Caveats

* This verdict is valid **only while the Flatpak keeps shipping the PyInstaller
  bundle**. If the app switches to the standard Flatpak layout (Option C in
  the other document — running the sources against the PyQt BaseApp), then
  `python3.13/`, `plugins/`, and `qml/` become **required** again.
* Do not prune the bundle's QtQuick/Qml libraries blindly: inside `_internal`
  they are pulled in by the KDE platform theme/style plugins
  (`KDEPlasmaPlatformTheme6.so` and `breeze6.so` link `libQt6QuickControls2`),
  which are used on KDE desktops.
* `debug/` is empty but must stay; Flatpak uses it as the debug-extension mount
  point declared in the deployment metadata.
* `sbom/` only describes `qtpdf`, `qtwebengine`, and `qtwebview`. WebEngine is
  already stripped by `BASEAPP_REMOVE_WEBENGINE=1` and QtPdf is pruned above, so
  the files no longer describe anything shipped. Keep them only if a downstream
  compliance pipeline expects the base app's original SBOM.

---

## How the prune is applied

The cleanup is applied in `flatpak/bd.com.zihad.BengalDownloadManager.yaml` as
commands that run **after** the base app's cleanup script:

```yaml
cleanup-commands:
  - /app/cleanup-BaseApp.sh
  - >-
    rm -rf
    /app/lib/python3.13
    /app/lib/python
    /app/lib/x86_64-linux-gnu
    /app/lib/plugins
    /app/lib/qml
    /app/lib/sbom
  - >-
    rm -f
    /app/lib/libQt6Pdf.so
    /app/lib/libQt6Pdf.so.6
    /app/lib/libQt6Pdf.so.6.11.2
    /app/lib/libQt6PdfWidgets.so
    /app/lib/libQt6PdfWidgets.so.6
    /app/lib/libQt6PdfWidgets.so.6.11.2
    /app/lib/libQt6PdfQuick.so
    /app/lib/libQt6PdfQuick.so.6
    /app/lib/libQt6PdfQuick.so.6.11.2
  - >-
    rm -f
    /app/bin/pyinstaller
    /app/bin/pyi-archive_viewer
    /app/bin/pyi-bindepend
    /app/bin/pyi-grab_version
    /app/bin/pyi-makespec
    /app/bin/pyi-set_version
    /app/bin/setuptools-scm
    /app/bin/vcs-versioning
```

`cleanup-commands` is used instead of a declarative `cleanup:` list on purpose:
`cleanup:` patterns are only matched against files installed by manifest
modules. The `python3.13/`, QtPdf, `plugins/`, `qml/`, and `sbom/` entries come
from the PyQt BaseApp, not from a module in this manifest, so a `cleanup:` entry
would silently match nothing.

### Verification

After rebuilding:

```bash
APP=/var/lib/flatpak/app/bd.com.zihad.BengalDownloadManager/current/active/files
du -sh "$APP/lib"
ls -A "$APP/lib"
flatpak run bd.com.zihad.BengalDownloadManager
```

The remaining entries should be `bengal-download-manager/` and `debug/` only.
