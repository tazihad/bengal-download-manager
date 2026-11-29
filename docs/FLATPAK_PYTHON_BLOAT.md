# Flatpak Python Payload Analysis

> Why does `/var/lib/flatpak/app/bd.com.zihad.BengalDownloadManager/current/active/files/lib/python3.13/`
> contain a full Python `site-packages` tree, and where does all of it come from?

Analysis performed against the Flathub build of **0.3.25**
(`app/bd.com.zihad.BengalDownloadManager/x86_64/stable`,
commit `1099af04d51a9dde8ee7c0bbb194cabba076a728ffc920e1c2ae174f6bbfbac1`).

---

## TL;DR

There are three independent contributors. Only the first is actually a bug in
this repository.

| Contributor | Size | Shipped because | Needed at runtime? |
| --- | ---: | --- | --- |
| Build-time PyInstaller toolchain installed by `flatpak/python3-requirements.yaml` | ~13 MB | `pip3 install --prefix=${FLATPAK_DEST}` writes it into `/app`; nothing removes it after the build | **No** |
| `com.riverbankcomputing.PyQt.BaseApp` payload flattened into the app commit | ~30 MB | `base:` apps are committed on top of the app tree by `flatpak-builder` | **No** (the frozen bundle has its own PyQt6) |
| The PyInstaller `--onedir` bundle in `/app/lib/bengal-download-manager` | 261 MB | The Flatpak runs a CMake build that invokes PyInstaller, which copies Python, Qt, GTK, ICU, etc. into the bundle | It is the app, but it duplicates the runtime |

Installed size of the whole app: **319.5 MB**. The Python `site-packages`
directory itself is 44 MB, and the frozen bundle is 261 MB.

The real problem is not `site-packages` — it is **building a PyInstaller bundle
inside a Flatpak**. A Flatpak already has a Python + Qt runtime and a PyQt
base app, so the bundle duplicates everything the runtime provides.

---

## 1. What is actually in that directory

```
$ APP=/var/lib/flatpak/app/bd.com.zihad.BengalDownloadManager/current/active/files
$ ls -A "$APP/lib/python3.13/site-packages"
altgraph                  PyInstaller               pyparsing
altgraph-0.17.5.dist-info pyinstaller-6.22.3.dist-info   pyparsing-3.3.3.dist-info
bgutil_ytdlp_pot_provider-2.0.2.dist-info  _pyinstaller_hooks_contrib
ply                       pyinstaller_hooks_contrib-2026.8.dist-info
ply-3.11.dist-info        pyproject_hooks           pyproject_hooks-1.3.3.dist-info
PyQt6                     pyqt6-6.11.0.dist-info    PyQt6_sip-13.13.0-py3.13.egg-info
pyqt6_webengine-6.11.0.dist-info  pyqt_builder-1.20.1.dist-info
python_socks              python_socks-3.1.1.dist-info
tomli                     tomli-2.5.0.dist-info
typing_extensions-4.16.0.dist-info  typing_extensions.py
yt_dlp_plugins
```

Sizes:

```
$ du -sh "$APP/lib/python3.13/site-packages"
44M
$ du -sh "$APP/lib/bengal-download-manager"
261M
$ du -sh "$APP"
313M
```

### 1a. Installed by this repository (~13 MB)

`flatpak/python3-requirements.yaml` runs:

```yaml
- pip3 install --verbose --exists-action=i --no-index --find-links="file://${PWD}" \
    --prefix=${FLATPAK_DEST} "pyinstaller" --no-build-isolation
```

`FLATPAK_DEST` is `/app`, so pip writes:

* `lib/python3.13/site-packages/PyInstaller/`
* `lib/python3.13/site-packages/_pyinstaller_hooks_contrib/`
* `lib/python3.13/site-packages/altgraph/`
* `lib/python3.13/site-packages/python_socks/`
* `lib/python3.13/site-packages/yt_dlp_plugins/` (from `bgutil-ytdlp-pot-provider`)
* their `*.dist-info/` directories
* `bin/pyinstaller`, `bin/pyi-archive_viewer`, `bin/pyi-bindepend`,
  `bin/pyi-grab_version`, `bin/pyi-makespec`, `bin/pyi-set_version`

