"""Read saved broadcast frames without exposing the private source journal."""
import argparse
import csv
import json
import sqlite3
import sys
from pathlib import Path

DEFAULT = Path(__file__).resolve().parents[1] / ".local/matches.sqlite"


def safe(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--db", type=Path, default=DEFAULT)
    parser.add_argument("--match", help="Defaults to most recently received match")
    parser.add_argument("--format", choices=["list", "jsonl", "csv", "summary"], default="list")
    args = parser.parse_args()
    if not args.db.is_file():
        parser.error("No database yet. Start the backend first.")
    db = sqlite3.connect(args.db.resolve().as_uri()+"?mode=ro", uri=True)
    matches = db.execute("""SELECT match_id, count(*), max(received) FROM frames
                           GROUP BY match_id ORDER BY max(received) DESC""").fetchall()
    if args.format == "list":
        for match, count, received in matches:
            print(match, count, received)
        return
    selected = args.match or (matches[0][0] if matches else None)
    if not selected or selected not in {m[0] for m in matches}:
        parser.error("Unknown match")
    if args.format == "jsonl":
        for received, frame in db.execute(
                "SELECT received,frame FROM frames WHERE match_id=? ORDER BY sequence", (selected,)):
            print(json.dumps({"received": received, "frame": json.loads(frame)}, ensure_ascii=False))
    else:
        last = db.execute("SELECT frame FROM frames WHERE match_id=? ORDER BY sequence DESC LIMIT 1",
                          (selected,)).fetchone()
        frame = json.loads(last[0])
        if args.format == "summary":
            if "summary" not in frame:
                parser.error("No completed mock report for this match")
            result = {k: frame[k] for k in ("match", "mode", "map", "teams", "summary")}
            print(json.dumps(result, ensure_ascii=False, indent=2))
            return
        writer = csv.writer(sys.stdout, lineterminator="\n")
        fields = ["side", "name", "kills", "deaths", "assists"]
        writer.writerow(["mode", "map", "team", *fields])
        for p in frame["players"]:
            values = [frame["mode"], frame["map"], frame["teams"][p["side"]]["name"]]
            writer.writerow([safe(v) for v in values + [p[k] for k in fields]])


if __name__ == "__main__":
    main()
