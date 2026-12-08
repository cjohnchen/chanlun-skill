# -*- coding: utf-8 -*-
"""缠论核心算法库 V2.1（V2.0 + 用户实跑反馈三修：线段硬兜底 / 终点对齐极值 / 走势类型锚定最新中枢）

V2.1 三修（2026-12-08，用户反馈 V2.0 实跑三处问题）：
  1. _make_seg：段 end 日期取极值所在真实笔端点，与 end_val 同源（此前不同源）。
  2. _force_end：线段终结硬性兜底——反向回撤≥8% 或创反向新极值即强制终结，
     解决 60分一条线段拖 32 笔、价格跌 25% 未终结、中枢被吞成横跨一年的问题。
  3. nearest_active_zs / trend_type(zs, price)：锚定最新中枢判位次，
     现价离中枢超容差即判"中阴/待定"，不再机械贴"上涨趋势"、不翻历史老中枢。

V2.0 四处实质修正（对应用户 2026-12-08 的"该修的都要修"）：

相对 V1.0 的四处实质修正（对应用户 2026-12-08 的"该修的都要修"）：
  1. 线段层：实现特征序列（标准特征序列的包含处理 + 顶底分型 + 有/无缺口两种情况），
     把 分型→笔→【线段】→走势类型→中枢 的链条补齐，不再"笔直接到中枢"。
  2. 中枢：由「三个连续线段（次级别走势类型）重叠」构造，不再用三笔降级构造；
     并标注 9 段升级（延伸≥9段提示升级为更高级别中枢）与扩张/新生关系。
  3. 买卖点：一类（背驰转折点）、二类（一买后首次回抽不破）写进 buy_points，
     三买/三卖仍验证"首次回试不破 ZG/ZD"，四类齐备。
  4. 背驰：主维度改为走势力度（价格幅度 / 时间 / 斜率）+ DIF 极值改善，
     MACD 柱面积降为辅助项；置信度按主/辅分别计分。

仍无法彻底消除的近似（诚实标注，非偷懒）：
  - 缠论对"走势力度"没有唯一客观公式，缠师原话"最重要的是把当下的搞清楚"。
    本库给出可计算的多维力度，但最终转折判定仍是人/区间套的确认，任何算法只能逼近。
  - 级别封顶 5 分钟，更高级别递归需在外部图上做。

兼容契约：analyze() 返回字段 bars/m/fx/bis/zs/dif/dea/hist/trend/bp 保持不变，
新增 segs(线段) / zs_bi(笔中枢参考口径) / zs_rel(中枢关系) 供绘图与报告选用。
"""
import json

# ---------------- 数据 ----------------
def load(fn):
    data = json.load(open(fn))
    return [{'day': x['day'], 'o': float(x['open']), 'h': float(x['high']),
             'l': float(x['low']), 'c': float(x['close']), 'vol': float(x.get('volume', 0))} for x in data]

# ---------------- 1. 包含处理 ----------------
def merge_contain(bars):
    """标准包含处理：按方向合并，向上取高高/高低，向下取低高/低低。"""
    out = []
    direction = 1
    for k, b in enumerate(bars):
        if not out:
            d = dict(b); d['raw_i'] = k; d['end_i'] = k
            out.append(d); continue
        p = out[-1]
        contain = (b['h'] >= p['h'] and b['l'] <= p['l']) or (b['h'] <= p['h'] and b['l'] >= p['l'])
        if contain:
            if direction == 1:
                p['h'] = max(p['h'], b['h']); p['l'] = max(p['l'], b['l'])
            else:
                p['h'] = min(p['h'], b['h']); p['l'] = min(p['l'], b['l'])
            p['day'] = b['day']; p['c'] = b['c']; p['end_i'] = k
        else:
            direction = 1 if b['h'] > p['h'] else -1
            d = dict(b); d['raw_i'] = k; d['end_i'] = k
            out.append(d)
    return out

