import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from urllib.parse import urlparse

import rumps
from AppKit import (
    NSAlert,
    NSMakeRect,
    NSMakeSize,
    NSScrollView,
    NSTextView,
)

DURATIONS = {
    "Start 30 min": 30 * 60,
    "Start 15 min": 15 * 60,
    "Start  5 min":  5 * 60,
}

RUNNING_FLASH = ("🔴", "🟠", "🟡", "🟢", "🔵")
IDLE_TITLE = "Pomodoro"
DEFAULT_BLOCKED_HOSTS = (
    "facebook.com",
    "www.facebook.com",
    "m.facebook.com",
    "web.facebook.com",
)
BLOCK_MARKER_START = "# Pomodoro session block start"
BLOCK_MARKER_END = "# Pomodoro session block end"


def resource_path(filename):
    candidates = [
        os.path.join(os.path.dirname(os.path.abspath(__file__)), filename),
        os.path.join(getattr(sys, "_MEIPASS", ""), filename),
        os.path.join(os.path.dirname(sys.executable), "..", "Resources", filename),
    ]
    for candidate in candidates:
        if candidate and os.path.exists(candidate):
            return candidate
    return filename


def settings_path():
    base_dir = os.path.join(os.path.expanduser("~"), "Library", "Application Support", "Pomodoro")
    return os.path.join(base_dir, "blocked_hosts.json")


def _load_blocked_hosts():
    path = settings_path()
    try:
        with open(path, "r", encoding="utf-8") as settings_file:
            data = json.load(settings_file)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        return list(DEFAULT_BLOCKED_HOSTS)

    hosts = data.get("blocked_hosts", []) if isinstance(data, dict) else data
    if not isinstance(hosts, list):
        return list(DEFAULT_BLOCKED_HOSTS)
    return _normalize_hosts("\n".join(str(host) for host in hosts))


def _save_blocked_hosts(hosts):
    path = settings_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as settings_file:
        json.dump({"blocked_hosts": hosts}, settings_file, indent=2)
        settings_file.write("\n")


def _normalize_hosts(text):
    hosts = []
    seen = set()
    for value in re.split(r"[\s,]+", text):
        host = _normalize_host(value)
        if host and host not in seen:
            hosts.append(host)
            seen.add(host)
    return hosts


def _normalize_host(value):
    value = value.strip().lower()
    if not value or value.startswith("#"):
        return ""
    if "://" not in value:
        value = "//" + value

    parsed = urlparse(value)
    host = parsed.hostname or ""
    host = host.strip(".")
    if not host or "*" in host:
        return ""
    if not re.fullmatch(r"[a-z0-9.-]+", host):
        return ""
    if "." not in host or ".." in host:
        return ""
    return host


def _host_block_aliases(host):
    aliases = [host]
    if host.startswith("www."):
        aliases.append(host[4:])
    elif host.count(".") == 1:
        aliases.extend(
            [
                f"www.{host}",
                f"m.{host}",
                f"mobile.{host}",
                f"web.{host}",
            ]
        )
    return aliases


def _hosts_for_block(hosts):
    block_hosts = []
    seen = set()
    for host in hosts:
        for alias in _host_block_aliases(host):
            if alias not in seen:
                block_hosts.append(alias)
                seen.add(alias)
    return block_hosts


def _applescript_string(value):
    return value.replace("\\", "\\\\").replace('"', '\\"')


def _run_as_admin(shell_script):
    script_path = None
    try:
        with tempfile.NamedTemporaryFile(
            "w", prefix="pomodoro-block-", suffix=".sh", delete=False
        ) as script_file:
            script_path = script_file.name
            script_file.write(shell_script)
        os.chmod(script_path, 0o700)

        shell_command = f"/bin/sh {shlex.quote(script_path)}"
        command = (
            f'do shell script "{_applescript_string(shell_command)}" '
            "with administrator privileges"
        )
        return subprocess.run(
            ["osascript", "-e", command],
            check=False,
            capture_output=True,
            text=True,
        )
    finally:
        if script_path:
            try:
                os.unlink(script_path)
            except OSError:
                pass


def _flush_dns_script():
    return "\n".join(
        [
            "if command -v dscacheutil >/dev/null 2>&1; then dscacheutil -flushcache; fi",
            "killall -HUP mDNSResponder >/dev/null 2>&1 || true",
        ]
    )


def _site_block_script(block, hosts):
    block_hosts = _hosts_for_block(hosts)
    hosts_block = "\n".join(
        [BLOCK_MARKER_START]
        + [f"127.0.0.1 {host}" for host in block_hosts]
        + [f"::1 {host}" for host in block_hosts]
        + [BLOCK_MARKER_END]
    )
    hosts_block = shlex.quote(hosts_block)

    lines = [
        "set -e",
        "hosts_file=/etc/hosts",
        "tmp_file=$(mktemp)",
        (
            f"awk -v start={shlex.quote(BLOCK_MARKER_START)} "
            f"-v end={shlex.quote(BLOCK_MARKER_END)} "
            "'$0 == start { skip=1; next } "
            "$0 == end { skip=0; next } "
            "!skip { print }' \"$hosts_file\" > \"$tmp_file\""
        ),
    ]

    if block:
        lines.extend(
            [
                "printf '\\n%s\\n' " + hosts_block + " >> \"$tmp_file\"",
            ]
        )

    lines.extend(
        [
            "cat \"$tmp_file\" > \"$hosts_file\"",
            "rm -f \"$tmp_file\"",
            _flush_dns_script(),
        ]
    )
    return "\n".join(lines)


