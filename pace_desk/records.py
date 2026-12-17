"""Run versions, hashing and JSON or JSONL persistence."""
import hashlib

from pace_desk.primitives import dumps, loads


VERSION = "pace-benchmark-1"


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def read_json(path):
    return loads(path.read_text(encoding="utf-8-sig"))


def records(path):
    if not path.exists():
        return []
    return [loads(line) for line in path.read_text(encoding="utf-8-sig").splitlines()]


def write_json(path, value):
    path.write_text(dumps(value, indent=2) + "\n", encoding="utf-8")


def append(path, value):
    with path.open("a", encoding="utf-8") as file:
        file.write(dumps(value) + "\n")