# ---------------- 2. 分型 ----------------
def fenxing(m):
    """顶/底分型：中间K线高低点均高于/低于相邻两根。"""
    fx = []
    for i in range(1, len(m)-1):
        a, b, c = m[i-1], m[i], m[i+1]
        if b['h'] > a['h'] and b['h'] > c['h']:
            fx.append({'idx': i, 'type': 'top', 'day': b['day'], 'val': b['h']})
        elif b['l'] < a['l'] and b['l'] < c['l']:
            fx.append({'idx': i, 'type': 'bot', 'day': b['day'], 'val': b['l']})
    return fx

# ---------------- 3. 新笔 ----------------
def build_bi(fx, min_gap=3):
    """严格新笔：相邻顶底分型间至少1根独立K线(索引差>=min_gap=3)。
    同向分型取极值；异向且满足间隔才成笔。"""
    if not fx:
        return []
    seq = []
    for f in fx:
        if not seq:
            seq.append(f); continue
        last = seq[-1]
        if f['type'] == last['type']:
            better = (f['type']=='top' and f['val'] > last['val']) or (f['type']=='bot' and f['val'] < last['val'])
            if better and (len(seq) < 2 or f['idx'] - seq[-2]['idx'] >= min_gap):
                seq[-1] = f
        else:
            if f['idx'] - last['idx'] >= min_gap:
                seq.append(f)
    bis = []
    for i in range(len(seq)-1):
        a, b = seq[i], seq[i+1]
        bis.append({'i': i, 'start': a['day'], 'end': b['day'],
                    'start_val': a['val'], 'end_val': b['val'],
                    'dir': 'up' if b['type']=='top' else 'down',
                    'si': a['idx'], 'ei': b['idx'],
                    's_type': a['type'], 'e_type': b['type']})
    return bis

# ---------------- 4. 线段层（特征序列法，第67课） ----------------
def _feature_elements(bis, start, direction):
    """从 start 笔起，按线段方向取「反向笔」为特征序列元素。
    up 线段特征 = down 笔；down 线段特征 = up 笔。"""
    feats = []
    for k in range(start, len(bis)):
        if bis[k]['dir'] != direction:
            feats.append({
                'low': min(bis[k]['start_val'], bis[k]['end_val']),
                'high': max(bis[k]['start_val'], bis[k]['end_val']),
                'bi': k, 'start': bis[k]['start'], 'end': bis[k]['end'],
            })
    return feats

def _merge_feature(feats, direction):
    """标准特征序列：把特征元素当 K 线做包含处理。
    包含方向取线段方向（up 取高高/高低，down 取低高/低低）。"""
    out = []
    for f in feats:
        if not out:
            out.append(dict(f)); continue
        p = out[-1]
        contain = (f['high'] >= p['high'] and f['low'] <= p['low']) or \
                  (f['high'] <= p['high'] and f['low'] >= p['low'])
        if not contain:
            out.append(dict(f)); continue
        oh, ol = p['high'], p['low']
        if direction == 'up':
            nh, nl = max(oh, f['high']), max(ol, f['low'])
            if f['high'] >= oh:
                p['bi'], p['end'] = f['bi'], f['end']
        else:
            nh, nl = min(oh, f['high']), min(ol, f['low'])
            if f['low'] <= ol:
                p['bi'], p['end'] = f['bi'], f['end']
        p['high'], p['low'] = nh, nl
    return out

def _feature_fx(std, direction, t):
    """标准特征序列在 t 处是否出现线段终结分型。
    up 线段只看顶分型；down 线段只看底分型。"""
    if t <= 0 or t >= len(std) - 1:
        return False
    a, b, c = std[t-1], std[t], std[t+1]
    if direction == 'up':
        return b['high'] > a['high'] and b['high'] > c['high']
    return b['low'] < a['low'] and b['low'] < c['low']

def _feature_gap(a, b, direction):
    """分型第1、2元素间是否存在特征序列缺口（无重合区间）。"""
    if direction == 'up':
        return a['high'] < b['low']
    return a['low'] > b['high']

def _confirm_after_gap(bis, bi_idx, direction):
    """第二种情况（有缺口）：分型后需反向特征序列也出现分型才确认线段终结。"""
    reverse = 'down' if direction == 'up' else 'up'
    feats = _feature_elements(bis, bi_idx, reverse)
    if len(feats) < 3:
        return False
    std = _merge_feature(feats, reverse)
    return any(_feature_fx(std, reverse, t) for t in range(1, len(std)-1))

