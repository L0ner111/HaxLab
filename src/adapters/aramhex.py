import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2] / 'data/aramhex'
SOURCE = 'github.com/czgreat/aramhex-data'
RARITY = {'silver':'白银','gold':'黄金','prismatic':'棱彩'}


BUILD_FILES = ('core_builds.json', 'hero_augment_items.json', 'item_metadata.json')


def equipment_rows(load):
    builds, weapons, items = map(load, BUILD_FILES)
    for cid in builds.keys() | weapons.keys():
        lines = []
        for entry in builds.get(cid, [])[:3]:
            separator = ' → ' if entry['ordered'] else ' + '
            names = separator.join(items[i]['name'] for i in entry['items'])
            lines.append(f"{names}    {entry['win']:.1%}")
        choices = weapons.get(cid, {}).get('3081', {}).get('items', [])
        options = [f"{i['name']}  {i['wins']/i['games']:.1%}" for i in choices if i['games']]
        yield cid, '\n'.join(lines), '    '.join(options)


def install_repository(db, manifest):
    import re
    meta=json.loads(manifest.read_bytes())
    if not re.fullmatch(r'patches/\d+\.\d+/normal',meta['path']) or meta['path']!=f"patches/{meta['patch']}/normal":
        raise ValueError('不支持的快照目录')
    return install_snapshot(db,manifest.parent,meta)


def install_snapshot(db, root=ROOT, meta=None):
    if meta is None:
        meta = json.loads((root/'latest.json').read_bytes())
    elif (root/meta['path']).is_dir():
        root=root/meta['path']
    if meta['mode'] != 'normal' or meta['schema_version'] != 1:
        raise ValueError('仅支持常规模式 v1')
    scope = (meta['patch'],'国服','常规 · 终局持有（非分阶段）',SOURCE,meta['snapshot_at'])
    old = db.execute('''SELECT id FROM data_versions WHERE patch_version=? AND region=?
        AND sample_scope=? AND source=? AND updated_at=? AND is_demo=0''',scope).fetchone()
    available = all(name in meta['files'] and (root/name).exists() for name in BUILD_FILES)
    if old and (not available or db.execute('SELECT 1 FROM equipment_builds WHERE version_id=?',old).fetchone()):
        return old[0]

    def load(file):
        data = (root/file).read_bytes()
        if hashlib.sha256(data).hexdigest() != meta['files'][file]['sha256']:
            raise ValueError(file+' 校验失败')
        return json.loads(data)

    with db:
        if old:
            v = old[0]
        else:
            heroes, augments, stats = map(load, ('heroes.json','augments.json','hero_augments.json'))
            v = db.execute('INSERT INTO data_versions VALUES(NULL,?,?,?,?,?,?,?,0)',
                (SOURCE,*scope[:3],scope[-1],'部分对局','第三方样本 · CC BY-NC 4.0 · 非商用')).lastrowid
            db.executemany('INSERT INTO champions VALUES(?,?,?,?,?,?,NULL,NULL)',
                [(v,i,h['name'],h['title'],'','') for i,h in heroes.items()])
            db.executemany('INSERT INTO augments VALUES(?,?,?,NULL,?,NULL,NULL,?,1)',
                [(v,i,a['name'],RARITY[a['rarity']],scope[0]) for i,a in augments.items()])
            db.executemany('INSERT INTO champion_stats VALUES(?,?,0,?,?,?,?,?,?,?,?)',
                [(v,i,h['wins']/h['games'],h['pick_rate'],h['games'],*scope) for i,h in heroes.items()])
            db.executemany('INSERT INTO augment_stats VALUES(?,?,0,?,?,NULL,?,?,?,?,?,?)',
                ((v,i,j,s['wins']/s['games'],s['games'],*scope) for i,items in stats.items() for j,s in items.items()))
        if available:
            db.executemany('INSERT INTO equipment_builds VALUES(?,?,?,?)',
                           ((v, *row) for row in equipment_rows(load)))
    return v
