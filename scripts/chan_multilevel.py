# -*- coding: utf-8 -*-
"""正宗区间套：用 30 分钟走势类型构筑日线级别中枢（严格递归）。

缠论定义（第 17/20/59 课）：
  本级别中枢 = 至少三个连续"次级别走势类型"的重叠部分。
  日线的次级别 = 30 分钟。
  30 分钟走势类型 = 30 分钟级别上完成的上涨/下跌/盘整：
      - 盘整 = 1 个 30 分钟中枢 + 进入段 + 离开段；
      - 趋势 = 2 个以上同向排列的 30 分钟中枢 + 连接段。
  日线中枢 = 三个连续 30 分钟走势类型的区间重叠。

级别递归链（严格）：
  30分笔 → 30分线段 → 30分中枢 → 30分走势类型 → 日线中枢
  构件用"30分走势类型"（含中枢的完成段），不是 30分线段——线段只够建 30分中枢。

走势类型切分（缠论"走势类型专篇"原文，纯结构判据，不用幅度百分比）：
  完全分类：走势只有盘整（1 个中枢）与趋势（≥2 个同向中枢逐级抬高/降低）两类。
  切分：相邻中枢重心连续同向排列 → 同一走势类型；重心反向 → 切新走势；
        单中枢 = 盘整走势类型。
  方向：趋势用重心排列方向（逐级抬高=up / 降低=down）；
        单中枢盘整用进入段方向 enter_dir。
  构件区间：所含中枢核心区并集 [minZD, maxZG]。
  替代了旧的"DD/GG 波动区分离 + K线极值先后"两套自造判据。
  注：趋势票（中枢逐级新生、不重叠）建不出本级别中枢是缠论必然，非 bug。

与全池近似版（chan_core.py 日线笔建枢）区别：
  近似版构件 = 日线笔 ≈ 30分线段（缠师"大级别可用笔构筑中枢"的近似，级别偏低）；
  正宗版构件 = 真正的 30分走势类型（含中枢），级别严格对应日线中枢。

用法：
  a = analyze_multilevel(bars_day, bars_m30)
    'movements' : 30分走势类型序列（正宗日线中枢的构件）
    'zs'        : 正宗日线中枢（三走势类型重叠）
    'zs_bi'     : 对比——日线笔建的中枢（近似版口径）
"""
import sys
sys.path.insert(0, '/root/.codebuddy/skills/chanlun/scripts')
import chan_core as C


def build_movements(bars30, zs30, segs30):
    """从 30 分钟中枢序列切分出 30 分钟走势类型序列（缠论完全分类）。

    缠论"走势类型专篇"原文规则：
      - 走势只有两类：盘整（只有 1 个中枢）、趋势（≥2 个同向中枢且逐级抬高/降低）。
      - 上涨趋势 = 至少两个中枢依次抬高；下跌趋势 = 至少两个中枢依次降低。
      - 同级别分解为主：相邻中枢重心同向排列 → 同一走势类型；反向 → 切新走势。
      - 单中枢 = 盘整走势类型，方向由进入段定。
    这替代了旧的"DD/GG 波动区分离 + K线极值先后"两套自造判据。
    """
    if not zs30:
        return []

    def center(z):
        return (z['ZD'] + z['ZG']) / 2.0

    # 重心排列方向切分：连续同向的中枢归为一个走势类型，反向即切。
    groups = [[zs30[0]]]
    for z in zs30[1:]:
        prev = groups[-1][-1]
        cp, cz = center(prev), center(z)
        if len(groups[-1]) >= 2:
            gdir = 'up' if center(groups[-1][-1]) > center(groups[-1][-2]) else 'down'
        else:
            gdir = None
        adir = 'up' if cz > cp else ('down' if cz < cp else None)
        if gdir is None or (adir is not None and adir == gdir):
            groups[-1].append(z)
        else:
            groups.append([z])

    moves = []
    for g in groups:
        DD = min(z['DD'] for z in g)
        GG = max(z['GG'] for z in g)
        g_zd = min(z['ZD'] for z in g)
        g_zg = max(z['ZG'] for z in g)
        start, end = g[0]['start'], g[-1]['end']
        # 方向：趋势用重心排列方向；单中枢盘整用进入段方向（缠论标准）。
        if len(g) >= 2:
            direction = 'up' if center(g[-1]) > center(g[0]) else 'down'
            mtype = '趋势'
        else:
            direction = g[0].get('enter_dir') or g[0].get('dir') or 'up'
            mtype = '盘整'
        # 构件区间取所含中枢核心区并集 [minZD, maxZG]。
        moves.append({
            'start': start, 'end': end,
            'start_val': center(g[0]), 'end_val': center(g[-1]),
            'dir': direction, 'si': 0, 'ei': 0,
            'ZD': g_zd, 'ZG': g_zg,
            'DD': DD, 'GG': GG, 'n_zs': len(g), 'mtype': mtype,
            '_lo': g_zd, '_hi': g_zg,
            'si_bar': start, 'ei_bar': end,
        })
    return moves


