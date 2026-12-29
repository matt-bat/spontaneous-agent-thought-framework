"""Local synthetic-run journal. Only explicitly approved notes are persisted."""
import json
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path


class Journal:
    def __init__(self, directory):
        self.root = Path(directory)
        self.root.mkdir(parents=True, exist_ok=True)
        self.db = self.root / "journal.sqlite3"
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS notes (
                run TEXT NOT NULL, cycle INTEGER NOT NULL, note TEXT NOT NULL,
                PRIMARY KEY (run, cycle))""")

    def append(self, run, cycle, approved_note):
        if (not isinstance(run, str) or not run.strip() or type(cycle) is not int
                or cycle < 1 or not isinstance(approved_note, str)
                or not approved_note.strip() or len(approved_note) > 2048):
            raise ValueError("invalid journal entry")
        with closing(sqlite3.connect(self.db)) as db, db:
            db.execute("BEGIN IMMEDIATE")
            old = db.execute("SELECT note FROM notes WHERE run=? AND cycle=?",
                             (run, cycle)).fetchone()
            if old and old[0] != approved_note:
                raise ValueError("conflicting retry")
            if not old:
                last = db.execute("SELECT COALESCE(MAX(cycle),0) FROM notes WHERE run=?",
                                  (run,)).fetchone()[0]
                if cycle != last + 1:
                    raise ValueError("missing cycle")
                db.execute("INSERT INTO notes VALUES(?,?,?)", (run, cycle, approved_note))
            db.commit()
            # Serialize exports independently. Retry regenerates from committed rows.
            db.execute("BEGIN IMMEDIATE")
            rows = db.execute("SELECT run,cycle,note FROM notes ORDER BY rowid")
            data = "".join(json.dumps(dict(zip(("run", "cycle", "note"), row)),
                                      ensure_ascii=False) + "\n" for row in rows)
            target = self.root / "notes.jsonl"
            handle = tempfile.NamedTemporaryFile(dir=self.root, delete=False)
            pending = Path(handle.name)
            try:
                with handle:
                    handle.write(data.encode("utf-8"))
                pending.replace(target)
            finally:
                pending.unlink(missing_ok=True)
