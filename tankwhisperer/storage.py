import csv
import io
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone

COLUMNS = (
    "measured_at",
    "distance_mm",
    "liquid_height_mm",
    "fill_percent",
    "volume_liters",
    "valid_samples",
    "total_samples",
    "clamped",
    "config_revision",
    "interval_seconds",
    "dispersion_mm",
)


def utc(epoch):
    return (
        datetime.fromtimestamp(epoch, timezone.utc)
        .isoformat(timespec="seconds")
        .replace("+00:00", "Z")
    )


class History:
    def __init__(self, path):
        self.path = path

    @contextmanager
    def connect(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path, timeout=2)
        db.row_factory = sqlite3.Row
        try:
            with db:
                db.execute("""
                    CREATE TABLE IF NOT EXISTS samples (
                        id INTEGER PRIMARY KEY, epoch INTEGER NOT NULL, measured_at TEXT NOT NULL,
                        distance_mm REAL NOT NULL, liquid_height_mm REAL NOT NULL,
                        fill_percent REAL NOT NULL, volume_liters REAL NOT NULL,
                        valid_samples INTEGER NOT NULL, total_samples INTEGER NOT NULL,
                        clamped INTEGER NOT NULL, config_revision INTEGER NOT NULL,
                        interval_seconds INTEGER NOT NULL, dispersion_mm REAL NOT NULL
                    )
                """)
                db.execute("CREATE INDEX IF NOT EXISTS sample_time ON samples(epoch)")
                yield db
        finally:
            db.close()

    def add(self, epoch, sample, retention_days):
        values = [sample[key] for key in COLUMNS]
        with self.connect() as db:
            db.execute(
                f"INSERT INTO samples(epoch, {', '.join(COLUMNS)}) "
                f"VALUES ({', '.join('?' for _ in range(len(values) + 1))})",
                [int(epoch), *values],
            )
            db.execute(
                "DELETE FROM samples WHERE id IN "
                "(SELECT id FROM samples WHERE epoch < ? ORDER BY epoch LIMIT 1000)",
                (epoch - retention_days * 86400,),
            )

    def add_event(self, epoch, event, revision):
        with self.connect() as db:
            db.execute("""
                CREATE TABLE IF NOT EXISTS tank_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT, epoch INTEGER NOT NULL,
                    kind TEXT NOT NULL, reason TEXT NOT NULL,
                    before_liters REAL, after_liters REAL, config_revision INTEGER NOT NULL
                )
            """)
            db.execute(
                """INSERT INTO tank_events(epoch, kind, reason, before_liters, after_liters, config_revision)
                VALUES (?, ?, ?, ?, ?, ?)""",
                (
                    int(epoch),
                    event.kind,
                    event.reason,
                    event.before_liters,
                    event.after_liters,
                    revision,
                ),
            )
            db.execute(
                "DELETE FROM tank_events WHERE epoch < ?", (epoch - 365 * 86400,)
            )

    def events(self, start, end, after, limit):
        if not self.path.exists():
            return []
        with self.connect() as db:
            if not db.execute(
                "SELECT 1 FROM sqlite_master WHERE name = 'tank_events'"
            ).fetchone():
                return []
            rows = db.execute(
                "SELECT * FROM tank_events WHERE id > ? AND epoch BETWEEN ? AND ? ORDER BY id LIMIT ?",
                (after, start, end, limit),
            )
            return [dict(row) for row in rows]

    def rows(self, start, end, limit, after=0):
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    "SELECT * FROM samples WHERE epoch BETWEEN ? AND ? AND id > ? ORDER BY id LIMIT ?",
                    (start, end, after, limit),
                )
            ]

    def latest_revision(self):
        if not self.path.exists():
            return 0
        with self.connect() as db:
            return db.execute(
                "SELECT COALESCE(MAX(config_revision), 0) FROM samples"
            ).fetchone()[0]

    def chart(self, start, end, limit):
        width = (end - start) // limit + 1
        with self.connect() as db:
            return [
                dict(row)
                for row in db.execute(
                    """
                WITH ranked AS (
                    SELECT *, ROW_NUMBER() OVER (
                        PARTITION BY (epoch - ?) / ?
                        ORDER BY epoch DESC, id DESC
                    ) AS rank
                    FROM samples WHERE epoch BETWEEN ? AND ?
                ) SELECT * FROM ranked WHERE rank = 1 ORDER BY epoch, id
            """,
                    (start, width, start, end),
                )
            ]

    def csv(self, start, end, after=0):
        rows = self.rows(start, end, 10001, after)
        stream = io.StringIO(newline="")
        writer = csv.DictWriter(
            stream, fieldnames=("id", *COLUMNS), extrasaction="ignore"
        )
        writer.writeheader()
        writer.writerows(rows[:10000])
        return stream.getvalue(), rows[9999]["id"] if len(rows) > 10000 else None
