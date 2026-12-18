import hashlib
import re
import unicodedata


def fingerprint(frame):
    digest = hashlib.sha256(str(frame.shape).encode())
    digest.update(memoryview(frame) if frame.flags.c_contiguous else frame.tobytes())
    return digest.digest()


def token(name):
    text = unicodedata.normalize('NFKC',name).casefold().translate(str.maketrans('詠脈黃','咏脉黄'))
    return re.sub(r'[\s:]+','',text)


def lookup(db,key):
    return db.execute('SELECT * FROM learned_names JOIN learned_aliases ON entry=id WHERE token=?',(key,)).fetchone()


def collect(db,hits,digest,source):
    added = seen = 0
    with db:
        for hit in hits:
            if not hit or not .88 <= hit.confidence <= 1:
                continue
            key = token(hit.name)
            if not 2 <= len(key) <= 40 or key in {'测试样本甲','测试样本乙','测试样本丙'}:
                continue
            row = lookup(db,key)
            if row is None:
                entry = db.execute('INSERT INTO learned_names(name) VALUES(?)',(hit.name.strip().translate(str.maketrans('詠脈黃','咏脉黄')),)).lastrowid
                db.execute('INSERT INTO learned_aliases VALUES(?,?)',(key,entry))
                added += 1
            else:
                entry = row['id']
            if hit.tags or hit.effect or hit.rarity in ('白银','黄金','棱彩'):
                db.execute("""INSERT INTO card_text VALUES(?,?,?,?,?) ON CONFLICT(entry) DO UPDATE SET
                    rarity=coalesce(excluded.rarity,rarity), tags=coalesce(nullif(excluded.tags,''),tags),
                    effect=CASE WHEN excluded.quality>=quality THEN excluded.effect ELSE effect END,
                    quality=max(quality,excluded.quality)""",
                    (entry,hit.rarity if hit.rarity in ('白银','黄金','棱彩') else None,hit.tags,hit.effect,hit.quality))
            seen += db.execute('''INSERT INTO sightings(entry,fingerprint,source,confidence)
                VALUES(?,?,?,?) ON CONFLICT(entry,fingerprint) DO NOTHING''',
                (entry,digest,source,hit.confidence)).rowcount
    return added,seen


def entries(db):
    return db.execute('''SELECT id,name,confirmed,count(*) n,max(confidence) best,
        datetime(min(observed),'localtime') first,datetime(max(observed),'localtime') last,
        group_concat(distinct source) sources FROM learned_names JOIN sightings ON entry=id
        GROUP BY id ORDER BY confirmed, max(observed) DESC,id DESC''').fetchall()


def confirm(db,entry,name,merge=False):
    key = token(name)
    if not 2 <= len(key) <= 40:
        raise ValueError('名称应为 2–40 个有效字符')
    with db:
        row = lookup(db,key)
        if row and row['id'] != entry:
            if not merge:
                raise FileExistsError(row['name'])
            target = row['id']
            db.execute('''INSERT OR IGNORE INTO sightings SELECT ?,fingerprint,observed,source,confidence
                          FROM sightings WHERE entry=?''',(target,entry))
            db.execute('UPDATE learned_aliases SET entry=? WHERE entry=?',(target,entry))
            db.execute('INSERT OR IGNORE INTO card_text SELECT ?,rarity,tags,effect,quality FROM card_text WHERE entry=?',(target,entry))
            db.execute('DELETE FROM learned_names WHERE id=?',(entry,))
            db.execute('UPDATE learned_names SET confirmed=1 WHERE id=?',(target,))
        else:
            db.execute('INSERT OR IGNORE INTO learned_aliases VALUES(?,?)',(key,entry))
            db.execute('UPDATE learned_names SET name=?,confirmed=1 WHERE id=?',(name.strip(),entry))