def _make_seg(bis, s, e, direction):
    """由 bis[s..e] 合成一条线段。
    修法①（2026-12-08）：end_val 取方向极值，end 日期取该极值所在的真实笔端点，
    二者必须同源——此前 end 用末笔终点、end_val 用段内极值，箭头与数字对不上。
    """
    ext_val, ext_day = None, None
    for k in range(s, e+1):
        b = bis[k]
        for val, day in ((b['start_val'], b['start']), (b['end_val'], b['end'])):
            if ext_val is None or (direction == 'up' and val > ext_val) or \
               (direction == 'down' and val < ext_val):
                ext_val, ext_day = val, day
    return {'i': s, 'start': bis[s]['start'], 'end': ext_day,
            'start_val': bis[s]['start_val'], 'end_val': round(ext_val, 3),
            'dir': direction, 'si': s, 'ei': e, 'n_bi': e - s + 1,
            # 修法⑤（2026-12-08）：end/end_val 是【段内极值】，不等于【线段走到哪】。
            # 二者不一致时曾被误读为「线段停在极值那天」，导致错判"之后没有新线段"。
            # 另补 end_last/end_last_val 记录段末笔真实终点，open_end 标记是否尚未被终结。
            'end_last': bis[e]['end'], 'end_last_val': bis[e]['end_val'],
            'open_end': (e >= len(bis) - 1)}


def _force_end(bis, start, direction, retrace=0.08):
    """修法②（2026-12-08）硬性兜底：防止一条线段无限延伸（曾出现 32 笔拖一线段、
    价格反向跌 25% 而线段未终结）。满足其一即在「段内极值所在笔」强制终结：
      1) 反向笔相对段内极值回撤 >= retrace（默认 8%）；
      2) 反向笔创出比线段起点更极端的新极值（up 段跌破起点 / down 段升破起点）。
    返回应终结的笔索引（>= start+2），无则 None。
    """
    if start + 2 >= len(bis):
        return None
    base = bis[start]['start_val']
    ext_val, ext_k = base, start
    for k in range(start, len(bis)):
        b = bis[k]
        for val in (b['start_val'], b['end_val']):
            if direction == 'up' and val > ext_val:
                ext_val, ext_k = val, k
            elif direction == 'down' and val < ext_val:
                ext_val, ext_k = val, k
        if b['dir'] == direction:          # 同向笔只更新极值
            continue
        rev = min(b['start_val'], b['end_val']) if direction == 'up' else \
              max(b['start_val'], b['end_val'])
        if ext_val > 0:
            pullback = (ext_val - rev) / ext_val if direction == 'up' else (rev - ext_val) / ext_val
        else:
            pullback = 0.0
        new_extreme = (rev < base) if direction == 'up' else (rev > base)
        if (pullback >= retrace or new_extreme) and ext_k >= start + 2:
            return ext_k
    return None

def build_segments(bis):
    """特征序列线段划分：分型→笔→线段。返回线段列表（方向交替）。"""
    if len(bis) < 3:
        return []
    segs, start, n = [], 0, len(bis)
    while start < n:
        direction = bis[start]['dir']
        feats = _feature_elements(bis, start, direction)
        if len(feats) < 3:
            segs.append(_make_seg(bis, start, n-1, direction)); break
        std = _merge_feature(feats, direction)
        end_bi = None
        for t in range(1, len(std)-1):
            if not _feature_fx(std, direction, t):
                continue
            a, b = std[t-1], std[t]
            # 分型中间元素 b 是「反向笔」，其极值点(高/低)恰是前一个「同向笔」的终点。
            # 故线段终点应落在 b['bi']-1（同向笔），下一线段从 b['bi'] 起、方向自然翻转。
            cand = b['bi'] - 1
            if cand < start + 2:       # 线段至少3笔
                continue
            if not _feature_gap(a, b, direction) or _confirm_after_gap(bis, b['bi'], direction):
                end_bi = cand; break
        # 修法②：硬性兜底——特征序列无分型/分型被缺口卡住时，若反向回撤或新极值
        # 已实质破坏线段，取兜底终点（与分型终点取较早者），杜绝无限延伸。
        force = _force_end(bis, start, direction)
        if force is not None and (end_bi is None or force < end_bi):
            end_bi = force
        if end_bi is None or end_bi <= start:
            segs.append(_make_seg(bis, start, n-1, direction)); break
        segs.append(_make_seg(bis, start, end_bi, direction))
        start = end_bi + 1
    return segs

