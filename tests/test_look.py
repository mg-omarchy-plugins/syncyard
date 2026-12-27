import json
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

LOOK = Path(__file__).resolve().parent.parent / "look.py"
SERVER = '''
import http.server, sys, time
kind = sys.argv[1]
class Handler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path != "/v1/models" or kind == "none":
            return self.send_error(404)
        self.send_response(200); self.end_headers()
        name = b"n" * 5000 if kind == "long" else b"<b>small</b>"
        try:
            if kind == "huge":
                self.wfile.write(b" " * 3_000_000)
            while kind == "endless":
                self.wfile.write(b" "); time.sleep(.05)
            self.wfile.write(b'{"data": [{"id": "' + name + b'"}]}')
        except OSError:
            pass
    def log_message(self, *_): pass
server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
print(server.server_address[1], flush=True)
server.serve_forever()
'''


class Look(unittest.TestCase):
    NOTHING = {"program": "", "port": 0, "model": "", "gpu": None}

    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.folder / "stand-in-server").write_text(SERVER)
        self.bin = self.folder / "bin"
        self.bin.mkdir()

    def serve(self, kind="good"):
        server = subprocess.Popen([sys.executable, str(self.folder / "stand-in-server"), kind], stdout=subprocess.PIPE, text=True)
        self.addCleanup(server.stdout.close)
        self.addCleanup(server.wait)
        self.addCleanup(server.kill)
        return int(server.stdout.readline())

    def look(self, names="stand-in-server", *more):
        began = time.monotonic()
        done = subprocess.run([sys.executable, "-B", str(LOOK), names, *more], capture_output=True, text=True, env={"PATH": str(self.bin)})
        self.assertLess(time.monotonic() - began, 3)
        self.assertEqual(done.stderr, "")
        self.assertEqual(done.stdout.count("\n"), 1)
        return json.loads(done.stdout)

    def smi(self, text):
        (self.bin / "nvidia-smi").write_text(f"#!/bin/sh\n: > {self.folder}/asked\n{text}\n")
        (self.bin / "nvidia-smi").chmod(0o755)

    def test_a_server_is_found(self):
        port = self.serve()
        self.assertEqual(self.look("other, stand-in-server ,"), {"program": "stand-in-server", "port": port, "model": "<b>small</b>", "gpu": None})

    def test_only_the_names_asked_for(self):
        self.serve()
        self.assertEqual(self.look("stand-in"), self.NOTHING)
        self.assertEqual(self.look(""), self.NOTHING)

    def test_a_program_without_models_is_passed_over(self):
        self.serve("none")
        self.assertEqual(self.look(), self.NOTHING)
        port = self.serve()
        self.assertEqual(self.look()["port"], port)

    def test_a_long_name_is_cut(self):
        self.serve("long")
        self.assertEqual(self.look()["model"], "n" * 200)

    def test_an_answer_without_end_is_not_waited_for(self):
        self.serve("huge")
        self.serve("endless")
        self.assertEqual(self.look(), self.NOTHING)

    def test_the_gpu_only_when_asked(self):
        self.smi("printf '100, 24000\\n5, 1000\\n'")
        self.assertIsNone(self.look()["gpu"])
        self.assertFalse((self.folder / "asked").exists())
        self.assertEqual(self.look("x", "--gpu")["gpu"], {"used": 105, "total": 25000})

    def test_a_gpu_that_can_not_be_read(self):
        self.assertIsNone(self.look("x", "--gpu")["gpu"])
        for text in ("exit 9", "echo '[N/A], [N/A]'", "echo", "exec /usr/bin/sleep 20"):
            self.smi(text)
            self.assertIsNone(self.look("x", "--gpu")["gpu"], text)


if __name__ == "__main__":
    unittest.main()
