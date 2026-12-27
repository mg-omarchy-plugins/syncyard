import json
import os
import subprocess
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEXT = json.loads((ROOT / "i18n/en.json").read_text())
ADDRESS = "http://127.0.0.1:9930"
STAND_IN = """#!/bin/bash
printf '%s' "${0##*/}" >> "$LOG"; printf ' [%s]' "$@" >> "$LOG"; echo >> "$LOG"
"""


class Scripts(unittest.TestCase):
    def setUp(self):
        self.home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.bin, self.log = self.home / "bin", self.home / "log"
        self.bin.mkdir()
        self.log.touch()
        self.put("curl", '[[ -e $HOME/answers ]]')
        self.put("systemctl", 'case $2 in cat) [[ -e $HOME/service ]] ;; start) [[ -e $HOME/broken ]] || touch "$HOME/answers" ;; esac')
        self.windows()
        for name in ("omarchy-launch-webapp", "omarchy-notification-send", "omarchy-webapp-install", "omarchy-webapp-remove", "sleep"):
            self.put(name)
        self.put("omarchy-webapp-window-class", "echo chrome-127.0.0.1__-Default")

    def put(self, name, does=""):
        (self.bin / name).write_text(STAND_IN + does + "\n")
        (self.bin / name).chmod(0o755)

    def windows(self, *windows):
        shown = [{"address": f"0x{i + 1:x}", "class": c, "title": t} for i, (c, t) in enumerate(windows)]
        (self.home / "windows.json").write_text(json.dumps(shown))
        self.put("hyprctl", '[[ $1 == clients ]] && cat "$HOME/windows.json"; true')

    def have(self, *names):
        for name in names:
            (self.home / name).touch()

    def settings(self, **entry):
        file = self.home / ".config/omarchy/shell.json"
        file.parent.mkdir(parents=True)
        file.write_text(json.dumps({"bar": {"layout": {"tray": [{"id": "other", "address": "http://127.0.0.1:1"}, {"id": "mg.syncyard"} | entry]}}}))

    def run_it(self, script, *words):
        done = subprocess.run([str(ROOT / script), *words], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=20,
                              env={"HOME": str(self.home), "PATH": f"{self.bin}:/usr/bin", "LOG": str(self.log)})
        self.did = [line for line in self.log.read_text().splitlines() if not line.startswith(("sleep", "omarchy-webapp-window-class"))]
        return done

    def ran(self, program):
        return [line for line in self.did if line.split(" ")[0] == program]

    # ---- open

    def test_a_backend_that_answers_is_opened(self):
        self.have("answers")
        self.assertEqual(self.run_it("open").returncode, 0)
        self.assertEqual(self.ran("systemctl"), [])
        self.assertEqual(self.ran("omarchy-launch-webapp"), [f"omarchy-launch-webapp [{ADDRESS}/]"])

    def test_the_service_is_started_first(self):
        self.have("service")
        self.assertEqual(self.run_it("open").returncode, 0)
        self.assertIn("systemctl [--user] [start] [syncyard.service]", self.did)
        self.assertEqual(self.did[-1], f"omarchy-launch-webapp [{ADDRESS}/]")

    def test_a_service_that_stays_silent_is_told(self):
        self.have("service", "broken")
        self.assertNotEqual(self.run_it("open").returncode, 0)
        self.assertIn(f"[{TEXT['note.silent']}]", self.ran("omarchy-notification-send")[0])
        self.assertEqual(self.ran("omarchy-launch-webapp"), [])

    def test_not_installed_is_told(self):
        self.assertNotEqual(self.run_it("open").returncode, 0)
        told = self.ran("omarchy-notification-send")[0]
        self.assertIn(f"[{TEXT['note.missing']}]", told)
        self.assertIn("setup install", told)
        self.assertEqual(self.ran("omarchy-launch-webapp"), [])

    def test_the_app_is_focused_when_it_is_open(self):
        self.have("answers")
        self.windows(("google-chrome", "Syncyard"), ("chrome-127.0.0.1__-Default", "Other"), ("chrome-127.0.0.1__-Default", "Syncyard"))
        self.assertEqual(self.run_it("open").returncode, 0)
        self.assertIn("address:0x3", self.did[-1])
        self.assertEqual(self.ran("omarchy-launch-webapp"), [])

    def test_other_windows_about_syncyard_are_left_alone(self):
        self.have("answers")
        self.windows(("google-chrome", "Syncyard - Google Chrome"), ("editor", "syncyard - Editor"), ("terminal", "Syncyard"),
                     ("chrome-127.0.0.1__monitor-Default", "Syncyard"))
        self.run_it("open")
        self.assertEqual(self.did[-1], f"omarchy-launch-webapp [{ADDRESS}/]")

    def test_the_address_is_the_widget_s(self):
        self.have("answers")
        self.settings(address="http://localhost:8123/")
        self.run_it("open")
        self.assertEqual(self.did[-1], "omarchy-launch-webapp [http://localhost:8123/]")

    def test_an_odd_address_is_not_opened(self):
        self.have("answers")
        for i, odd in enumerate(("https://evil.example", "http://127.0.0.1:99999", "http://127.0.0.1:1@evil.example", 7, "$(touch x)")):
            with self.subTest(odd):
                (self.home / ".config/omarchy/shell.json").unlink(missing_ok=True)
                if (self.home / ".config/omarchy").exists():
                    (self.home / ".config/omarchy").rmdir()
                    (self.home / ".config").rmdir()
                self.settings(address=odd)
                self.run_it("open")
                self.assertEqual(self.did[-1], f"omarchy-launch-webapp [{ADDRESS}/]")

    # ---- setup

    ENTRY = f"omarchy-webapp-install [Syncyard] [{ADDRESS}/] [{ROOT}/icon.png] [\"{ROOT}/open\"]"

    def test_install_only_adds_the_entry_when_syncyard_is_there(self):
        self.have("service")
        for name in ("syncyard", "uv", "gum"):
            self.put(name)
        self.assertEqual(self.run_it("setup", "install").returncode, 0)
        self.assertEqual([line for line in self.did if not line.startswith("systemctl")], [self.ENTRY])

    def test_install_asks_before_it_installs_syncyard(self):
        self.put("gum", "false")
        self.put("uv")
        self.assertNotEqual(self.run_it("setup", "install").returncode, 0)
        self.assertEqual(self.ran("uv") + self.ran("omarchy-webapp-install"), [])

    def test_install_can_bring_syncyard(self):
        self.put("gum")
        self.put("uv", f'cp "$HOME/bin/sleep" "$HOME/bin/syncyard"')
        self.assertEqual(self.run_it("setup", "install").returncode, 0)
        done = [line for line in self.did if not line.startswith(("systemctl", "gum"))]
        self.assertEqual(done, ["uv [tool] [install] [git+https://github.com/mamounalghaslan/syncyard]", "syncyard [install]", self.ENTRY])

    def test_install_stops_when_something_goes_wrong(self):
        self.put("gum")
        self.put("uv", "exit 1")
        self.assertNotEqual(self.run_it("setup", "install").returncode, 0)
        self.assertEqual(self.ran("omarchy-webapp-install"), [])

    def test_remove_leaves_the_backend(self):
        for name in ("syncyard", "uv"):
            self.put(name)
        self.assertEqual(self.run_it("setup", "remove").returncode, 0)
        self.assertEqual(self.did, ["omarchy-webapp-remove [Syncyard]"])

    def test_anything_else_explains_itself(self):
        done = self.run_it("setup")
        self.assertEqual((done.returncode, self.did), (2, []))
        self.assertIn("setup install|remove", done.stderr)


if __name__ == "__main__":
    unittest.main()
