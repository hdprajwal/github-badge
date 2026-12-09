#!/usr/bin/env python3
"""Serve today's Claude Code token count to the Tokki badge app.

Claude Code logs every API response, with its token usage, in
~/.claude/projects/**/*.jsonl. This adds those up per local day and serves
them as JSON on the local network, so the badge can poll it over Wi-Fi:

    GET /tokki.json
    {"date": "2026-12-09", "tokens_today": 1234567,
     "days": [["2026-12-03", 0], ..., ["2026-12-09", 1234567]],
     "updated": 1765300000}

A "token" here is input + cache writes + output. Cache reads are left out:
they repeat the whole conversation on every turn and would swamp the rest.
Only Claude Code usage on this machine is counted.

Usage: python3 tools/tokki_feeder.py [--port 8765] [--print]
"""

import argparse
import datetime as dt
import glob
import json
import os
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PROJECTS = os.path.expanduser("~/.claude/projects")
HISTORY_DAYS = 7


class Ledger:
    """Token counts per message, read incrementally from the log files."""

    def __init__(self):
        self.files = {}      # path -> bytes already read
        self.messages = {}   # message id -> (local date, tokens)
        self.lock = threading.Lock()

    def refresh(self):
        with self.lock:
            for path in glob.glob(os.path.join(PROJECTS, "**", "*.jsonl"), recursive=True):
                try:
                    size = os.path.getsize(path)
                except OSError:
                    continue
                done = self.files.get(path, 0)
                if size < done:          # rewritten: read it again
                    done = 0
                if size == done:
                    continue
                self.files[path] = done + self._read(path, done)

    def _read(self, path, start):
        """Read whole lines from `start`; return how many bytes were used."""
        used = 0
        with open(path, "rb") as handle:
            handle.seek(start)
            for raw in handle:
                if not raw.endswith(b"\n"):
                    break                # a line still being written
                used += len(raw)
                if b'"usage"' not in raw:
                    continue
                try:
                    entry = json.loads(raw)
                    message = entry["message"]
                    usage = message["usage"]
                    key = message.get("id") or entry.get("requestId") or entry["uuid"]
                    when = dt.datetime.fromisoformat(entry["timestamp"].replace("Z", "+00:00"))
                except (ValueError, KeyError, TypeError, AttributeError):
                    continue
                tokens = (int(usage.get("input_tokens") or 0)
                          + int(usage.get("cache_creation_input_tokens") or 0)
                          + int(usage.get("output_tokens") or 0))
                # a message logged in several parts repeats its usage: keep the largest
                day = when.astimezone().date().isoformat()
                old = self.messages.get(key)
                if old is None or tokens > old[1]:
                    self.messages[key] = (day, tokens)
        return used

    def summary(self):
        self.refresh()
        today = dt.date.today()
        days = [(today - dt.timedelta(days=back)).isoformat()
                for back in range(HISTORY_DAYS - 1, -1, -1)]
        totals = dict.fromkeys(days, 0)
        with self.lock:
            for day, tokens in self.messages.values():
                if day in totals:
                    totals[day] += tokens
        return {
            "date": today.isoformat(),
            "tokens_today": totals[today.isoformat()],
            "days": [[day, totals[day]] for day in days],
            "updated": int(time.time()),
        }


LEDGER = Ledger()


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path.split("?")[0] not in ("/", "/tokki.json"):
            self.send_error(404)
            return
        body = json.dumps(LEDGER.summary()).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Connection", "close")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, fmt, *args):
        print("%s %s" % (self.address_string(), fmt % args), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--host", default="0.0.0.0")
    parser.add_argument("--port", type=int, default=8765)
    parser.add_argument("--print", action="store_true", help="print the summary once and exit")
    args = parser.parse_args()

    if args.print:
        print(json.dumps(LEDGER.summary(), indent=2))
        return
    LEDGER.refresh()
    print("Tokki feeder on http://%s:%d/tokki.json" % (args.host, args.port), flush=True)
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    main()
