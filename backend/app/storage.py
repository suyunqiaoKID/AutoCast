import json
import sqlite3
import time
from pathlib import Path


class Journal:
    def __init__(self, path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA synchronous=NORMAL")
        self.db.execute("""CREATE TABLE IF NOT EXISTS frames(
            match_id TEXT, sequence INTEGER, received REAL, source TEXT, frame TEXT,
            PRIMARY KEY(match_id,sequence))""")

    def save(self, frame, raw):
        with self.db:
            self.db.execute("INSERT INTO frames VALUES (?,?,?,?,?)",
                            (frame["match"], frame["seq"], time.time(),
                             json.dumps(raw, ensure_ascii=False),
                             json.dumps(frame, ensure_ascii=False)))

    def replay(self, match_id):
        for row in self.db.execute("SELECT frame FROM frames WHERE match_id=? ORDER BY sequence",
                                   (match_id,)):
            yield json.loads(row[0])

    def close(self):
        self.db.close()
