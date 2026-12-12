# -*- coding: utf-8 -*-
"""区间套扫描：30分钟三买（V6.1 严格口径）+ 5分钟一买。

V6.1 修正（2026-12-09）：
  1. 修复 chan_core 三买的 si/ei 量纲错配（笔下标 vs 线段下标），
     旧版把中枢内部线段全部当成"中枢之后"，导致三买泛滥且价位离谱。
  2. 三买必须满足：回试低点 > ZG、距 ZG ≤6%、自高点回落 ≤30%、
     中枢 ≤9 段且宽度 ≥2.5%、只取最近 2 个中枢。
  3. 扫描层：用三买自带 ZG（旧版误用 active_zs 的 ZG，两个中枢不同）、
     三买后涨幅 ≤8%、三买龄 ≤15 日、现价仍在 ZG 上方。
  4. 新增日线位次，区分"顺势回调"与"逆势反弹"。
"""
import json, time
from concurrent.futures import ThreadPoolExecutor, as_completed
import chan_core as C
from scan_market import market_list, fetch_bars, rt_price, TODAY
from scan_swing import _turnover, _days_since

MAX_SAN_AGE = 15        # 30分三买距今 <=15 个自然日
MAX_CHASE_SAN = 0.08    # 三买点之后现价涨幅 <=8%（不许追）
MAX_YB_AGE = 3          # 5分一买距今 <=3 天
MAX_CHASE_YB = 0.05     # 5分一买后已涨 <=5%
MIN_STOP, MAX_STOP = 0.01, 0.06
MIN_RR = 1.5
MIN_TURNOVER = 5000     # 万元


def stage_30m(sym):
    """30分：三买成立 + 之后未跌破 ZG + 现价在买点与 ZG 之上 + 未追高。"""
    try:
        bars = fetch_bars(sym, 30, 800)
        if len(bars) < 300:
            return None
        a = C.analyze(bars, '30分钟')
        sans = [p for p in a['bp'] if p['type'] == '三买'
                and _days_since(p['day']) <= MAX_SAN_AGE]
        if not sans:
            return None
        san = max(sans, key=lambda p: p['day'])
        zg = san['zg']                       # 必须用三买自己的 ZG
        info = rt_price(sym, bars[-1]['c'])
        px = info['price']
        if px <= zg:
            return None                      # 已跌回中枢
        if px <= san['val']:
            return None                      # 已跌破买点
        chase = px / san['val'] - 1
        if chase > MAX_CHASE_SAN:
            return None                      # 买点之后已涨太多，追高
        after = [b for b in bars if b['day'] >= san['day']]
        if not after:
            return None
        low_after = min(b['l'] for b in after)
        if low_after < zg * 0.995:
            return None                      # 三买后跌破 ZG，结构作废
        return {'sym': sym, 'px': px, 'chg': info['chg'],
                'san_day': san['day'][:16], 'san_val': round(san['val'], 2),
                'san_zg': round(zg, 2), 'san_pending': bool(san.get('pending')),
                'san_dist': san.get('dist_zg'), 'san_drop': san.get('drop'),
                'san_nseg': san.get('n_seg'), 'san_width': san.get('width'),
                'san_age': _days_since(san['day']),
                'chase_san': round(chase * 100, 1),
                'low_after': round(low_after, 2)}
    except Exception:
        return None