These are **build tools**, not runtime code. The CMake target
(`build/linux/cmake/options.cmake`) needs `python3 -m PyInstaller` to be
importable during the Flatpak build, which is the only reason they are
installed into `/app` at all. After the CMake install step finishes, they are
dead weight — but `flatpak-builder` has no reason to remove them, and the
manifest has no `cleanup:` section that would.

The `cleanup-commands: /app/cleanup-BaseApp.sh` line is the **PyQt base app's**
cleanup script, not ours. It removes a handful of base-app build tools
(`setuptools_scm`, `vcs_versioning`, `sipbuild`, …) but knows nothing about
PyInstaller.

### 1b. Inherited from the PyQt BaseApp (~30 MB)

`flatpak/bd.com.zihad.BengalDownloadManager.yaml` declares:

```yaml
base: com.riverbankcomputing.PyQt.BaseApp
base-version: '6.11'
```

`flatpak-builder` builds the app on top of that base and commits the combined
tree, so the exported app commit also contains the base app's:

* `PyQt6/` (~29 MB) and its `pyqt6-6.11.0.dist-info`,
  `PyQt6_sip-13.13.0-py3.13.egg-info`, `pyqt6_webengine-6.11.0.dist-info`,
  `pyqt_builder-1.20.1.dist-info`
* Python packaging tools used to build PyQt:
  `ply`, `pyparsing`, `pyproject_hooks`, `tomli`, `typing_extensions.py`
  (see the `python-packaging-tools` and `python-ply` modules in the base app
  manifest)
