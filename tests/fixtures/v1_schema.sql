
                CREATE TABLE IF NOT EXISTS videos (
                    id TEXT PRIMARY KEY, filename TEXT NOT NULL, source_label TEXT NOT NULL,
                    file_relpath TEXT NOT NULL, width INTEGER, height INTEGER,
                    fps REAL, total_frames INTEGER, duration REAL, size_bytes INTEGER,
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
                    review_note TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL, reviewed_at TEXT
                );
                CREATE INDEX IF NOT EXISTS obs_video_time ON observations(video_id, video_time_seconds);
                CREATE INDEX IF NOT EXISTS obs_status ON observations(review_status);
            