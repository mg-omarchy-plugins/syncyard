import json
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
QML = (ROOT / "BarWidget.qml").read_text()
TEXT = json.loads((ROOT / "i18n/en.json").read_text())
MANIFEST = json.loads((ROOT / "manifest.json").read_text())


class Plugin(unittest.TestCase):
    def test_every_text_is_there_and_used(self):
        used = set(re.findall(r'strings\.tn?\("([\w.]+)"', QML)) | {k for k in TEXT if k in (ROOT / "open").read_text()}
        begun = tuple(re.findall(r'strings\.t\("([\w.]+\.)" \+', QML))
        self.assertEqual({k for k in used if not k.endswith(".")} - TEXT.keys(), set())
        self.assertEqual({k for k in TEXT if k not in used and not k.startswith(begun) and not k.endswith(".body")}, set())

    def test_every_state_and_button_has_its_words(self):
        for key in ("state.loading", "state.running", "state.failed", "state.outside", "tip.loading", "tip.running", "tip.failed", "tip.outside",
                    "button.unload", "button.dismiss", "button.open", "elapsed.seconds", "elapsed.minutes", "elapsed.hours", "elapsed.days"):
            self.assertIn(key, TEXT)
            if key.startswith("tip."):  # filling in a name that isn't asked for writes a warning to the shell's log
                self.assertIn("%1", TEXT[key])
        self.assertRegex(QML, r'tooltipText: root\.idle \? strings\.t\("none"\)')

    def test_text_is_never_read_as_markup(self):
        blocks = re.findall(r"\bText \{\n((?:(?!\n\s*\}).)*)", QML, re.S)
        self.assertGreater(len(blocks), 1)
        for block in blocks:
            self.assertIn("textFormat: Text.PlainText", block)

    def test_a_long_number_is_written_in_groups(self):  # as Syncyard's page does; Omarchy's formatNumber doesn't
        self.assertIn('strings.t("value.context").arg(root.grouped(root.view.context))', QML)
        self.assertRegex(QML, r"function grouped\(value\) \{\s+return Number\(value\)\.toLocaleString\(Qt\.locale\(Commons\.I18n\.formatLocale\), \"f\", 0\)")

    def test_the_settings_are_the_ones_it_reads(self):
        schema = {field["key"]: field["defaultValue"] for field in MANIFEST["barWidget"]["schema"]}
        self.assertEqual(dict(re.findall(r'setting\("(\w+)", "([^"]*)"\)', QML)), schema)

    def test_durations_follow_the_switch_for_animations(self):
        self.assertNotRegex(QML, r"\bduration: \d")
        self.assertEqual(MANIFEST["id"], "mg.syncyard")


if __name__ == "__main__":
    unittest.main()