def stage_5m(cand):
    """5分：今日(或近3日)一买 + 未破低点 + 未追高 + 赔率。"""
    sym = cand['sym']
    try:
        bars = fetch_bars(sym, 5, 900)
        if len(bars) < 400:
            return None
        a = C.analyze(bars, '5分钟')
        ybs = [p for p in a['bp'] if p['type'] == '一买'
               and _days_since(p['day']) <= MAX_YB_AGE]
        if not ybs:
            return None
        best = max(ybs, key=lambda p: ({'高': 3, '中高': 2, '中': 1}.get(p.get('conf', ''), 0),
                                       p['day']))
        px = cand['px']
        if px <= best['val']:
            return None
        if px > best['val'] * (1 + MAX_CHASE_YB):
            return None
        amt = _turnover(sym)
        if amt < MIN_TURNOVER:
            return None
        zg30 = cand['san_zg']
        stop = max(best['val'] * 0.985, zg30 * 0.985)
        if not (stop < px):
            return None
        sp = (px - stop) / px
        if not (MIN_STOP <= sp <= MAX_STOP):
            return None
        high60 = max(b['h'] for b in bars[-240:]) if len(bars) >= 240 else max(b['h'] for b in bars)
        tgt = high60 if high60 <= px * 1.25 else px * 1.10
        rr = (tgt - px) / (px - stop)
        if rr < MIN_RR:
            return None
        cand.update({'name': rt_price(sym, 0).get('name', ''),
                     'yb_day': best['day'][:16], 'yb_val': round(best['val'], 2),
                     'yb_conf': best.get('conf', ''),
                     'chase_yb': round((px / best['val'] - 1) * 100, 1),
                     'turnover': round(amt / 10000, 1),
                     'stop': round(stop, 2), 'target': round(tgt, 2),
                     'stop_pct': round(sp * 100, 1), 'rr': round(rr, 2)})
        return cand
    except Exception:
        return None


def daily_pos(sym, px):
    """日线位次：above/in/below，用于区分顺势与逆势。"""
    try:
        bars = fetch_bars(sym, 240, 400)
        a = C.analyze(bars, '日线')
        z = a.get('active_zs')
        if not z:
            return {'pos': '?', 'zg': None, 'zd': None}
        pos = 'above' if px > z['ZG'] else ('in' if px >= z['ZD'] else 'below')
        return {'pos': pos, 'zg': round(z['ZG'], 2), 'zd': round(z['ZD'], 2),
                'n_seg': z['n_seg']}
    except Exception:
        return {'pos': '?', 'zg': None, 'zd': None}


def main():
    t0 = time.time()
    mkt = market_list()
    print('   30分三买初筛（严格口径）...', flush=True)
    c30 = []
    with ThreadPoolExecutor(max_workers=22) as ex:
        futs = {ex.submit(stage_30m, s): s for s in mkt}
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            if r:
                c30.append(r)
            if i % 500 == 0:
                print(f'      {i}/{len(mkt)}  30分三买 {len(c30)}  {time.time()-t0:.0f}s', flush=True)
    print(f'   30分三买成立 {len(c30)} 只', flush=True)
    json.dump(c30, open('/tmp/interval_30m.json', 'w'), ensure_ascii=False, indent=1)

    final = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(stage_5m, c): c for c in c30}
        for f in as_completed(futs):
            r = f.result()
            if r:
                final.append(r)
    print(f'   5分一买叠加通过 {len(final)} 只', flush=True)

    # 日线位次（数量已少，串行成本可忽略）
    for x in final:
        d = daily_pos(x['sym'], x['px'])
        x.update({'d_pos': d['pos'], 'd_zg': d['zg'], 'd_zd': d['zd']})
    final.sort(key=lambda x: -x['rr'])
    json.dump({'final': final, 'c30': len(c30), 'scan': len(mkt), 'date': TODAY},
              open('/tmp/interval_scan.json', 'w'), ensure_ascii=False, indent=1)
    print(f'   完成  耗时 {time.time()-t0:.0f}s', flush=True)
    for x in final:
        print(f"{x['sym']} {x['name']:<6} {x['px']:>7.2f} 三买{x['san_val']}@ZG{x['san_zg']}"
              f"({x['san_dist']}%) {x['san_day'][5:10]}{'*' if x['san_pending'] else ''} "
              f"5分一买{x['yb_val']} 追{x['chase_san']}% 损{x['stop']} 标{x['target']} "
              f"赔{x['rr']} 日线{x['d_pos']}")


if __name__ == '__main__':
    main()
