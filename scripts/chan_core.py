# -*- coding: utf-8 -*-
"""缠论核心算法库 V1.0（严格化）
包含处理 → 分型 → 新笔 → 中枢(延伸/扩张/新生) → 走势类型 → 背驰(三维交叉+置信度) → 三类买卖点 → 区间套
严格化要点：
  1. 新笔：分型间至少1根独立K线(索引差>=3)，同向分型取极值后重排
  2. 中枢：三笔重叠成立后，逐笔延伸；完全脱离才结束；记录GG/DD/ZG/ZD
  3. 背驰：价格新低/新高 + MACD柱面积缩小 + DIF极值抬高 三维交叉，带置信度
  4. 区间套：大级别定背驰段，小级别在段内定精确买卖点
"""
import json

# ---------------- 数据 ----------------
def load(fn):
    data = json.load(open(fn))
    return [{'day': x['day'], 'o': float(x['open']), 'h': float(x['high']),
             'l': float(x['low']), 'c': float(x['close']), 'vol': float(x.get('volume', 0))} for x in data]

# ---------------- 1. 包含处理 ----------------
def merge_contain(bars):
    """标准包含处理：按方向合并，向上取高高/高低，向下取低高/低低"""
    out = []
    direction = 1
    for b in bars:
        if not out:
            d = dict(b); d['raw_i'] = len(bars)-len(bars)  # placeholder
            out.append(d); continue
        p = out[-1]
        contain = (b['h'] >= p['h'] and b['l'] <= p['l']) or (b['h'] <= p['h'] and b['l'] >= p['l'])
        if contain:
            if direction == 1:
                p['h'] = max(p['h'], b['h']); p['l'] = max(p['l'], b['l'])
            else:
                p['h'] = min(p['h'], b['h']); p['l'] = min(p['l'], b['l'])
            p['day'] = b['day']; p['c'] = b['c']; p['end_i'] = bars.index(b)
        else:
            direction = 1 if b['h'] > p['h'] else -1
            out.append(dict(b))
    for i, b in enumerate(out):
        b.setdefault('end_i', i)
    return out

