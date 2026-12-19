from concurrent.futures import ThreadPoolExecutor
import json, re, hashlib
from datetime import datetime
from urllib.request import urlopen
from pathlib import Path
from tempfile import TemporaryDirectory
from PySide6.QtCore import QThread
from src.adapters.aramhex import SOURCE, BUILD_FILES

BASE='https://cdn.jsdelivr.net/gh/czgreat/aramhex-data@'
FILES=('heroes.json','augments.json','hero_augments.json')


def fetch(url,limit):
    with urlopen(url,timeout=15) as response:
        data=response.read(limit+1)
    if len(data)>limit:
        raise ValueError('文件超过大小限制')
    return data


def current(db):
    row=db.execute('SELECT MAX(updated_at) FROM data_versions WHERE source=? AND is_demo=0',(SOURCE,)).fetchone()
    return row[0]


def download(local,install,folder,read=fetch):
    raw=read(BASE+'main/latest.json',512000)
    meta=json.loads(raw)
    if (meta['mode']!='normal' or meta['schema_version']!=1 or type(meta['seq']) is not int
        or not re.fullmatch(r'\d+\.\d+',meta['patch']) or meta['path']!=f"patches/{meta['patch']}/normal"):
        raise ValueError('不支持的统计清单')
    updated=datetime.fromisoformat(meta['snapshot_at'])
    if local and updated<=datetime.fromisoformat(local):
        return '本地快照已不早于远程快照：'+local
    info=f"{meta['patch']} · #{meta['seq']} · {meta['snapshot_at']}"
    if not install:
        return '发现新数据：'+info
    extra = BUILD_FILES if all(f in meta['files'] for f in BUILD_FILES) else ()
    def retrieve(name):
        spec=meta['files'][name]
        url=BASE+f"data-v{meta['seq']}/{meta['path']}/{name}"
        data=read(url,16*1024*1024)
        if len(data)!=spec['size'] or hashlib.sha256(data).hexdigest()!=spec['sha256']:
            raise ValueError(name+' 校验失败')
        return name, data

    with ThreadPoolExecutor(max_workers=4) as pool:
        verified = list(pool.map(retrieve, FILES + extra))
    for name, data in verified:
        (folder/name).write_bytes(data)
    (folder/'latest.json').write_bytes(raw)
    return '已更新：'+info


class UpdateJob(QThread):
    def __init__(self,parent,local,install):
        super().__init__(parent)
        self.local,self.install=local,install
        self.tmp=TemporaryDirectory()
        self.folder=Path(self.tmp.name)
        self.ready=False

    def run(self):
        try:
            self.message=download(self.local,self.install,self.folder)
            self.ready=(self.folder/'latest.json').exists()
        except Exception as exc:
            self.message='联网更新失败，保留本地数据：'+str(exc)[:120]
