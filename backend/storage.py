"""SQLite metadata, bounded shared queries, and backwards-compatible migrations."""

import json
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import sqlite3

ACTIVE = {"running", "stopping", "finishing"}


def now():
    return datetime.now(timezone.utc).isoformat()


class Store:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.path = self.directory / "helmetguard.sqlite3"

    def initialize(self):
        """Called only after the server owns the directory's OS lock."""
        for folder in ["videos", "evidence", "previews", "outputs"]:
            (self.directory / folder).mkdir(parents=True, exist_ok=True)
        with self.connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.executescript(
                """
                CREATE TABLE IF NOT EXISTS videos (
                    id TEXT PRIMARY KEY, filename TEXT NOT NULL, source_label TEXT NOT NULL,
                    file_relpath TEXT NOT NULL, width INTEGER, height INTEGER, fps REAL,
                    total_frames INTEGER, duration REAL, size_bytes INTEGER,
                    status TEXT NOT NULL DEFAULT 'ready', progress REAL DEFAULT 0,
                    current_frame INTEGER DEFAULT 0, frames_inferred INTEGER DEFAULT 0,
                    preview_revision INTEGER DEFAULT 0, preview_relpath TEXT,
                    output_relpath TEXT, runtime_seconds REAL DEFAULT 0,
                    analysis_fps REAL DEFAULT 0, save_threshold REAL DEFAULT .7,
                    sample_fps REAL DEFAULT 2, error TEXT, created_at TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS observations (
                    id TEXT PRIMARY KEY, video_id TEXT NOT NULL REFERENCES videos(id),
                    frame_index INTEGER NOT NULL, video_time_seconds REAL NOT NULL,
                    label TEXT NOT NULL, confidence REAL NOT NULL, bbox_json TEXT NOT NULL,
                    image_relpath TEXT NOT NULL, crop_relpath TEXT NOT NULL,
                    review_status TEXT NOT NULL DEFAULT 'Pending'
                        CHECK(review_status IN ('Pending','Confirmed','Dismissed')),
                    review_note TEXT NOT NULL DEFAULT '', created_at TEXT NOT NULL,
                    reviewed_at TEXT
                );
                CREATE INDEX IF NOT EXISTS obs_video_time ON observations(video_id, video_time_seconds);
                CREATE INDEX IF NOT EXISTS obs_status ON observations(review_status);
            """
            )
            additions = {
                "videos": {
                    "manifest_json": "TEXT NOT NULL DEFAULT '{}'",
                    "decoded_frames": "INTEGER NOT NULL DEFAULT 0",
                    "last_video_time": "REAL NOT NULL DEFAULT 0",
                    "unknown_count": "INTEGER NOT NULL DEFAULT 0",
                    "latest_associations": "TEXT NOT NULL DEFAULT '[]'",
                },
                "observations": {"association_json": "TEXT NOT NULL DEFAULT '{}'"},
            }
            for table, fields in additions.items():
                existing = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
                for name, definition in fields.items():
                    if name not in existing:
                        db.execute(
                            f"ALTER TABLE {table} ADD COLUMN {name} {definition}"
                        )
            db.execute("PRAGMA user_version=2")
            db.execute(
                "UPDATE videos SET status='interrupted', error=? "
                "WHERE status IN ('running','stopping','finishing')",
                (
                    "The previous server stopped during analysis. Saved evidence is retained. "
                    "Upload the source again for a new run.",
                ),
            )

    @contextmanager
    def connect(self):
        db = sqlite3.connect(self.path, timeout=30)
        db.row_factory = sqlite3.Row
        db.execute("PRAGMA foreign_keys=ON")
        db.create_function(
            "CASEFOLD", 1, lambda value: (value or "").casefold(), deterministic=True
        )
        try:
            yield db
            db.commit()
        finally:
            db.close()

    @staticmethod
    def video_json(row):
        item = dict(row)
        for column, target in [
            ("file_relpath", "source_url"),
            ("preview_relpath", "preview_url"),
            ("output_relpath", "output_url"),
        ]:
            value = item.pop(column)
            item[target] = f"/media/{value}" if value else None
        item["manifest"] = json.loads(item.pop("manifest_json"))
        item["associations"] = json.loads(item.pop("latest_associations"))
        return item

    @staticmethod
    def observation_json(row):
        item = dict(row)
        item["bbox"] = json.loads(item.pop("bbox_json"))
        item["association"] = json.loads(item.pop("association_json"))
        item["image_url"] = "/media/" + item.pop("image_relpath")
        item["crop_url"] = "/media/" + item.pop("crop_relpath")
        return item

    def video(self, ident):
        with self.connect() as db:
            row = db.execute(
                "SELECT v.*, (SELECT COUNT(*) FROM observations o WHERE o.video_id=v.id) "
                "AS observation_count FROM videos v WHERE v.id=?",
                (ident,),
            ).fetchone()
        return self.video_json(row) if row else None

    def source_path(self, ident):
        with self.connect() as db:
            row = db.execute(
                "SELECT file_relpath FROM videos WHERE id=?", (ident,)
            ).fetchone()
        return self.directory / row[0] if row else None

    def list_videos(self, limit=20, offset=0):
        with self.connect() as db:
            total = db.execute("SELECT COUNT(*) FROM videos").fetchone()[0]
            rows = db.execute(
                "SELECT v.*, COALESCE(o.n,0) AS observation_count FROM videos v "
                "LEFT JOIN (SELECT video_id,COUNT(*) AS n FROM observations GROUP BY video_id) o "
                "ON o.video_id=v.id ORDER BY v.created_at DESC,v.id DESC LIMIT ? OFFSET ?",
                (limit, offset),
            ).fetchall()
        return self.page([self.video_json(row) for row in rows], total, limit, offset)

    @staticmethod
    def page(items, total, limit, offset):
        return {
            "items": items,
            "total": total,
            "limit": limit,
            "offset": offset,
            "next_offset": offset + len(items) if offset + len(items) < total else None,
        }

    def stats(self):
        with self.connect() as db:
            videos = db.execute(
                "SELECT COUNT(*),SUM(status='completed') FROM videos"
            ).fetchone()
            observations = db.execute(
                "SELECT COUNT(*),SUM(review_status='Pending') FROM observations"
            ).fetchone()
        return {
            "videos": videos[0],
            "completed": videos[1] or 0,
            "observations": observations[0],
            "pending": observations[1] or 0,
        }

    def update_video(self, ident, **values):
        with self.connect() as db:
            db.execute(
                f"UPDATE videos SET {', '.join(name+'=?' for name in values)} WHERE id=?",
                (*values.values(), ident),
            )

    def request_stop(self, ident):
        """A terminal state must never be overwritten by a late stop request."""
        with self.connect() as db:
            db.execute(
                "UPDATE videos SET status='stopping' WHERE id=? AND status='running'",
                (ident,),
            )

    @staticmethod
    def observation_filter(
        video_id=None, status=None, source="", from_seconds=None, to_seconds=None
    ):
        clauses, args = [], []
        for column, value in [("o.video_id", video_id), ("o.review_status", status)]:
            if value:
                clauses.append(f"{column}=?")
                args.append(value)
        if source.strip():
            clauses.append(
                "(instr(CASEFOLD(v.filename),CASEFOLD(?))>0 OR instr(CASEFOLD(v.source_label),CASEFOLD(?))>0)"
            )
            args += [source.strip(), source.strip()]
        for column, operator, value in [
            ("o.video_time_seconds", ">=", from_seconds),
            ("o.video_time_seconds", "<=", to_seconds),
        ]:
            if value is not None:
                clauses.append(f"{column}{operator}?")
                args.append(value)
        return (" WHERE " + " AND ".join(clauses) if clauses else ""), args

    def observations(self, limit=50, offset=0, **filters):
        where, args = self.observation_filter(**filters)
        base = " FROM observations o JOIN videos v ON v.id=o.video_id"
        with self.connect() as db:
            total = db.execute("SELECT COUNT(*)" + base + where, args).fetchone()[0]
            rows = db.execute(
                "SELECT o.*,v.filename,v.source_label"
                + base
                + where
                + " ORDER BY o.created_at DESC,o.id DESC LIMIT ? OFFSET ?",
                (*args, limit, offset),
            ).fetchall()
        return self.page(
            [self.observation_json(row) for row in rows], total, limit, offset
        )

    def iter_observations(self, **filters):
        where, args = self.observation_filter(**filters)
        with self.connect() as db:
            cursor = db.execute(
                "SELECT o.*,v.filename,v.source_label FROM observations o JOIN videos v ON v.id=o.video_id"
                + where
                + " ORDER BY o.created_at DESC,o.id DESC",
                args,
            )
            for row in cursor:
                yield self.observation_json(row)

    def observation(self, ident):
        with self.connect() as db:
            row = db.execute(
                "SELECT o.*,v.filename,v.source_label FROM observations o JOIN videos v "
                "ON v.id=o.video_id WHERE o.id=?",
                (ident,),
            ).fetchone()
        return self.observation_json(row) if row else None

    def review(self, ident, status, note):
        with self.connect() as db:
            db.execute(
                "UPDATE observations SET review_status=?,review_note=?,reviewed_at=? WHERE id=?",
                (status, note, now(), ident),
            )
        return self.observation(ident)
