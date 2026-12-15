"""운영자가 인정한 식당과 광고. SQLite 한 파일에 저장한다."""
import sqlite3
import time
from pathlib import Path

KINDS = ("certified", "ad")
SCHEMA = """
create table if not exists partners (
  id integer primary key,
  kind text not null check (kind in ('certified', 'ad')),
  name text not null, cuisine text not null, dish text not null default '',
  lat real not null, lng real not null, address text not null default '',
  url text not null default '', note text not null default '',
  ends_on text not null default '', active integer not null default 1,
  created_at real not null
)"""
FIELDS = ("kind", "name", "cuisine", "dish", "lat", "lng", "address", "url", "note", "ends_on", "active")


class Partners:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute(SCHEMA)

    def all(self) -> list[dict]:
        return [dict(r) for r in self.db.execute("select * from partners order by created_at desc")]

    def add(self, data: dict) -> dict:
        cur = self.db.execute(
            f"insert into partners ({', '.join(FIELDS)}, created_at) values ({', '.join('?' * len(FIELDS))}, ?)",
            [data[f] for f in FIELDS] + [time.time()])
        self.db.commit()
        return self.get(cur.lastrowid)

    def get(self, pid: int) -> dict | None:
        row = self.db.execute("select * from partners where id = ?", (pid,)).fetchone()
        return dict(row) if row else None

    def set_active(self, pid: int, active: bool) -> dict | None:
        self.db.execute("update partners set active = ? where id = ?", (int(active), pid))
        self.db.commit()
        return self.get(pid)

    def delete(self, pid: int) -> bool:
        cur = self.db.execute("delete from partners where id = ?", (pid,))
        self.db.commit()
        return cur.rowcount > 0

    def live(self, today: str) -> list[dict]:
        return [dict(r) for r in self.db.execute(
            "select * from partners where active = 1 and (ends_on = '' or ends_on >= ?)", (today,))]
