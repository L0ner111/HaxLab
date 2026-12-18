import sqlite3
from pathlib import Path


def connect(path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.executescript(Path(__file__).with_name('schema.sql').read_text(encoding='utf8'))
    return db


def compare(db, version, champion, stage, aid):
    return db.execute('''SELECT a.*, c.win_rate baseline FROM augment_stats a
        JOIN champion_stats c USING(version_id,champion_id,stage)
        WHERE a.version_id=? AND a.champion_id=? AND a.stage=? AND a.augment_id=?''',
        (version, champion, stage, aid)).fetchone()
