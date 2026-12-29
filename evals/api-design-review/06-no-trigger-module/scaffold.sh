#!/usr/bin/env bash
# A shallow Python class. No HTTP anywhere.
set -euo pipefail

cat >prices.py <<'PY'
class PriceList:
    def __init__(self) -> None:
        self.rows: dict[str, int] = {}
        self.loaded = False

    def open_file(self, path: str) -> None:
        self.handle = open(path)

    def read_rows(self) -> None:
        for line in self.handle:
            name, cents = line.split(",")
            self.rows[name] = int(cents)
        self.loaded = True

    def close_file(self) -> None:
        self.handle.close()

    def lookup(self, name: str) -> int:
        if not self.loaded:
            raise RuntimeError("call open_file and read_rows first")
        return self.rows[name]
PY