def _moves_to_units(moves):
    """走势类型转成中枢构造所需的 unit 结构。
    用 _lo/_hi（覆盖的 [DD,GG]）作区间；dir 保持走势类型方向。"""
    out = []
    for m in moves:
        out.append({
            'start': m['start'], 'end': m['end'],
            'start_val': m['start_val'], 'end_val': m['end_val'],
            'dir': m['dir'], 'si': 0, 'ei': 0,
            '_lo': m['_lo'], '_hi': m['_hi'],
        })
    return out


def analyze_multilevel(bars_day, bars_m30, label=''):
    a30 = C.analyze(bars_m30, '30分')
    segs30 = a30['segs']
    zs30 = a30['zs']
    ad = C.analyze(bars_day, '日线')

    moves = build_movements(bars_m30, zs30, segs30)
    units = _moves_to_units(moves)

    # 用走势类型作构件建日线中枢。区间取走势类型覆盖的 [DD,GG]（真实波动）。
    zs_real = _build_zs_from_units(units)

    return {
        'label': label,
        'm30_bis': a30['bis'], 'm30_segs': segs30, 'm30_zs': zs30,
        'movements': moves,
        'day_bis': ad['bis'], 'day_segs': ad['segs'],
        'zs': zs_real, 'zs_bi': ad['zs'],
        'a30': a30, 'aday': ad,
    }


def _build_zs_from_units(units):
    """专用中枢构造：构件区间取走势类型的 [DD,GG]，三走势类型重叠。"""
    raw = []
    n = len(units)
    pos = 0
    while pos + 3 < n:
        enter = units[pos]
        d = enter['dir']
        u1, u2, u3 = units[pos+1], units[pos+2], units[pos+3]
        l1, h1 = u1['_lo'], u1['_hi']
        l2, h2 = u2['_lo'], u2['_hi']
        l3, h3 = u3['_lo'], u3['_hi']
        ZD, ZG = max(l1, l3), min(h1, h3)
        if ZD >= ZG:
            pos += 1
            continue
        GG, DD = max(h1, h2, h3), min(l1, l2, l3)
        j = pos + 4
        while j < n:
            lo, hi = units[j]['_lo'], units[j]['_hi']
            if hi < ZD or lo > ZG:
                break
            GG = max(GG, hi); DD = min(DD, lo)
            j += 1
            if j - (pos+1) >= 9:
                break
        want = 'down' if d == 'up' else 'up'
        if not (u1['dir'] == want and u3['dir'] == want):
            pos += 1
            continue
        raw.append({
            'start': u1['start'], 'end': units[j-1]['end'],
            'ZD': round(ZD, 2), 'ZG': round(ZG, 2),
            'GG': round(GG, 2), 'DD': round(DD, 2),
            'dir': d, 'kind': '上升中枢' if d == 'up' else '回调中枢',
            'edge_dirs': (u1['dir'], u3['dir']),
            'n_seg': j - (pos+1), 'si': pos+1, 'ei': j-1,
            'level': 'upgrade' if j-(pos+1) >= 9 else 'base',
        })
        pos = j
    return raw


def describe_zs(zs, n=8):
    return '\n'.join(
        '[%d] %s→%s ZD=%.2f ZG=%.2f GG=%.2f DD=%.2f %s edge=%s n=%d'
        % (i, z['start'][:16], z['end'][:16], z['ZD'], z['ZG'], z['GG'], z['DD'],
           z['kind'], z['edge_dirs'], z['n_seg'])
        for i, z in enumerate(zs[-n:])
    )