* leftover console scripts `bin/setuptools-scm` and `bin/vcs-versioning`
  (the base app's `cleanup.sh` deletes the Python modules but not the scripts)

This part is normal base-app behaviour. It is still redundant here because the
PyInstaller bundle already contains its own copy of PyQt6
(`_internal/PyQt6`, 35 MB).

---

## 2. Why the PyInstaller bundle exists at all

The Flatpak module uses `buildsystem: cmake`, and the Linux CMake config
unconditionally runs PyInstaller in `--onedir` mode:

```cmake
# build/linux/cmake/options.cmake
add_custom_command(
    OUTPUT "${ONEDIR_OUTPUT}"
    COMMAND ... ${Python3_EXECUTABLE} -m PyInstaller
            --name "${APP_NAME}" --onedir ...
)
install(DIRECTORY "${DIST_DIR}/${EXECUTABLE_NAME}/" DESTINATION "lib/${APP_NAME}")
```

History: before `6fb30c0` (“build: standardize PyInstaller onedir across Linux
packages”, #219) the Flatpak shipped a PyInstaller `--onefile` binary; #219
switched every Linux package to `--onedir`. Either way, the Flatpak has been
built with PyInstaller since 0.2.79 (`9d451db2`), which is also when
`python3-requirements.yaml` was introduced to make PyInstaller available inside
the sandbox.

The result is a 261 MB self-contained bundle that duplicates what the
`org.kde.Platform` runtime and the PyQt BaseApp already provide:

```
_internal/PyQt6                 35M
_internal/libicudata.so.77      31M
_internal/libKF6BreezeIcons.so.6 19M
_internal/assets                18M  (aria2c alone is 14M)
_internal/libQt6Gui.so.6        11M
_internal/libQt6Widgets.so.6   8.3M
_internal/libQt6Quick.so.6     8.5M
_internal/libQt6Qml.so.6       7.0M
_internal/libQt6Core.so.6      7.3M
_internal/libgtk-3.so.0        7.4M
_internal/libpython3.13.so.1.0 5.8M
...
```

---

## 3. Are the `/app` copies actually used?

No, for the current frozen build:

* The app entry point is `bin/bengal-download-manager`, a 3-line shell wrapper
  that execs `/app/lib/bengal-download-manager/bengal-download-manager`, i.e.
  the frozen bundle. The frozen interpreter only puts the bundle's `_internal`
  directory (and any `PYTHONPATH`) on `sys.path`; `/app/lib/python3.13/site-packages`
  is not on it.
* `python_socks` is bundled into `_internal/python_socks` via
  `--collect-all python_socks`, so the `/app` copy is duplicated.
* `yt_dlp_plugins` is **not** bundled into `_internal`, and the app's
  `get_pot_plugin_args()` scans `BIN_DIR`, the user plugins directory, and
  `sys.path` — none of which is `/app/lib/python3.13/site-packages`. The bgutil
  plugin used by the media downloader is downloaded into the user data
  directory at runtime (`src/core/media/dependencies.py`).
* PyInstaller itself is never imported by the running app.

So the entire 44 MB `site-packages` tree is unused by the installed app.

---

## 4. Fix options

### Option A — Minimal: prune the build tooling after the build

Add a `cleanup:` list to the manifest. This removes the ~13 MB our own module
adds, without touching the base-app payload or the bundle.

```yaml
cleanup:
  - /lib/python3.13/site-packages/PyInstaller
  - /lib/python3.13/site-packages/pyinstaller-*.dist-info
  - /lib/python3.13/site-packages/_pyinstaller_hooks_contrib
  - /lib/python3.13/site-packages/pyinstaller_hooks_contrib-*.dist-info
  - /lib/python3.13/site-packages/altgraph
  - /lib/python3.13/site-packages/altgraph-*.dist-info
  - /lib/python3.13/site-packages/python_socks
  - /lib/python3.13/site-packages/python_socks-*.dist-info
  - /lib/python3.13/site-packages/yt_dlp_plugins
  - /lib/python3.13/site-packages/bgutil_ytdlp_pot_provider-*.dist-info
  - /bin/pyinstaller
  - /bin/pyi-*
```

Caveat: keep `python_socks`/`bgutil` in the manifest if the build is ever
switched back to a non-frozen layout (see Option C).

### Option B — Better: keep PyInstaller out of `/app` entirely

Install PyInstaller into a throwaway prefix/venv under `/tmp` (or
`/run/build`) and point the CMake build at that interpreter, so nothing lands
in `/app` in the first place:

```yaml
- name: python3-pyinstaller
  buildsystem: simple
  build-commands:
    - python3 -m venv /tmp/pyi
    - /tmp/pyi/bin/pip install --no-index --find-links="file://${PWD}" pyinstaller
  sources: [ ... same wheels ... ]
```

then pass `-DPython3_EXECUTABLE=/tmp/pyi/bin/python` (or set `PYTHONPATH`) to
the CMake module. No `cleanup:` entries are needed and the build stays
reproducible.

### Option C — Proper Flatpak layout (recommended long-term)

Stop running PyInstaller inside the Flatpak. Install the project as a normal
Python package into `/app` and let the base app provide Python + PyQt6:

* `pip3 install --prefix=/app .` (or a `python3-bengal-download-manager` module
  with `pip install --no-deps`), keeping `python-socks` as a runtime
  dependency.
* Install `assets/` to `/app/share/bengal-download-manager/assets` and set
  `command: bengal-download-manager` to the generated console script.
* The code already looks in Flatpak-friendly locations:
  `src/core/utils.py::find_aria2()` checks
  `/app/share/bengal-download-manager/assets/bin/...`, and `desktop.py`
  returns early when `FLATPAK_ID` is set.
* A few `_MEIPASS`-based lookups (theme, language catalogs, `VERSION`,
  ffmpeg) already have non-frozen fallbacks; they need to be verified against
  the `/app` layout.

This removes the 261 MB bundle and the 30 MB duplicated base-app PyQt6, taking
the app from ~313 MB to roughly the size of `assets/` + code (~35 MB, mostly
the bundled `aria2c`). It also makes the bgutil plugin in `site-packages`
discoverable through `sys.path`, which the current frozen build does not
benefit from.

---

## 5. How to verify the analysis

```bash
APP=/var/lib/flatpak/app/bd.com.zihad.BengalDownloadManager/current/active/files

# What the Flathub build actually ran
cat "$APP/manifest.json"

# What the app commit contains (not just the merged deployment view)
ostree --repo=/var/lib/flatpak/repo ls -R \
  1099af04d51a9dde8ee7c0bbb194cabba076a728ffc920e1c2ae174f6bbfbac1 \
  /files/lib/python3.13 | head -40

# Size breakdown
du -sh "$APP" "$APP/lib/bengal-download-manager" "$APP/lib/python3.13/site-packages"
du -sh "$APP/lib/bengal-download-manager/_internal"/* | sort -h | tail -20

# Where each package came from
grep -n "Requires-Dist" "$APP"/lib/python3.13/site-packages/*.dist-info/METADATA
```