# ---------------- 5. 中枢（三线段重叠 + 9段升级 / 扩张新生） ----------------
def _build_zs_from(units, label='seg'):
    """通用中枢构造：三个连续 unit 重叠成立，逐 unit 延伸，完全脱离才结束。"""
    zs = []
    i = 0
    while i + 2 < len(units):
        u1, u2, u3 = units[i], units[i+1], units[i+2]
        v = [(min(u['start_val'], u['end_val']), max(u['start_val'], u['end_val'])) for u in (u1, u2, u3)]
        lo = max(x[0] for x in v); hi = min(x[1] for x in v)
        if hi <= lo:
            i += 1; continue
        ZD, ZG = lo, hi
        GG = max(x[1] for x in v); DD = min(x[0] for x in v)
        j = i + 3
        while j < len(units):
            uj = units[j]
            ulo, uhi = min(uj['start_val'], uj['end_val']), max(uj['start_val'], uj['end_val'])
            if uhi > ZD and ulo < ZG:            # 与中枢区间重叠 → 延伸
                GG = max(GG, uhi); DD = min(DD, ulo); j += 1
            else:                                 # 完全脱离 → 结束
                break
        n_unit = j - i
        zs.append({'start': u1['start'], 'end': units[j-1]['end'],
                   'ZD': round(ZD, 2), 'ZG': round(ZG, 2),
                   'GG': round(GG, 2), 'DD': round(DD, 2),
                   'si': i, 'ei': j-1,
                   'n_seg' if label == 'seg' else 'n_bi': n_unit,
                   'level_up': n_unit >= 9})       # 9 段升级提示
        i = j
    return zs

def build_zhongshu(segs):
    """本口径：三线段（次级别走势类型）重叠构造中枢。"""
    return _build_zs_from(segs, label='seg')

def zhongshu_relations(zs):
    """中枢之间的关系：新生 / 扩张 / 延伸，供走势类型判断使用。"""
    rel = []
    for k in range(1, len(zs)):
        p, c = zs[k-1], zs[k]
        if c['ZD'] > p['ZG']:
            rel.append('新生(上移)')
        elif c['ZG'] < p['ZD']:
            rel.append('新生(下移)')
        elif (c['ZD'] <= p['ZG'] and c['ZG'] >= p['ZD']):
            rel.append('扩张/重叠')
        else:
            rel.append('延伸')
    return rel

def nearest_active_zs(zs, price, reach=0.10):
    """修法③：锚定「最新中枢」判断当前位次，避免贴错位次标签。
    缠论讲"当下"——当前位次只应由最近 growing 的中枢决定，不能翻历史旧中枢
    （如 2022 年的 [256,295.7]）来给 2026 年的价贴标签。
    判定：现价到最新中枢边缘的距离 <= max(中枢宽度, 现价*reach) 才算有效锚点；
    reach 默认 10%（离现价超过一成即视为远端、失去操作意义）。
    返回 (最新中枢, 位置描述)，位置带"(远端)"表示现价已远离、应判中阴/待定。
    """
    if not zs:
        return None, '无中枢'
    z = zs[-1]                              # 永远锚定最新中枢
    if z['ZD'] <= price <= z['ZG']:
        return z, '中枢内'
    if price < z['ZD']:
        dist, pos = z['ZD'] - price, '中枢下方'
    else:
        dist, pos = price - z['ZG'], '中枢上方'
    tol = max(z['ZG'] - z['ZD'], price * reach)
    return z, (pos if dist <= tol else pos + '(远端)')

