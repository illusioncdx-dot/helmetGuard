"""Consistent local backup. Stop the server before running this command."""

import argparse
import hashlib
import json
from pathlib import Path
import sqlite3
import tempfile
import zipfile

from .ownership import DataDirectoryLock


def backup_data(directory, output):
    directory, output = Path(directory).resolve(), Path(output).resolve()
    if not (directory / "helmetguard.sqlite3").is_file():
        raise RuntimeError("No HelmetGuard database was found in this data folder.")
    owner = DataDirectoryLock(directory)
    owner.acquire()
    try:
        output.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="helmetguard-backup-") as tmp:
            snapshot = Path(tmp) / "helmetguard.sqlite3"
            with sqlite3.connect(
                directory / "helmetguard.sqlite3"
            ) as source, sqlite3.connect(snapshot) as target:
                source.backup(target)
            with sqlite3.connect(snapshot) as db:
                references = db.execute(
                    "SELECT file_relpath,preview_relpath,output_relpath FROM videos"
                ).fetchall()
                references += db.execute(
                    "SELECT image_relpath,crop_relpath FROM observations"
                ).fetchall()
            names = sorted({name for row in references for name in row if name})
            paths = []
            for name in names:
                path = (directory / name).resolve()
                if not path.is_relative_to(directory) or not path.is_file():
                    raise RuntimeError(
                        f"Backup would be incomplete: missing or invalid media {name}"
                    )
                paths.append((name, path))
            temporary = output.with_suffix(output.suffix + ".tmp")
            try:
                manifest = {
                    "schema_version": 2,
                    "files": {
                        name: hashlib.sha256(path.read_bytes()).hexdigest()
                        for name, path in paths
                    },
                }
                with zipfile.ZipFile(temporary, "w", zipfile.ZIP_DEFLATED) as archive:
                    archive.write(snapshot, "data/helmetguard.sqlite3")
                    for name, path in paths:
                        archive.write(path, "data/" + name)
                    archive.writestr(
                        "backup_manifest.json", json.dumps(manifest, indent=2)
                    )
                temporary.replace(output)
            finally:
                temporary.unlink(missing_ok=True)
        return output
    finally:
        owner.release()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data-dir", default="data")
    parser.add_argument("--output", default="HelmetGuard_Backup.zip")
    args = parser.parse_args()
    try:
        print(backup_data(args.data_dir, args.output))
    except RuntimeError as error:
        parser.exit(1, str(error) + "\n")
