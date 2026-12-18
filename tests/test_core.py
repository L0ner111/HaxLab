import pytest
from src.database.store import connect
from src.recommendation.score import rate


def test_schema():
    db = connect(':memory:')
    assert len(db.execute("select name from sqlite_master where type='table'").fetchall()) == 10
    assert db.execute('pragma foreign_keys').fetchone()[0]


def test_prior():
    assert rate(1, .99, .5).score < rate(800, .55, .5).score
    assert rate(200, .6, .5).adjusted == pytest.approx(.55)
    assert [rate(100,p,.5,0).grade for p in (.58,.57,.55,.53,.50,.49)] == ['S+','S','A','B','C','D']
    with pytest.raises(ValueError):
        rate(0,0,0)
from src.adapters.local import read, install
from src.database.store import compare
from pathlib import Path
import sqlite3, json


def test_import(tmp_path):
    db = connect(':memory:')
    rows = read(Path('data/demo.csv'))
    v = install(db,rows,True)
    assert compare(db,v,'1',1,'A')['baseline']==.5
    assert not compare(db,v,'1',2,'A')
    f = tmp_path/'rows.json'
    f.write_text(json.dumps([r.model_dump(mode='json') for r in rows]))
    assert read(f)==rows
    with pytest.raises(sqlite3.IntegrityError):
        install(db,rows+rows)
    assert db.execute('select count(*) from data_versions').fetchone()[0]==1
    rows[0].region='other'
    with pytest.raises(ValueError):
        install(db,rows)
    rows[1].win_rate=86
    with pytest.raises(ValueError):
        type(rows[1]).model_validate(rows[1].model_dump())