def trend_type(zs, price=None, reach=0.10):
    """修法③：走势类型结合「距现价最近的有效中枢」，不再机械看最后两个中枢新生。
    - 无有效中枢（现价离所有中枢过远）→ 中阴/待定。
    - 有有效中枢：以有效中枢为锚，结合其之前中枢判定趋势方向，
      并附现价相对该中枢的位置（价在中枢下方即使中枢上移也判回调/中枢下沿）。
    """
    if not zs:
        return '无中枢'
    if price is None:                     # 兼容旧调用：无价格则退回原逻辑
        if len(zs) < 2:
            return '盘整(单中枢)'
        z1, z2 = zs[-2], zs[-1]
        if z2['ZD'] > z1['ZG']:
            return '上涨趋势'
        if z2['ZG'] < z1['ZD']:
            return '下跌趋势'
        return '盘整/中枢扩张'
    z, pos = nearest_active_zs(zs, price, reach)
    if z is None:
        return '中阴/待定(价远离中枢)'
    if pos.startswith('中枢下方') or pos.startswith('中枢上方'):
        return f'中阴/待定(价在{pos})'
    # 现价在中枢内：以该中枢与其前一中枢的关系定趋势
    idx = next((i for i, x in enumerate(zs) if x is z), len(zs)-1)
    if idx >= 1:
        p = zs[idx-1]
        if z['ZD'] > p['ZG']:
            return '上涨趋势(价回中枢)'
        if z['ZG'] < p['ZD']:
            return '下跌趋势(价回中枢)'
    return '盘整/中枢扩张'

# ---------------- 6. MACD（辅助） ----------------
def macd(cl, fast=12, slow=26, sig=9):
    def ema(a, n):
        k = 2/(n+1); out=[a[0]]
        for x in a[1:]: out.append(out[-1]*(1-k)+x*k)
        return out
    ef, es = ema(cl,fast), ema(cl,slow)
    dif = [f-s for f,s in zip(ef,es)]
    dea = ema(dif,sig)
    hist = [(d-e)*2 for d,e in zip(dif,dea)]
    return dif, dea, hist

# ---------------- 7. 背驰：走势力度主维度 + MACD 辅助 ----------------
def _find_day(bars, d):
    for i, b in enumerate(bars):
        if b['day'].startswith(d):
            return i
    return None

def _seg_stat(bars, dif, hist, seg, kind):
    """单段统计：价格极值 + 走势力度（幅度/时间/斜率）+ MACD 面积（辅助）。"""
    i, j = _find_day(bars, seg[0]), _find_day(bars, seg[1])
    if i is None or j is None or j <= i:
        return None
    prices = [bars[k]['l'] if kind == 'bottom' else bars[k]['h'] for k in range(i, j+1)]
    d = dif[i:j+1]; h = hist[i:j+1]
    # 极值 + 极值所在的真实K线时间（买卖点箭头须落在这根K线上，不能用线段终点）
    pk = min(range(len(prices)), key=lambda t: prices[t]) if kind == 'bottom' else \
         max(range(len(prices)), key=lambda t: prices[t])
    price = prices[pk]
    price_day = bars[i + pk]['day']
    start_px, end_px = bars[i]['c'], bars[j]['c']
    amplitude = abs(end_px - start_px) / start_px if start_px else 0.0
    duration = j - i + 1
    slope = amplitude / duration
    area = sum(-x for x in h if x < 0) if kind == 'bottom' else sum(x for x in h if x > 0)
    extreme = min(d) if kind == 'bottom' else max(d)
    return {'price': round(price, 3), 'price_day': price_day,
            'amplitude': round(amplitude, 5),
            'duration': duration, 'slope': round(slope, 6),
            'area': round(area, 2), 'dif_extreme': round(extreme, 3), 'i': i, 'j': j}

