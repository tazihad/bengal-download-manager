<div align="center">

<img src="assets/logo.png" alt="Bengal Download Manager Logo" width="128" />

# Bengal Download Manager

### Downloads, Supercharged.

*Bengal Download Manager is a powerful and efficient download management tool designed to simplify and accelerate your downloading experience.*

<div align="center">

[![Latest Release](https://img.shields.io/github/v/release/tazihad/bengal-download-manager?style=flat-square&color=06b6d4&label=release)](https://github.com/tazihad/bengal-download-manager/releases/latest)
[![snapcraft](https://img.shields.io/snapcraft/v/bengal-download-manager/latest/stable?style=flat-square&logo=snapcraft&logoColor=white&label=snapcraft)](https://snapcraft.io/bengal-download-manager)
[![Flathub](https://img.shields.io/flathub/v/bd.com.zihad.BengalDownloadManager?style=flat-square&color=4a90e2&label=flathub)](https://flathub.org/en/apps/bd.com.zihad.BengalDownloadManager)
[![flathub downloads](https://img.shields.io/badge/dynamic/json?color=informational&label=flathub%20downloads&logo=flathub&logoColor=white&query=%24.installs_total&url=https%3A%2F%2Fflathub.org%2Fapi%2Fv2%2Fstats%2Fbd.com.zihad.BengalDownloadManager&style=flat-square)](https://klausenbusk.github.io/flathub-stats/#ref=bd.com.zihad.BengalDownloadManager&interval=infinity&downloadType=installs)
[![Downloads](https://img.shields.io/github/downloads/tazihad/bengal-download-manager/total?style=flat-square&color=22c55e)](https://github.com/tazihad/bengal-download-manager/releases)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue?style=flat-square)](LICENSE)
[![Platform: Linux](https://img.shields.io/badge/platform-Linux-8b5cf6?style=flat-square)](#build-instructions)

</div>

### Get App

<a href="https://snapcraft.io/bengal-download-manager"><img src="https://snapcraft.io/en/dark/install.svg" alt="Get it from the Snap Store" height="48" /></a>
<a href="https://flathub.org/en/apps/bd.com.zihad.BengalDownloadManager"><img src="https://flathub.org/api/badge?locale=en" alt="Get it on Flathub" height="48" /></a>
<a href="https://github.com/tazihad/bengal-download-manager/releases/latest"><img src="assets/badges/badge_appimage.svg" alt="Download AppImage" height="48" /></a>
<a href="https://zihad.com.bd/bengal-download-manager/bengal-download-manager.flatpakref"><img src="assets/badges/badge_flatpak.svg" alt="Install via Flatpak" height="48" /></a>

### Get Addon

[![Get the Firefox Add-on](https://img.shields.io/badge/Firefox-Get_the_Add--on-ff7139?style=for-the-badge&logo=firefox-browser&logoColor=white)](https://addons.mozilla.org/en-US/firefox/addon/bengal-dm-integration-module)
[![Chrome Web Store](https://img.shields.io/badge/Chrome_Store-Add_to_Chrome-4285F4?style=for-the-badge&logo=google-chrome&logoColor=white)](https://chromewebstore.google.com/detail/bengal-dm-connector/maabnenhophnabkehjgdaidaglneocbi)
[![Edge Add-ons](https://img.shields.io/badge/Edge_Add--ons-Add_to_Edge-0078D7?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU+TWljcm9zb2Z0IEVkZ2U8L3RpdGxlPjxwYXRoIGZpbGw9IiNmZmZmZmYiIGQ9Ik0yMS44NiAxNy44NnEuMTQgMCAuMjUuMTIuMS4xMy4xLjI1dC0uMTEuMzNsLS4zMi40Ni0uNDMuNTMtLjQ0LjVxLS4yMS4yNS0uMzguNDJsLS4yMi4yM3EtLjU4LjUzLTEuMzQgMS4wNC0uNzYuNTEtMS42LjkxLS44Ni40LTEuNzQuNjR0LTEuNjcuMjRxLS45IDAtMS42OS0uMjgtLjgtLjI4LTEuNDgtLjc4LS42OC0uNS0xLjIyLTEuMTctLjUzLS42Ni0uOTItMS40NC0uMzgtLjc3LS41OC0xLjYtLjItLjgzLS4yLTEuNjcgMC0xIC4zMi0xLjk2LjMzLS45Ny44Ny0xLjguMTQuOTUuNTUgMS43Ny40MS44MiAxLjAyIDEuNS42LjY4IDEuMzggMS4yMS43OC41NCAxLjY0LjkuODYuMzYgMS43Ny41Ni45Mi4yIDEuOC4yIDEuMTIgMCAyLjE4LS4yNCAxLjA2LS4yMyAyLjA2LS43MmwuMi0uMS4yLS4wNXptLTE1LjUtMS4yN3EwIDEuMS4yNyAyLjE1LjI3IDEuMDYuNzggMi4wMy41MS45NiAxLjI0IDEuNzcuNzQuODIgMS42NiAxLjQtMS40Ny0uMi0yLjgtLjc0LTEuMzMtLjU1LTIuNDgtMS4zNy0xLjE1LS44My0yLjA4LTEuOS0uOTItMS4wNy0xLjU4LTIuMzNULjM2IDE0Ljk0UTAgMTMuNTQgMCAxMi4wNnEwLS44MS4zMi0xLjQ5LjMxLS42OC44My0xLjIzLjUzLS41NSAxLjItLjk2LjY2LS40IDEuMzUtLjY2Ljc0LS4yNyAxLjUtLjM5Ljc4LS4xMiAxLjU1LS4xMi43IDAgMS40Mi4xLjcyLjEyIDEuNC4zNS42OC4yMyAxLjMyLjU3LjYzLjM1IDEuMTYuODMtLjM1IDAtLjcuMDctLjMzLjA3LS42NS4yM3YtLjAycS0uNjMuMjgtMS4yLjc0LS41Ny40Ni0xLjA1IDEuMDQtLjQ4LjU4LS44NyAxLjI2LS4zOC42Ny0uNjUgMS4zOS0uMjcuNzEtLjQyIDEuNDQtLjE1LjcyLS4xNSAxLjM4ek0xMS45Ni4wNnExLjcgMCAzLjMzLjM5IDEuNjMuMzggMy4wNyAxLjE1IDEuNDMuNzcgMi42MiAxLjkzIDEuMTggMS4xNiAxLjk4IDIuNy40OS45NC43NiAxLjk2LjI4IDEgLjI4IDIuMDggMCAuODktLjIzIDEuNy0uMjQuOC0uNjkgMS40OC0uNDUuNjgtMS4xIDEuMjItLjY0LjUzLTEuNDUuODgtLjU0LjI0LTEuMTEuMzYtLjU4LjEzLTEuMTYuMTMtLjQyIDAtLjk3LS4wMy0uNTQtLjAzLTEuMS0uMTItLjU1LS4xLTEuMDUtLjI4LS41LS4xOS0uODQtLjUtLjEyLS4wOS0uMjMtLjI0LS4xLS4xNi0uMS0uMzMgMC0uMTUuMTYtLjM1LjE2LS4yLjM1LS41LjItLjI4LjM2LS42OC4xNi0uNC4xNi0uOTUgMC0xLjA2LS40LTEuOTYtLjQtLjkxLTEuMDYtMS42NC0uNjYtLjc0LTEuNTItMS4yOC0uODYtLjU1LTEuNzktLjg5LS44NC0uMy0xLjcyLS40NC0uODctLjE0LTEuNzYtLjE0LTEuNTUgMC0zLjA2LjQ1VC45NCA3LjU1cS43MS0xLjc0IDEuODEtMy4xMyAxLjEtMS4zOCAyLjUyLTIuMzVRNi42OCAxLjEgOC4zNy41OHExLjctLjUyIDMuNTgtLjUyWiIvPjwvc3ZnPgo=&logoColor=white)](https://microsoftedge.microsoft.com/addons/detail/bengal-dm-connector/omnmodiiakocdfgeihfgcdabifjpkekk)
[![GitHub Extension Package](https://img.shields.io/badge/GitHub-Extension_Package-24292e?style=for-the-badge&logo=github&logoColor=white)](https://github.com/tazihad/bengal-download-manager/releases/latest)

</div>

<br />

<p align="center">
  <img width="100%" alt="Bengal Download Manager Poster 1 - Multi-Threaded Downloader" src="assets/posters/poster_classic_hero.jpg" />
</p>

<p align="center">
  <img width="100%" alt="Bengal Download Manager Poster 2 - Adaptive Light & Dark Themes" src="assets/posters/poster_duo.jpg" />
</p>

Bengal Download Manager is a high-performance download management tool built with PyQt6 and Aria2 to accelerate and simplify your download workflow.

## 🎬 Feature Tour & App Demo

<p align="center">
  <a href="assets/demo/bengal_demo.mp4">
    <img width="100%" alt="Bengal Download Manager Feature Walkthrough & Demo" src="assets/demo/bengal_demo_preview.gif" />
  </a>
</p>

<p align="center">
  🎥 <b><a href="assets/demo/bengal_demo.mp4">Watch Full HD 1080p Walkthrough Video (MP4)</a></b>
</p>

## Screenshots & Product Posters

### Main Application (Dark & Light Mode)

<p align="center">
  <img width="49%" alt="Bengal Download Manager Dark Mode" src="assets/screenshots/01-main-app.png" />
  <img width="49%" alt="Bengal Download Manager Light Mode" src="assets/screenshots/02-main-app-light-mode.png" />
</p>

### Media Downloader & Batch Site Grabber

<p align="center">
  <img width="49%" alt="Media and Video Stream Downloader" src="assets/screenshots/04-media-downloader.png" />
  <img width="49%" alt="Batch Site Grabber Tool" src="assets/screenshots/05-site-grabber.png" />
</p>

### Feature Branding Posters

<p align="center">
  <img width="100%" alt="Batch Site Grabber & Automation Suite" src="assets/posters/poster_power_tools.jpg" />
</p>

<p align="center">
  <img width="100%" alt="Seamless Browser & Media Downloader Ecosystem" src="assets/posters/poster_ecosystem_integration.jpg" />
</p>

<p align="center">
  <img width="100%" alt="Adaptive Desktop Themes & Modern UI Styling" src="assets/posters/poster_adaptive_themes.jpg" />
</p>

## Key Features

- ⚡ **Supercharged Speed:** Downloads files in multiple split parts simultaneously to get the absolute maximum speed from your internet connection.
- ⏯️ **Pause & Resume Anytime:** Pause downloads whenever you need, and pick up right where you left off without ever losing progress.
- 🌐 **One-Click Browser Integration:** Automatically catches download links from Firefox, Chrome, Brave, and Edge as soon as you click them.
- 🗂️ **Smart File Organization:** Keeps your downloads tidy by automatically sorting them into clear categories like *Documents*, *Videos*, *Music*, *Compressed*, and *Programs*.
- 🛡️ **Automatic Connection Recovery:** Automatically retries and resumes downloads if your Wi-Fi or internet connection temporarily drops.
- 🎛️ **Bandwidth Speed Controls:** Easily limit download speeds so your video streaming and web browsing stay smooth while downloading in the background.
- 🎨 **Clean Light & Dark Themes:** Enjoy a modern, distraction-free interface that automatically adapts to your preferred light or dark desktop mode.

## Installation

Download pre-built packages from the [Latest Release](https://github.com/tazihad/bengal-download-manager/releases/latest).

### Supported Architectures
- **`x86_64`** (64-bit Intel / AMD)
- **`aarch64` / `arm64`** (64-bit ARM)

### Available Packages

| Format | Supported Architectures | Quick Command / Link |
| :--- | :--- | :--- |
| **Debian / Ubuntu (.deb)** | `x86_64`, `aarch64` | `sudo apt install ./bengal-download-manager_*.deb` / [Download .deb](https://github.com/tazihad/bengal-download-manager/releases/latest) |
| **Fedora / RHEL (.rpm)** | `x86_64`, `aarch64` | `sudo dnf install ./bengal-download-manager-*.rpm` / [Download .rpm](https://github.com/tazihad/bengal-download-manager/releases/latest) |
| **Snap Store** | `x86_64`, `arm64` | `sudo snap install bengal-download-manager` / [Snapcraft](https://snapcraft.io/bengal-download-manager) |
| **Flathub** | `x86_64`, `aarch64` | `flatpak install flathub bd.com.zihad.BengalDownloadManager` / [Flathub](https://flathub.org/en/apps/bd.com.zihad.BengalDownloadManager) |
| **Flatpak (Repository)** | `x86_64`, `aarch64` | `flatpak install https://zihad.com.bd/bengal-download-manager/bengal-download-manager.flatpakref` |
| **AppImage** | `x86_64`, `aarch64` | [Download AppImage](https://github.com/tazihad/bengal-download-manager/releases/latest) |
| **Standalone Binary** | `x86_64`, `aarch64` | [Download Binary Executable](https://github.com/tazihad/bengal-download-manager/releases/latest) |

#### Flatpak Quick Start (Online Repository & Auto-Updates)
```bash
# Install from Flathub
flatpak install flathub bd.com.zihad.BengalDownloadManager

# 1-Click / One-Command Install via Flatpakref (Git Source)
flatpak install --user https://zihad.com.bd/bengal-download-manager/bengal-download-manager.flatpakref

# Or Add Flathub-Standard Remote Repository (Git Source)
flatpak remote-add --user --if-not-exists tazihad https://zihad.com.bd/bengal-download-manager/tazihad.flatpakrepo
flatpak install --user tazihad bd.com.zihad.BengalDownloadManager
```

#### AppImage Quick Start
```bash
chmod +x bengal-download-manager-*-x86_64.AppImage
./bengal-download-manager-*-x86_64.AppImage
```

---

## Browser Extensions

Integrate Bengal Download Manager with your browser for automatic download interception:

- **Firefox Add-ons Store:**  
  [![Get the Firefox Add-on](https://img.shields.io/badge/Firefox-Get_the_Add--on-ff7139?style=for-the-badge&logo=firefox-browser&logoColor=white)](https://addons.mozilla.org/en-US/firefox/addon/bengal-dm-integration-module)

- **Google Chrome:**  
  [![Chrome Web Store](https://img.shields.io/badge/Chrome_Store-Add_to_Chrome-4285F4?style=for-the-badge&logo=google-chrome&logoColor=white)](https://chromewebstore.google.com/detail/bengal-dm-connector/maabnenhophnabkehjgdaidaglneocbi)

- **Microsoft Edge Add-ons:**  
  [![Edge Add-ons](https://img.shields.io/badge/Edge_Add--ons-Add_to_Edge-0078D7?style=for-the-badge&logo=data:image/svg+xml;base64,PHN2ZyByb2xlPSJpbWciIHZpZXdCb3g9IjAgMCAyNCAyNCIgeG1sbnM9Imh0dHA6Ly93d3cudzMub3JnLzIwMDAvc3ZnIj48dGl0bGU+TWljcm9zb2Z0IEVkZ2U8L3RpdGxlPjxwYXRoIGZpbGw9IiNmZmZmZmYiIGQ9Ik0yMS44NiAxNy44NnEuMTQgMCAuMjUuMTIuMS4xMy4xLjI1dC0uMTEuMzNsLS4zMi40Ni0uNDMuNTMtLjQ0LjVxLS4yMS4yNS0uMzguNDJsLS4yMi4yM3EtLjU4LjUzLTEuMzQgMS4wNC0uNzYuNTEtMS42LjkxLS44Ni40LTEuNzQuNjR0LTEuNjcuMjRxLS45IDAtMS42OS0uMjgtLjgtLjI4LTEuNDgtLjc4LS42OC0uNS0xLjIyLTEuMTctLjUzLS42Ni0uOTItMS40NC0uMzgtLjc3LS41OC0xLjYtLjItLjgzLS4yLTEuNjcgMC0xIC4zMi0xLjk2LjMzLS45Ny44Ny0xLjguMTQuOTUuNTUgMS43Ny40MS44MiAxLjAyIDEuNS42LjY4IDEuMzggMS4yMS43OC41NCAxLjY0LjkuODYuMzYgMS43Ny41Ni45Mi4yIDEuOC4yIDEuMTIgMCAyLjE4LS4yNCAxLjA2LS4yMyAyLjA2LS43MmwuMi0uMS4yLS4wNXptLTE1LjUtMS4yN3EwIDEuMS4yNyAyLjE1LjI3IDEuMDYuNzggMi4wMy41MS45NiAxLjI0IDEuNzcuNzQuODIgMS42NiAxLjQtMS40Ny0uMi0yLjgtLjc0LTEuMzMtLjU1LTIuNDgtMS4zNy0xLjE1LS44My0yLjA4LTEuOS0uOTItMS4wNy0xLjU4LTIuMzNULjM2IDE0Ljk0UTAgMTMuNTQgMCAxMi4wNnEwLS44MS4zMi0xLjQ5LjMxLS42OC44My0xLjIzLjUzLS41NSAxLjItLjk2LjY2LS40IDEuMzUtLjY2Ljc0LS4yNyAxLjUtLjM5Ljc4LS4xMiAxLjU1LS4xMi43IDAgMS40Mi4xLjcyLjEyIDEuNC4zNS42OC4yMyAxLjMyLjU3LjYzLjM1IDEuMTYuODMtLjM1IDAtLjcuMDctLjMzLjA3LS42NS4yM3YtLjAycS0uNjMuMjgtMS4yLjc0LS41Ny40Ni0xLjA1IDEuMDQtLjQ4LjU4LS44NyAxLjI2LS4zOC42Ny0uNjUgMS4zOS0uMjcuNzEtLjQyIDEuNDQtLjE1LjcyLS4xNSAxLjM4ek0xMS45Ni4wNnExLjcgMCAzLjMzLjM5IDEuNjMuMzggMy4wNyAxLjE1IDEuNDMuNzcgMi42MiAxLjkzIDEuMTggMS4xNiAxLjk4IDIuNy40OS45NC43NiAxLjk2LjI4IDEgLjI4IDIuMDggMCAuODktLjIzIDEuNy0uMjQuOC0uNjkgMS40OC0uNDUuNjgtMS4xIDEuMjItLjY0LjUzLTEuNDUuODgtLjU0LjI0LTEuMTEuMzYtLjU4LjEzLTEuMTYuMTMtLjQyIDAtLjk3LS4wMy0uNTQtLjAzLTEuMS0uMTItLjU1LS4xLTEuMDUtLjI4LS41LS4xOS0uODQtLjUtLjEyLS4wOS0uMjMtLjI0LS4xLS4xNi0uMS0uMzMgMC0uMTUuMTYtLjM1LjE2LS4yLjM1LS41LjItLjI4LjM2LS42OC4xNi0uNC4xNi0uOTUgMC0xLjA2LS40LTEuOTYtLjQtLjkxLTEuMDYtMS42NC0uNjYtLjc0LTEuNTItMS4yOC0uODYtLjU1LTEuNzktLjg5LS44NC0uMy0xLjcyLS40NC0uODctLjE0LTEuNzYtLjE0LTEuNTUgMC0zLjA2LjQ1VC45NCA3LjU1cS43MS0xLjc0IDEuODEtMy4xMyAxLjEtMS4zOCAyLjUyLTIuMzVRNi42OCAxLjEgOC4zNy41OHExLjctLjUyIDMuNTgtLjUyWiIvPjwvc3ZnPgo=&logoColor=white)](https://microsoftedge.microsoft.com/addons/detail/bengal-dm-connector/omnmodiiakocdfgeihfgcdabifjpkekk)

- **GitHub Release (Offline Zip):**  
  [![GitHub Extension Package](https://img.shields.io/badge/GitHub-Extension_Package-24292e?style=for-the-badge&logo=github&logoColor=white)](https://github.com/tazihad/bengal-download-manager/releases/latest)

---

## Build Instructions

### 1. Python Development Mode

Run directly from source (see [DEPENDENCIES.md](DEPENDENCIES.md) for requirements):

```bash
git clone https://github.com/tazihad/bengal-download-manager.git
cd bengal-download-manager
pip install -e .
python3 src/main.py
```

#### Command-Line Options & Debug Flags

| Option / Flag | Environment Variable | Description |
| :--- | :--- | :--- |
| *(default)* | *(none)* | Standard mode with clean `INFO`-level logging. |
| `--debug` | `DEBUG=1` or `BENGAL_DEBUG=1` | Enables detailed `DEBUG` logging with timestamps, source file/line context, and clean throttled IPC heartbeat summaries. |
| `--verbose` | `VERBOSE=1` or `BENGAL_VERBOSE=1` | Enables full, unrestricted diagnostic logging including every raw IPC extension ping and HTTP request/response line. |
| `--debug --verbose` | `DEBUG=1 VERBOSE=1` | Complete unrestricted verbose debug output for comprehensive troubleshooting. |

### 2. Standalone Onedir Build (CMake)

Build a self-contained application bundle using **CMake** and **PyInstaller**:

```bash
# Ensure dependencies and PyInstaller are installed
pip install -e ".[dev]"

# Configure CMake build tree
cmake -B build -S .

# Build the onedir bundle
cmake --build build
```

The resulting bundle will be generated at:
```bash
./build/dist/bengal-download-manager/
```

Run it with:
```bash
./build/dist/bengal-download-manager/bengal-download-manager
```

Native `.deb`/`.rpm` packages and a portable `.tar.xz` can be built from the same bundle with `bash scripts/build_deb_rpm.sh` and `bash scripts/build_tarball.sh`.

### 3. Flatpak Package Build

Build and test the Flatpak package locally using the Flatpak manifest:

```bash
bash scripts/build_flatpak.sh
```

### 4. Browser Extension Packaging

Package the Manifest V3 browser extension zip for Firefox Add-ons (AMO) or Chrome Web Store:

```bash
python3 scripts/pack_extension.py
```

See [extension/README.md](extension/README.md) for step-by-step build instructions, environment requirements, and reviewer documentation.
