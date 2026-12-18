from src.database.library import collect,entries,confirm,lookup,token,fingerprint
from src.database.store import connect
from src.recognition.ocr import Hit
import numpy as np
import pytest


def hit(text,p=.96):
    return Hit(0,None,text,'',p)


def test_dedupe(tmp_path):
    path = tmp_path/'db.sqlite'
    db = connect(path)
    frame = np.zeros((10,10,3),dtype=np.uint8)
    d = fingerprint(frame)
    assert collect(db,[None,hit('测试样本甲'),hit('无效',.6)],d,'离线图片')==(0,0)
    assert collect(db,[hit('升级：弯刀'),hit('升级: 弯刀')],d,'离线图片')==(1,1)
    db.close()
    db = connect(path)
    assert collect(db,[hit('升级弯刀')],fingerprint(frame.copy()),'快捷键')==(0,0)
    frame[0,0,0]=1
    assert collect(db,[hit('升级弯刀')],fingerprint(frame),'快捷键')==(0,1)
    assert entries(db)[0]['n']==2


def test_merge():
    db=connect(':memory:')
    collect(db,[hit('山脈龙魂'),hit('山脉龙魂'),hit('山脉尤魂')],b'a','离线图片')
    assert len(entries(db))==2
    entry=lookup(db,token('山脉尤魂'))['id']
    with pytest.raises(FileExistsError):
        confirm(db,entry,'山脉龙魂')
    confirm(db,entry,'山脉龙魂',merge=True)
    assert entries(db)[0]['n']==1
    assert collect(db,[hit('山脉尤魂')],b'b','快捷键')==(0,1)
    assert entries(db)[0]['confirmed'] and entries(db)[0]['name']=='山脉龙魂'