def detect_beichi(bars, dif, hist, segA, segB, kind='bottom'):
    """比较同向两段（A早、B晚）的背驰。
    主维度：① 价格创新极值 ② 走势力度衰竭(斜率) ③ 幅度衰竭 ④ DIF 极值改善
    辅助项：MACD 柱面积缩小（降权，仅加分，不单独成立）。
    成立：主维度命中 ≥2；置信度按主(满分3~4) + 辅(0.5)计。
    """
    sa = _seg_stat(bars, dif, hist, segA, kind)
    sb = _seg_stat(bars, dif, hist, segB, kind)
    if not sa or not sb:
        return {'成立': False, '置信度': '无', '原因': '段落定位失败', 'A': sa, 'B': sb}
    if kind == 'bottom':
        price_new = sb['price'] < sa['price']
        slope_weak = sb['slope'] < sa['slope']
        amp_weak = sb['amplitude'] < sa['amplitude']
        dif_better = sb['dif_extreme'] > sa['dif_extreme']
        area_less = sb['area'] < sa['area'] * 0.9
    else:
        price_new = sb['price'] > sa['price']
        slope_weak = sb['slope'] < sa['slope']
        amp_weak = sb['amplitude'] < sa['amplitude']
        dif_better = sb['dif_extreme'] < sa['dif_extreme']
        area_less = sb['area'] < sa['area'] * 0.9
    # 价格新极值 + (斜率衰竭 或 幅度衰竭) + DIF 改善 = 主维度三项
    main = {'价格创新极值': price_new,
            '力度衰竭(斜率/幅度)': slope_weak or amp_weak,
            'DIF极值改善': dif_better}
    aux = {'MACD面积缩小(辅助)': area_less}
    n_main = sum(main.values()); n_aux = sum(aux.values())
    score = n_main + 0.5 * n_aux
    # 缠师第15课铁律：没有趋势没有背驰。趋势背驰≠价格创新极值不可；
    # 价格未创新极值者最多算盘整背驰，不得当趋势一买/一卖。
    established = price_new and n_main >= 2
    is_panzheng = (not price_new) and n_main >= 2   # 盘整背驰标记，另作参考
    conf = ('高' if score >= 3.5 else '中高' if score >= 2.5 else
            '中' if score >= 2 else '低' if score >= 1 else '无')
    return {'成立': established, '盘整背驰': is_panzheng,
            '置信度': conf if established else ('盘整参考' if is_panzheng else '无'),
            '主维度': main, '辅助项': aux, '主维度命中': n_main, '综合分': score,
            '原因': ('' if established else ('价格未创新极值(仅盘整背驰)' if is_panzheng else '力度未衰竭')),
            'A': sa, 'B': sb}

# ---------------- 8. 四类买卖点 ----------------
def _strength(seg):
    """线段力度（用于自动一买/一卖的同向两段比较）。"""
    span = max(seg['start_val'], seg['end_val']) - min(seg['start_val'], seg['end_val'])
    return span / max(1, seg['n_bi'])

