# Pomodoro

A small macOS menu bar Pomodoro app built with Python, `rumps`, and PyInstaller.

The app provides 30, 15, and 5 minute focus sessions. While a session is running, configured distracting websites are blocked by temporarily adding entries to `/etc/hosts`; the entries are removed when the session stops or completes.

## Requirements

- macOS
- Python 3.10 or newer
- `rumps`
- `pyinstaller`

Install the Python dependencies:

```bash
python3 -m pip install rumps pyinstaller
```

## Run in Development

From the repository root:

```bash
python3 pomodoro.py
```

The app appears in the macOS menu bar. Choose a session length from the menu to start a timer.

When a session starts or stops, macOS asks for administrator permission so the app can update `/etc/hosts`.

## Configure Blocked Sites

Open **Blocked Sites...** from the menu bar app and enter one hostname or URL per line, for example:

```text
youtube.com
linkedin.com
facebook.com
```

Settings are stored at:

```text
~/Library/Application Support/Pomodoro/blocked_hosts.json
```

Root domains such as `youtube.com` are expanded at block time to include common browser host variants such as `www.youtube.com`, `m.youtube.com`, `mobile.youtube.com`, and `web.youtube.com`.

## Run Tests

The tests use only the Python standard library:

```bash
python3 -m unittest tests/test_blocking.py
```

You can also run a syntax check:

```bash
python3 -m py_compile pomodoro.py tests/test_blocking.py
```

## Build the macOS App

Use the included build script:

```bash
./build.sh
```

The script stops any running Pomodoro app, removes previous PyInstaller output, and builds:

```text
dist/Pomodoro.app
```

Launch the built app with:

```bash
open dist/Pomodoro.app
```

## Project Files

- `pomodoro.py`: application code
- `Pomodoro.spec`: PyInstaller bundle configuration
- `build.sh`: clean build script
- `Cute-Clock.icns`: app icon
- `tests/test_blocking.py`: regression tests for website blocking host expansion