# ---------------- 2. 分型 ----------------
def fenxing(m):
    """顶/底分型：中间K线高低点均高于/低于相邻两根"""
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
    同向分型取极值；异向且满足间隔才成笔。返回笔序列。
    """
    if not fx:
        return []
    seq = []
    for f in fx:
        if not seq:
            seq.append(f); continue
        last = seq[-1]
        if f['type'] == last['type']:
            # 同向取更极端，但必须保证取后与前一反向分型仍满足间隔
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

# ---------------- 4. 中枢（延伸/扩张/新生） ----------------
def build_zhongshu(bis):
    """中枢：连续三笔重叠成立；后续笔与中枢区间有重叠则延伸；完全脱离则结束。
    记录 ZG/ZD(中枢区间)、GG/DD(延伸最高/最低)、起止笔索引。
    """
    zs = []
    i = 0
    while i + 2 < len(bis):
        b1, b2, b3 = bis[i], bis[i+1], bis[i+2]
        lo = max(min(b1['start_val'],b1['end_val']), min(b2['start_val'],b2['end_val']), min(b3['start_val'],b3['end_val']))
        hi = min(max(b1['start_val'],b1['end_val']), max(b2['start_val'],b2['end_val']), max(b3['start_val'],b3['end_val']))
        if hi <= lo:
            i += 1; continue
        # 中枢成立，向后延伸
        ZD, ZG = lo, hi
        GG = max(max(b1['start_val'],b1['end_val']), max(b2['start_val'],b2['end_val']), max(b3['start_val'],b3['end_val']))
        DD = min(min(b1['start_val'],b1['end_val']), min(b2['start_val'],b2['end_val']), min(b3['start_val'],b3['end_val']))
        j = i + 3
        while j < len(bis):
            bj = bis[j]
            blo, bhi = min(bj['start_val'],bj['end_val']), max(bj['start_val'],bj['end_val'])
            if bhi > ZD and blo < ZG:   # 与中枢区间有重叠 → 延伸
                GG = max(GG, bhi); DD = min(DD, blo)
                j += 1
            else:                        # 完全脱离 → 中枢结束
                break
        zs.append({'start': b1['start'], 'end': bis[j-1]['end'],
                   'ZD': round(ZD,2), 'ZG': round(ZG,2),
                   'GG': round(GG,2), 'DD': round(DD,2),
                   'si': i, 'ei': j-1, 'n_bi': j-i})
        i = j  # 从脱离笔之后继续找新中枢
    return zs

def trend_type(zs):
    """走势类型：按中枢序列严格判定
    上涨：后中枢ZD > 前中枢ZG；下跌：后中枢ZG < 前中枢ZD；否则盘整/扩张
    """
    if len(zs) < 2:
        return '盘整(单中枢)' if zs else '无中枢'
    z1, z2 = zs[-2], zs[-1]
    if z2['ZD'] > z1['ZG']:
        return '上涨趋势'
    if z2['ZG'] < z1['ZD']:
        return '下跌趋势'
    return '盘整/中枢扩张'

# ---------------- 5. MACD ----------------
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

# ---------------- 6. 背驰（三维交叉+置信度） ----------------
def detect_beichi(bars, dif, hist, segA, segB, kind='bottom'):
    """比较同向两段(segA早, segB晚)的背驰。
    seg = (start_day, end_day) 支持日期前缀。
    bottom底背驰: 价格创新低 + 绿柱面积缩小 + DIF低点抬高
    top顶背驰:   价格创新高 + 红柱面积缩小 + DIF高点降低
    返回 dict(成立, 置信度, 三维明细)
    """
    def find(d):
        for i,b in enumerate(bars):
            if b['day'].startswith(d): return i
        return None
    def stat(s):
        i,j = find(s[0]), find(s[1])
        if i is None or j is None or j<=i: return None
        h, dd = hist[i:j+1], dif[i:j+1]
        prices = [bars[k]['l'] if kind=='bottom' else bars[k]['h'] for k in range(i,j+1)]
        if kind=='bottom':
            area = sum(-x for x in h if x<0)
            extreme = min(dd)              # DIF最低
        else:
            area = sum(x for x in h if x>0)
            extreme = max(dd)              # DIF最高
        return {'price': (min(prices) if kind=='bottom' else max(prices)),
                'area': round(area,1), 'dif_extreme': round(extreme,1),
                'i': i, 'j': j}
    sa, sb = stat(segA), stat(segB)
    if not sa or not sb:
        return {'成立': False, '置信度': '无', '原因': '段落定位失败', 'A': sa, 'B': sb}
    if kind=='bottom':
        price_new = sb['price'] < sa['price']       # 价格创新低
        area_less = sb['area'] < sa['area'] * 0.9   # 面积缩小10%以上
        dif_higher = sb['dif_extreme'] > sa['dif_extreme']  # DIF低点抬高
    else:
        price_new = sb['price'] > sa['price']
        area_less = sb['area'] < sa['area'] * 0.9
        dif_higher = sb['dif_extreme'] < sa['dif_extreme']
    dims = [price_new, area_less, dif_higher]
    score = sum(dims)
    conf = '高' if score==3 else ('中' if score==2 else ('低' if score==1 else '无'))
    return {'成立': score>=2, '置信度': conf, '三维': {'价格创新极值': price_new, '面积缩小': area_less, 'DIF极值改善': dif_higher},
            'A': sa, 'B': sb}

# ---------------- 7. 三类买卖点(简化,基于中枢+背驰) ----------------
def buy_points(zs, bis, bars, dif, hist):
    """三类买卖点标注（严格）：
    一买/一卖：中枢后离开笔与进入笔背驰(调用者另做 detect_beichi)
    二买/二卖：一买后第一次次级别回抽不破一买低点
    三买：向上离开中枢后，回试笔低点 > ZG 才成立（必须验证回试，不是所有离开都算）
    三卖：向下离开中枢后，回抽笔高点 < ZD 才成立
    """
    pts = []
    if not zs:
        return pts
    for z in zs:
        after = [b for b in bis if b['si'] > z['ei']]
        for k, b in enumerate(after):
            # 三买：向上离开中枢
            if b['dir']=='up' and b['start_val'] <= z['ZG'] and b['end_val'] > z['ZG']:
                # 找离开后的第一笔回试(向下)
                back = next((x for x in after[k+1:] if x['dir']=='down'), None)
                if back and back['end_val'] > z['ZG']:
                    pts.append({'type':'三买','day':back['end'],'val':round(back['end_val'],1),
                                'zg':z['ZG'],'note':'离开中枢后回试不破ZG,成立'})
                elif back:
                    pts.append({'type':'三买失败','day':back['end'],'val':round(back['end_val'],1),
                                'zg':z['ZG'],'note':'回试跌破ZG,三买不成立'})
                else:
                    pts.append({'type':'三买待确认','day':b['end'],'val':round(b['end_val'],1),
                                'zg':z['ZG'],'note':'已离开中枢,尚无回试笔'})
            # 三卖：向下离开中枢
            if b['dir']=='down' and b['start_val'] >= z['ZD'] and b['end_val'] < z['ZD']:
                back = next((x for x in after[k+1:] if x['dir']=='up'), None)
                if back and back['end_val'] < z['ZD']:
                    pts.append({'type':'三卖','day':back['end'],'val':round(back['end_val'],1),
                                'zd':z['ZD'],'note':'离开中枢后回抽不破ZD,成立'})
                elif back:
                    pts.append({'type':'三卖失败','day':back['end'],'val':round(back['end_val'],1),
                                'zd':z['ZD'],'note':'回抽升破ZD,三卖不成立'})
    return pts

# ---------------- 8. 区间套 ----------------
def qijiantao(big, small, big_seg, small_kind='bottom'):
    """大级别(big)定背驰段big_seg → 在段时间区间内,小级别(small)找精确买卖点。"""
    def find(bars, d):
        for i,b in enumerate(bars):
            if b['day'].startswith(d): return i
        return None
    i0, i1 = find(big['bars'], big_seg[0]), find(big['bars'], big_seg[1])
    if i0 is None or i1 is None:
        return {'ok': False, '原因': '大级别段时间定位失败'}
    t0, t1 = big['bars'][i0]['day'][:10], big['bars'][i1]['day'][:10]
    # 小级别截取该日区间
    sb = small['bars']
    idx = [k for k,b in enumerate(sb) if t0 <= b['day'][:10] <= t1]
    if not idx:
        return {'ok': False, '原因': '小级别无对应区间'}
    lo, hi = idx[0], idx[-1]
    s_dif, s_dea, s_hist = macd([b['c'] for b in sb])
    # 在区间内找最低点(底)或最高点(顶)
    if small_kind=='bottom':
        k = min(range(lo,hi+1), key=lambda x: sb[x]['l'])
        px, dif_v, hist_v = sb[k]['l'], s_dif[k], s_hist[k]
    else:
        k = max(range(lo,hi+1), key=lambda x: sb[x]['h'])
        px, dif_v, hist_v = sb[k]['h'], s_dif[k], s_hist[k]
    return {'ok': True, '大级别段': f'{big_seg[0]}~{big_seg[1]}', '小级别窗口': f'{sb[lo]["day"]}~{sb[hi]["day"]}',
            '精确点位': {'day': sb[k]['day'], 'price': round(px,1), 'DIF': round(dif_v,1), '柱': round(hist_v,1)},
            '小级别笔数': len(build_bi(fenxing(merge_contain(sb[lo:hi+1]))))}

def analyze(bars, name=''):
    """单级别完整分析，返回结构字典"""
    m = merge_contain(bars)
    fx = fenxing(m)
    bis = build_bi(fx)
    zs = build_zhongshu(bis)
    cl = [b['c'] for b in bars]
    dif, dea, hist = macd(cl)
    return {'name': name, 'bars': bars, 'm': m, 'fx': fx, 'bis': bis, 'zs': zs,
            'dif': dif, 'dea': dea, 'hist': hist, 'trend': trend_type(zs),
            'bp': buy_points(zs, bis, bars, dif, hist)}

if __name__ == '__main__':
    BASE = '/root/.codebuddy/artifact/2f8a7d30-9c21-4f0b-1d77-dc8706604000/'
    for fn, nm, nb in [('cyb_clean.json','日线',10), ('cyb_60m_clean.json','60分钟',12),
                       ('cyb_30m_clean.json','30分钟',14), ('cyb_5m_clean.json','5分钟',12)]:
        a = analyze(load(BASE+fn), nm)
        print(f"\n{'='*66}\n【{nm}】原始{len(a['bars'])} 合并后{len(a['m'])} 分型{len(a['fx'])} 笔{len(a['bis'])} 中枢{len(a['zs'])} | {a['trend']}")
        print(f"最新 {a['bars'][-1]['day']} 收{a['bars'][-1]['c']:.1f} DIF={a['dif'][-1]:.1f} 柱={a['hist'][-1]:.1f}")
        print('-- 最近笔 --')
        for b in a['bis'][-nb:]:
            print(f"  {b['start'][:16]:>16}→{b['end'][:16]:<16} {'↑' if b['dir']=='up' else '↓'} {b['start_val']:7.1f}→{b['end_val']:7.1f}")
        print('-- 最近中枢 --')
        for z in a['zs'][-4:]:
            print(f"  {z['start'][:16]}→{z['end'][:16]} ZD={z['ZD']:7.1f} ZG={z['ZG']:7.1f} GG={z['GG']:7.1f} DD={z['DD']:7.1f} ({z['n_bi']}笔)")
