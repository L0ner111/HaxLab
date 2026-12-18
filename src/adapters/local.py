import json
from datetime import datetime
from typing import Annotated, Literal
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field, PositiveInt

Text = Annotated[str, Field(min_length=1, max_length=150)]
Rate = Annotated[float, Field(ge=0, le=1)]


class Row(BaseModel):
    model_config = ConfigDict(extra='forbid', str_strip_whitespace=True, coerce_numbers_to_str=True)
    source: Text
    patch_version: Text
    region: Text
    sample_scope: Text
    updated_at: datetime
    champion_id: Text
    champion: Text
    title: str = ''
    aliases: str = ''
    roles: str = ''
    stage: PositiveInt
    baseline: Rate
    augment_id: Text
    augment: Text
    rarity: Literal['白银','黄金','棱彩']
    win_rate: Rate
    pick_rate: Rate
    game_count: PositiveInt

    def scope(self):
        return (self.patch_version,self.region,self.sample_scope,self.source,self.updated_at.isoformat())


def read(path):
    if path.suffix.lower()=='.csv':
        records = pd.read_csv(path,encoding='utf-8-sig',dtype=str,keep_default_na=False).to_dict('records')
    else:
        records = json.loads(path.read_text(encoding='utf-8-sig'))
    if not isinstance(records,list) or not records:
        raise ValueError('需要非空的记录数组')
    return [Row.model_validate(item) for item in records]


def install(db, rows, demo=False):
    scope = rows[0].scope()
    patch,region,sample,source,stamp = scope
    heroes, augments, bases = {}, {}, {}
    def unique(mapping, key, value):
        if mapping.setdefault(key,value) != value:
            raise ValueError(f'同一 ID 的目录或基准不一致: {key}')
    for r in rows:
        if r.scope()!=scope:
            raise ValueError('请按版本、地区、范围、来源和时间拆分文件')
        unique(heroes,r.champion_id,(r.champion,r.title,r.aliases,r.roles))
        unique(augments,r.augment_id,(r.augment,r.rarity))
        unique(bases,(r.champion_id,r.stage),r.baseline)
    with db:
        v = db.execute('INSERT INTO data_versions VALUES(NULL,?,?,?,?,?,?,?,?)',
            (source,patch,region,sample,stamp,'行校验通过，覆盖未知','模拟' if demo else '用户导入·授权未核验',demo)).lastrowid
        db.executemany('INSERT INTO champions VALUES(?,?,?,?,?,?,NULL,NULL)',
            [(v,i,*data) for i,data in heroes.items()])
        db.executemany('INSERT INTO augments VALUES(?,?,?,NULL,?,NULL,NULL,?,1)',
            [(v,i,*data,patch) for i,data in augments.items()])
        db.executemany('INSERT INTO champion_stats VALUES(?,?,?,?,NULL,NULL,?,?,?,?,?)',
            [(v,*key,p,*scope) for key,p in bases.items()])
        db.executemany('INSERT INTO augment_stats VALUES(?,?,?,?,?,?,?,?,?,?,?,?)',
            [(v,r.champion_id,r.stage,r.augment_id,r.win_rate,r.pick_rate,r.game_count,*scope) for r in rows])
    return v