def _run_blocked_sites_dialog(hosts):
    """NSAlert + NSTextView so Enter inserts newline instead of submitting."""
    text_view = NSTextView.alloc().initWithFrame_(NSMakeRect(0, 0, 420, 200))
    text_view.setVerticallyResizable_(True)
    text_view.setHorizontallyResizable_(False)
    text_view.setMaxSize_(NSMakeSize(420, float("inf")))
    text_view.textContainer().setWidthTracksTextView_(True)
    text_view.setString_("\n".join(hosts))

    scroll = NSScrollView.alloc().initWithFrame_(NSMakeRect(0, 0, 420, 200))
    scroll.setBorderType_(2)  # NSBezelBorder
    scroll.setHasVerticalScroller_(True)
    scroll.setDocumentView_(text_view)

    alert = NSAlert.alloc().init()
    alert.setMessageText_("Blocked Sites")
    alert.setInformativeText_(
        "Enter one hostname or URL per line. "
        "These sites are blocked while a session is running."
    )
    alert.addButtonWithTitle_("Save")
    alert.addButtonWithTitle_("Cancel")
    alert.setAccessoryView_(scroll)
    alert.window().setInitialFirstResponder_(text_view)

    response = alert.runModal()
    clicked = response == 1000  # NSAlertFirstButtonReturn
    return clicked, str(text_view.string()) if clicked else ""


class PomodoroApp(rumps.App):
    def __init__(self):
        super().__init__(IDLE_TITLE, icon=resource_path("Cute-Clock.icns"), quit_button=None)
        self.title = IDLE_TITLE
        self.menu = list(DURATIONS.keys()) + [None, "Blocked Sites...", "Stop", None, "Quit"]
        self._timer = rumps.Timer(self._tick, 1)
        self._remaining = 0
        self._running = False
        self._label = ""
        self._flash_index = 0
        self._block_active = False
        self._blocked_hosts = _load_blocked_hosts()

    def _start(self, seconds, label):
        if not self._enable_site_block():
            return
        self._timer.stop()
        self._remaining = seconds
        self._label = label
        self._running = True
        self._flash_index = 0
        self.title = self._fmt()
        rumps.notification("Pomodoro", "Session started", label)
        self._timer.start()

    def _tick(self, _):
        if self._remaining <= 0:
            self._stop(notify=False)
            rumps.notification("Pomodoro", "Session complete!", self._label)
            return
        self._remaining -= 1
        self.title = self._fmt()

    def _stop(self, notify=True):
        was_running = self._running
        remaining = self._time_left()
        self._running = False
        self._timer.stop()
        self._disable_site_block()
        self.title = IDLE_TITLE
        if notify and was_running:
            rumps.notification("Pomodoro", "Session stopped", f"{remaining} remaining")

    def _enable_site_block(self):
        if not self._blocked_hosts:
            self._disable_site_block()
            return True

        result = _run_as_admin(_site_block_script(block=True, hosts=self._blocked_hosts))
        if result.returncode == 0:
            self._block_active = True
            return True

        message = result.stderr.strip() or "Could not update /etc/hosts."
        rumps.notification("Pomodoro", "Session not started", f"Site block failed: {message}")
        self._block_active = False
        return False

    def _disable_site_block(self):
        if not self._block_active:
            return

        result = _run_as_admin(_site_block_script(block=False, hosts=[]))
        if result.returncode == 0:
            self._block_active = False
            return

        message = result.stderr.strip() or "Could not update /etc/hosts."
        rumps.notification("Pomodoro", "Site block still active", message)

    @rumps.clicked("Blocked Sites...")
    def blocked_sites(self, _):
        clicked, text = _run_blocked_sites_dialog(self._blocked_hosts)
        if not clicked:
            return

        hosts = _normalize_hosts(text)
        self._blocked_hosts = hosts
        try:
            _save_blocked_hosts(hosts)
        except OSError as error:
            rumps.notification("Pomodoro", "Blocked sites not saved", str(error))
            return

        if self._running:
            self._enable_site_block()

        count = len(hosts)
        summary = f"{count} site{'s' if count != 1 else ''} configured"
        rumps.notification("Pomodoro", "Blocked sites saved", summary)

    def _time_left(self):
        m, s = divmod(self._remaining, 60)
        return f"{m:02d}:{s:02d}"

    def _fmt(self):
        time_left = self._time_left()
        if not self._running:
            return time_left

        flash = RUNNING_FLASH[self._flash_index % len(RUNNING_FLASH)]
        self._flash_index += 1
        return f"{flash} {time_left}"

    @rumps.clicked("Start 30 min")
    def start_30(self, _):
        self._start(DURATIONS["Start 30 min"], "30-minute session")

    @rumps.clicked("Start 15 min")
    def start_15(self, _):
        self._start(DURATIONS["Start 15 min"], "15-minute session")

    @rumps.clicked("Start  5 min")
    def start_5(self, _):
        self._start(DURATIONS["Start  5 min"], "5-minute session")

    @rumps.clicked("Stop")
    def stop(self, _):
        self._stop()

    @rumps.clicked("Quit")
    def quit(self, _):
        self._stop()
        rumps.quit_application()


if __name__ == "__main__":
    PomodoroApp().run()