def buy_points(zs, segs, bis, bars, dif, hist):
    """一/二/三类买卖点：
    一类：同向线段中，后段创新极值但力度衰竭 + DIF 改善（自动调用 detect_beichi）。
    二类：一类后首次次级别回抽不破一类极点。
    三类：离开中枢后首次回试不破 ZG/ZD（验证回试，防刷屏）。
    """
    pts = []
    if not segs:
        return pts
    # ---------- 一类 / 二类（基于线段背驰） ----------
    one_buy_idx = {}
    for k in range(2, len(segs)):
        s = segs[k]
        prev = segs[k-2]
        if s['dir'] != prev['dir']:
            continue
        segA = (prev['start'], prev['end'])
        segB = (s['start'], s['end'])
        kind = 'bottom' if s['dir'] == 'down' else 'top'
        r = detect_beichi(bars, dif, hist, segA, segB, kind)
        if r['成立']:
            ptype = '一买' if kind == 'bottom' else '一卖'
            val = (r['B']['price'] if r['B'] else s['end_val'])
            # 一类买卖点必须定位到极值所在的真实K线，而非线段终点（否则箭头落错位）
            pday = (r['B']['price_day'] if r['B'] and r['B'].get('price_day') else s['end'])
            pts.append({'type': ptype, 'day': pday, 'val': round(val, 1),
                        'note': f"自动背驰 {r['置信度']} 主{r['主维度命中']}/3 辅{int(r['综合分']-r['主维度命中']>0)}",
                        'conf': r['置信度'], 'si': k})
            one_buy_idx[k] = (ptype, val)
            # 二类：一类后【第一个反向线段】的终点不破一类极点。
            # 一买→先反弹(向上段)→再回抽(向下段)，二买=回抽段的低点，不是反弹高点。
            # 用线段而非笔：笔级回抽太密，会把一买后的第一次小反弹误当二买。
            rev = 'down' if kind == 'bottom' else 'up'
            back = next((x for x in segs[k+1:] if x['dir'] == rev), None)
            if back:
                good = (back['end_val'] > val) if kind == 'bottom' else (back['end_val'] < val)
                # 二类名称必须跟一类方向一致：一买→二买，一卖→二卖。
                # 原来无论一买一卖都写"二买"，把卖点标成买点，方向反了。
                if kind == 'bottom':
                    b2type = '二买' if good else '二买失败'
                    note2 = '一买后首次回抽线段不破前低' if good else '回抽线段破前低，二类不成立'
                else:
                    b2type = '二卖' if good else '二卖失败'
                    note2 = '一卖后首次回抽线段不破前高' if good else '回抽线段破前高，二类不成立'
                pts.append({'type': b2type, 'day': back['end'],
                            'val': round(back['end_val'], 1),
                            'note': note2,
                            'si': back.get('si'),   # 二类自身所在线段
                            'src_si': k})           # 来源一类点所在线段
    # ---------- 三类（基于线段中枢） ----------
    for z in zs:
        after = [s for s in segs if s['si'] > z['ei']]
        for k, s in enumerate(after):
            if s['dir'] == 'up' and s['start_val'] <= z['ZG'] < s['end_val']:
                back = next((x for x in after[k+1:] if x['dir'] == 'down'), None)
                if back and back['end_val'] > z['ZG']:
                    pts.append({'type': '三买', 'day': back['end'], 'val': round(back['end_val'], 1),
                                'zg': z['ZG'], 'note': '离开中枢后首次回试不破ZG,成立'})
                elif back:
                    pts.append({'type': '三买失败', 'day': back['end'], 'val': round(back['end_val'], 1),
                                'zg': z['ZG'], 'note': '回试跌破ZG,三买不成立'})
                else:
                    pts.append({'type': '三买待确认', 'day': s['end'], 'val': round(s['end_val'], 1),
                                'zg': z['ZG'], 'note': '已离开中枢,尚无回试线段'})
            if s['dir'] == 'down' and s['start_val'] >= z['ZD'] > s['end_val']:
                back = next((x for x in after[k+1:] if x['dir'] == 'up'), None)
                if back and back['end_val'] < z['ZD']:
                    pts.append({'type': '三卖', 'day': back['end'], 'val': round(back['end_val'], 1),
                                'zd': z['ZD'], 'note': '离开中枢后首次回抽不破ZD,成立'})
                elif back:
                    pts.append({'type': '三卖失败', 'day': back['end'], 'val': round(back['end_val'], 1),
                                'zd': z['ZD'], 'note': '回抽升破ZD,三卖不成立'})
    # 同一(日期,价位)只能留一条标注：按优先级保留最可信者。
    # 原来只处理"成立 vs 失败/待确认"，漏掉"失败 vs 失败""待确认 vs 失败"，
    # 导致同一价位同时挂"三买失败+二买失败""三买待确认+三卖失败"等矛盾标注。
    priority = {'一买':0,'一卖':0,'二买':1,'二卖':1,'三买':2,'三卖':2,
                '三买待确认':3,'三卖待确认':3,'三买失败':5,'三卖失败':5,
                '二买失败':6,'二卖失败':6}
    pts.sort(key=lambda p: (p['day'][:16], round(p['val'],1), priority.get(p['type'], 9)))
    dedup = []
    for p in pts:
        key = (p['day'][:16], round(p['val'], 1))
        # 同价位已有任意标注：因按优先级排序，留下的就是最高优先级的那条，跳过其余
        if any(q['day'][:16]==key[0] and round(q['val'],1)==key[1] for q in dedup):
            continue
        dedup.append(p)
    return dedup

