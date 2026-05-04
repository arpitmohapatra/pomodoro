# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

macOS menubar Pomodoro app. Python + rumps (macOS menubar framework) + PyInstaller for distribution.

## Commands

```bash
# Install deps
pip install rumps pyinstaller

# Run dev (no app bundle)
python pomodoro.py

# Build .app bundle (use --onedir, not --onefile — onefile + windowed deprecated on macOS)
pyinstaller --windowed --onedir --name "Pomodoro" --icon assets/icon.icns pomodoro.py

# Build with spec file (after first build)
pyinstaller pomodoro.spec

# Clean build artifacts
rm -rf build dist __pycache__ *.spec
```

## Architecture

Single-file app (`pomodoro.py`) using `rumps.App`:

- **App class** subclasses `rumps.App` — owns menubar icon, menu items, timer state
- **Menu items**: Start buttons (30m, 15m, 5m), Stop, separator, status display
- **Timer**: `rumps.Timer` fires every second, updates title/status, triggers macOS notification on completion
- **State**: tracks `running`, `remaining_seconds`, `active_duration` as instance vars

## Build Notes

- `rumps` requires macOS; no cross-platform support
- PyInstaller `--windowed` suppresses terminal window
- `.icns` file goes in `assets/icon.icns` — pass via `--icon` flag
- First build generates `pomodoro.spec`; edit that for subsequent tweaks (e.g. adding data files)
- Code-signing for Gatekeeper: `codesign --deep --force --verify --sign "Developer ID Application: ..." dist/Pomodoro.app`
