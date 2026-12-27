"""Finds a model server on this PC without Syncyard's backend, once: look.py NAMES [--gpu]

NAMES are the programs to look for, with commas between. Prints one line of JSON. Only reads; stops nothing.
"""
import http.client
import json
import os
import signal
import subprocess
import sys
from pathlib import Path

LARGEST = 1_000_000  # bytes of an answer
PATIENCE = 0.5  # seconds for a server to answer
MOST = 4  # servers to ask


def listening(proc: Path) -> dict[str, int]:
    """The port of each TCP socket this account listens on, by what a link in a process's fd folder calls it."""
    ports = {}
    for table in ("tcp", "tcp6"):
        try:
            lines = (proc / "net" / table).read_text().splitlines()
        except OSError:
            continue
        for line in lines:
            fields = line.split()
            try:
                if fields[3] == "0A" and int(fields[7]) == os.getuid():
                    ports[f"socket:[{fields[9]}]"] = int(fields[1].rpartition(":")[2], 16)
            except (LookupError, ValueError):
                pass
    return ports


def goes_by(process: Path) -> list[str]:
    """Its short name and the last part of its first three words: in `python -m server` the server is the third."""
    words = (process / "cmdline").read_bytes().split(b"\0")[:3]
    return [(process / "comm").read_text(errors="replace").strip(), *(os.fsdecode(word).rpartition("/")[2] for word in words)]


def servers(names: set[str], proc: Path = Path("/proc")) -> list[tuple[int, str]]:
    """Port and name of what this account runs under one of these names. What can't be read is skipped."""
    ports, found = listening(proc), set()
    for process in proc.iterdir() if names and ports else ():
        try:
            if not process.name.isdecimal() or process.stat().st_uid != os.getuid():
                continue
            name = next((n for n in goes_by(process) if n in names), None)
            links = [os.readlink(link) for link in (process / "fd").iterdir()] if name else []
        except OSError:  # it ended meanwhile, or doesn't let itself be read
            continue
        found.update((ports[link], name) for link in links if link in ports)
    return sorted(found)


def late(*_) -> None:
    raise TimeoutError


def served(port: int) -> str | None:
    """The name of the model a server there has, or None if it isn't one or takes too long."""
    signal.signal(signal.SIGALRM, late)
    connection = http.client.HTTPConnection("127.0.0.1", port, timeout=PATIENCE)
    try:
        signal.setitimer(signal.ITIMER_REAL, PATIENCE)  # also for one that answers a little at a time
        connection.request("GET", "/v1/models")
        answer = connection.getresponse().read(LARGEST)
        return str(json.loads(answer)["data"][0]["id"])[:200]
    except (OSError, http.client.HTTPException, ValueError, LookupError, TypeError, RecursionError):
        return None
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        connection.close()


def gpu() -> dict[str, int] | None:
    """MiB used and in total, over all NVIDIA cards."""
    try:
        shown = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=0.8, check=True).stdout
        cards = [[int(number) for number in line.split(",")] for line in shown.split("\n") if line.strip()]
        return {"used": sum(used for used, _ in cards), "total": sum(total for _, total in cards)} if cards else None
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def main(arguments: list[str]) -> None:
    names = {name.strip() for name in arguments[0].split(",")} - {""}
    found = {"program": "", "port": 0, "model": ""}
    for port, name in servers(names)[:MOST]:
        if (model := served(port)) is not None:
            found = {"program": name, "port": port, "model": model}
            break
    print(json.dumps(found | {"gpu": gpu() if "--gpu" in arguments[1:] else None}))


if __name__ == "__main__":
    main(sys.argv[1:])