# ---------------- 9. 区间套 ----------------
def qijiantao(big, small, big_seg, small_kind='bottom'):
    """大级别定背驰段 → 小级别在段时间窗口内找精确买卖点。"""
    i0, i1 = _find_day(big['bars'], big_seg[0]), _find_day(big['bars'], big_seg[1])
    if i0 is None or i1 is None:
        return {'ok': False, '原因': '大级别段时间定位失败'}
    t0, t1 = big['bars'][i0]['day'][:10], big['bars'][i1]['day'][:10]
    sb = small['bars']
    idx = [k for k, b in enumerate(sb) if t0 <= b['day'][:10] <= t1]
    if not idx:
        return {'ok': False, '原因': '小级别无对应区间'}
    lo, hi = idx[0], idx[-1]
    s_dif, s_dea, s_hist = macd([b['c'] for b in sb])
    if small_kind == 'bottom':
        k = min(range(lo, hi+1), key=lambda x: sb[x]['l'])
        px, dv, hv = sb[k]['l'], s_dif[k], s_hist[k]
    else:
        k = max(range(lo, hi+1), key=lambda x: sb[x]['h'])
        px, dv, hv = sb[k]['h'], s_dif[k], s_hist[k]
    return {'ok': True, '大级别段': f'{big_seg[0]}~{big_seg[1]}',
            '小级别窗口': f'{sb[lo]["day"]}~{sb[hi]["day"]}',
            '精确点位': {'day': sb[k]['day'], 'price': round(px, 1), 'DIF': round(dv, 1), '柱': round(hv, 1)},
            '小级别笔数': len(build_bi(fenxing(merge_contain(sb[lo:hi+1]))))}

# ---------------- 10. 汇总 ----------------
def analyze(bars, name=''):
    """单级别完整分析。新增 segs/zs_bi/zs_rel，旧字段全部保留。"""
    m = merge_contain(bars)
    fx = fenxing(m)
    bis = build_bi(fx)
    segs = build_segments(bis)
    zs = build_zhongshu(segs)            # 修正口径：三线段中枢
    zs_bi = _build_zs_from(bis, label='bi')  # 旧口径参考：三笔中枢
    cl = [b['c'] for b in bars]
    dif, dea, hist = macd(cl)
    price = cl[-1] if cl else 0.0
    active_zs, active_pos = nearest_active_zs(zs, price)
    return {'name': name, 'bars': bars, 'm': m, 'fx': fx,
            'bis': bis, 'segs': segs, 'zs': zs, 'zs_bi': zs_bi,
            'zs_rel': zhongshu_relations(zs),
            'active_zs': active_zs, 'active_pos': active_pos, 'price': price,
            'dif': dif, 'dea': dea, 'hist': hist, 'trend': trend_type(zs, price),
            'bp': buy_points(zs, segs, bis, bars, dif, hist)}

if __name__ == '__main__':
    BASE = '/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d77-dc8706604000/'
    for fn, nm, nb in [('cyb_clean.json','日线',10), ('cyb_60m_clean.json','60分钟',12),
                       ('cyb_30m_clean.json','30分钟',14), ('cyb_5m_clean.json','5分钟',12)]:
        a = analyze(load(BASE+fn), nm)
        print(f"\n{'='*66}\n【{nm}】原始{len(a['bars'])} 合并{len(a['m'])} 分型{len(a['fx'])} "
              f"笔{len(a['bis'])} 线段{len(a['segs'])} 中枢{len(a['zs'])} | {a['trend']}")
        print(f"最新 {a['bars'][-1]['day']} 收{a['bars'][-1]['c']:.1f} DIF={a['dif'][-1]:.1f} 柱={a['hist'][-1]:.1f}")
        print('-- 最近线段 --')
        for s in a['segs'][-nb:]:
            print(f"  {s['start'][:16]:>16}→{s['end'][:16]:<16} {'↑' if s['dir']=='up' else '↓'} "
                  f"{s['start_val']:7.1f}→{s['end_val']:7.1f} ({s['n_bi']}笔)")
        print('-- 最近中枢(线段口径) --')
        for z in a['zs'][-4:]:
            flag = ' [升级]' if z['level_up'] else ''
            print(f"  {z['start'][:16]}→{z['end'][:16]} ZD={z['ZD']:7.1f} ZG={z['ZG']:7.1f} "
                  f"GG={z['GG']:7.1f} DD={z['DD']:7.1f} ({z['n_seg']}段){flag}")
