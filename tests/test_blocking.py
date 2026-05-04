import importlib.util
import sys
import types
import unittest
from pathlib import Path


def _load_pomodoro():
    sys.modules.setdefault("rumps", types.SimpleNamespace(App=object, Timer=object, clicked=lambda _: lambda fn: fn))
    sys.modules.setdefault(
        "AppKit",
        types.SimpleNamespace(
            NSAlert=object,
            NSMakeRect=lambda *args: args,
            NSMakeSize=lambda *args: args,
            NSScrollView=object,
            NSTextView=object,
        ),
    )
    module_path = Path(__file__).resolve().parents[1] / "pomodoro.py"
    spec = importlib.util.spec_from_file_location("pomodoro", module_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


class BlockingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pomodoro = _load_pomodoro()

    def test_hosts_for_block_adds_common_root_domain_aliases(self):
        self.assertEqual(
            self.pomodoro._hosts_for_block(["youtube.com"]),
            [
                "youtube.com",
                "www.youtube.com",
                "m.youtube.com",
                "mobile.youtube.com",
                "web.youtube.com",
            ],
        )

    def test_hosts_for_block_adds_bare_domain_for_www_entry(self):
        self.assertEqual(
            self.pomodoro._hosts_for_block(["www.linkedin.com"]),
            [
                "www.linkedin.com",
                "linkedin.com",
            ],
        )

    def test_site_block_script_uses_expanded_hosts_once_each(self):
        script = self.pomodoro._site_block_script(True, ["linkedin.com", "www.linkedin.com"])

        self.assertEqual(script.count("127.0.0.1 linkedin.com"), 1)
        self.assertEqual(script.count("127.0.0.1 www.linkedin.com"), 1)
        self.assertEqual(script.count("::1 linkedin.com"), 1)
        self.assertEqual(script.count("::1 www.linkedin.com"), 1)


if __name__ == "__main__":
    unittest.main()
