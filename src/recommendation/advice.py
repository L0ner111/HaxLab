from collections import defaultdict

RULES = [
    ('生命', '歌利亚巨人 星界躯体 重量级打击手 狂徒豪气 钢化你心', '心之钢 巨型九头蛇 狂徒铠甲 裂隙制造者', '叠加生命值'),
    ('特效', '灵巧 双刀流 虚幻武器 踢踏舞 战争交响乐 台风 点亮他们！ 缩小射线', '鬼索的狂暴之刃 纳什之牙 破败王者之刃 巨型九头蛇', '利用攻击特效'),
    ('暴击', '珠光护手 关键暴击 灵魂虹吸 暴击律动 易损', '无尽之刃 收集者 凡性的提醒 幻影之舞', '提高暴击率'),
    ('法强', '尤里卡 巫师式思考 物理转魔法 神射法师 沃格勒特的巫师帽', '灭世者的死亡之帽 影焰 纳什之牙 裂隙制造者', '提升法强'),
    ('攻击力', '大力 魔法转物理', '无尽之刃 巨型九头蛇 收集者 破败王者之刃', '提高攻击力'),
    ('灼烧', '炼狱导管 易损 火上浇油', '兰德里的折磨 黯炎火炬', '补充持续伤害'),
    ('续航', '急救用具 死亡之环 活力焕发 黎明使者的坚决', '振奋盔甲', '强化自身治疗'),
    ('护盾', '巨像的勇气 强力护盾', '振奋盔甲', '提高护盾收益'),
    ('法力', '超强大脑 溢流', '大天使之杖 卢登的伙伴 魔宗', '增加法力值'),
    ('主动装备', '尖端发明家', '中娅沙漏 海克斯科技火箭腰带 幽梦之灵', '利用装备急速'),
]


def advice(picks, builds):
    reasons = defaultdict(dict)
    styles = []
    unknown = []
    for name in picks:
        if name.startswith('升级：'):
            target = name[3:]
            item = {'中娅': '中娅沙漏', '献祭': '日炎圣盾'}.get(target, target)
            reasons[item][name] = '对应升级'
            continue
        if name == '命运之武器':
            styles.append('命运之武器·见首件统计')
            continue
        matched = False
        for style, names, items, benefit in RULES:
            if name not in names.split():
                continue
            matched = True
            if style not in styles:
                styles.append(style)
            for item in items.split():
                reasons[item][name] = benefit
        if not matched:
            unknown.append(name)
    if not picks:
        return ''

    def priority(item):
        links = reasons[item]
        return ('对应升级' in links.values(), len(links), builds.count(item))

    lines = ['推荐流派 · ' + (' + '.join(styles) or ('装备升级' if reasons else '参考常规出装'))]
    for item in sorted(reasons, key=priority, reverse=True)[:3]:
        links = reasons[item]
        lines.append(item + ' · ' + '、'.join(dict.fromkeys(links.values())))
        lines.append('  ' + ' + '.join(links))
    if unknown:
        lines.append('暂无适配规则 · ' + '、'.join(unknown))
    return '\n'.join(lines)
