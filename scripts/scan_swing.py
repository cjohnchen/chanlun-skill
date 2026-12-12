# -*- coding: utf-8 -*-
"""波段扫描：日线定方向 + 30分钟定买点，输出带止损/目标/赔率的名单。

与 scan_market.py(当日5分一买)互补，本脚本回答"未来 5-20 个交易日能做的"。
硬条件：
  日线  中枢结束 <=180 天；现价在 ZG 上方 2%~28%；90 日内有三买动作；股价 >=3 元
  30分  不破 30分 ZD；买点距今 <=10 个交易日且未追高(<=8%)；成交额 >=5000 万
  赔率  目标取近 60 日高点(贴近则按 10% 外推)，(目标-现价)/(现价-止损) >= 1.8
"""
import json, time, urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
import chan_core as C
from scan_market import market_list, fetch_bars, rt_price, TODAY

MIN_RR = 1.8
MIN_STOP_PCT, MAX_STOP_PCT = 0.02, 0.07
MIN_ABOVE_ZG, MAX_ABOVE_ZG = 0.02, 0.28
MIN_PRICE = 3.0
MAX_ZS_AGE_DAYS = 180
MIN_TURNOVER_WAN = 5000
MAX_BP_AGE_DAYS = 14
MAX_CHASE = 0.08


def _days_since(day):
    from datetime import datetime
    try:
        return (datetime.strptime(TODAY, '%Y-%m-%d') -
                datetime.strptime(day[:10], '%Y-%m-%d')).days
    except Exception:
        return 9999


def _turnover(sym):
    """腾讯接口 f[37] = 成交额(万元)。"""
    try:
        raw = urllib.request.urlopen(urllib.request.Request(
            'https://qt.gtimg.cn/q=' + sym,
            headers={'User-Agent': 'Mozilla/5.0'}), timeout=8).read().decode('gbk', 'ignore')
        f = raw.split('~')
        return float(f[37]) if len(f) > 37 and f[37] else 0.0
    except Exception:
        return 0.0


def stage_daily(sym):
    try:
        bars = fetch_bars(sym, 240, 1023)
        if len(bars) < 300:
            return None
        a = C.analyze(bars, '日线')
        z = a.get('active_zs')
        if not z:
            return None
        info = rt_price(sym, bars[-1]['c'])
        px = info['price']
        if px < MIN_PRICE:
            return None
        if _days_since(z.get('end', '')) > MAX_ZS_AGE_DAYS:
            return None          # 中枢太陈旧：所谓"上方"只是深跌反弹
        above = (px - z['ZG']) / z['ZG']
        if not (MIN_ABOVE_ZG <= above <= MAX_ABOVE_ZG):
            return None
        high60 = max(b['h'] for b in bars[-60:])
        # 60日高点距现价 [-4%, +25%]：太远=深跌反弹(不是突破)，太近=创新高走外推
        if not (1.04 <= high60 / px <= 1.25):
            return None
        acts = [p for p in a['bp'] if p['type'].startswith('三买')
                and '失败' not in p['type'] and _days_since(p['day']) <= 90]
        if not acts:
            return None
        act = max(acts, key=lambda p: p['day'])
        return {'sym': sym, 'px': px, 'chg': info['chg'],
                'zs_d': [round(z['ZD'], 2), round(z['ZG'], 2)],
                'zs_d_end': z.get('end', '')[:10], 'gg_d': round(z['GG'], 2),
                'above_zg': round(above * 100, 1), 'high60': round(high60, 2),
                'd_act': act['type'], 'd_act_day': act['day'][:10],
                'd_act_val': round(act['val'], 2)}
    except Exception:
        return None


def stage_intra(cand):
    sym = cand['sym']
    try:
        bars = fetch_bars(sym, 30, 1023)
        if len(bars) < 200:
            return None
        a = C.analyze(bars, '30分钟')
        z = a.get('active_zs')
        if not z:
            return None
        px = cand['px']
        if px < z['ZD']:
            return None
        amt = _turnover(sym)
        if amt < MIN_TURNOVER_WAN:
            return None
        bps = [p for p in a['bp'] if p['type'] in ('一买', '二买', '三买')
               and '失败' not in p['type'] and _days_since(p['day']) <= MAX_BP_AGE_DAYS]
        if not bps:
            return None
        last = max(bps, key=lambda p: p['day'])
        if px > last['val'] * (1 + MAX_CHASE):
            return None                      # 买点之后已涨太多，追高
        stop = max(z['ZD'], last['val'] * 0.98)
        if not (stop < px):
            return None
        stop_pct = (px - stop) / px
        if not (MIN_STOP_PCT <= stop_pct <= MAX_STOP_PCT):
            return None
        hi = cand['high60']
        if hi > px * 1.04:
            target, tmode = hi, '60日高点'
        else:
            target, tmode = px * 1.10, '新高外推10%'
        rr = (target - px) / (px - stop)
        if rr < MIN_RR:
            return None
        t30 = '涨' if px > z['ZG'] else '盘'
        cand.update({'name': rt_price(sym, 0).get('name', ''), 't30': t30,
                     'zs30': [round(z['ZD'], 2), round(z['ZG'], 2)],
                     'bp_type': last['type'], 'bp_day': last['day'][:16],
                     'bp_val': round(last['val'], 2), 'bp_conf': last.get('conf', ''),
                     'turnover': round(amt / 10000, 1),
                     'stop': round(stop, 2), 'target': round(target, 2),
                     'tmode': tmode, 'stop_pct': round(stop_pct * 100, 1),
                     'rr': round(rr, 2)})
        return cand
    except Exception:
        return None


def main():
    t0 = time.time()
    mkt = market_list()
    print('   日线初筛中...', flush=True)
    daily = []
    with ThreadPoolExecutor(max_workers=24) as ex:
        futs = {ex.submit(stage_daily, s): s for s in mkt}
        for i, f in enumerate(as_completed(futs), 1):
            r = f.result()
            if r:
                daily.append(r)
            if i % 500 == 0:
                print(f'      {i}/{len(mkt)}  候选 {len(daily)}  {time.time()-t0:.0f}s', flush=True)
    print(f'   日线通过 {len(daily)} 只', flush=True)
    json.dump(daily, open('/tmp/swing_daily.json', 'w'), ensure_ascii=False, indent=1)

    final = []
    with ThreadPoolExecutor(max_workers=10) as ex:
        futs = {ex.submit(stage_intra, c): c for c in daily}
        for f in as_completed(futs):
            r = f.result()
            if r:
                final.append(r)
    final.sort(key=lambda x: -x['rr'])
    print(f'   30分复核通过 {len(final)} 只', flush=True)
    json.dump({'final': final, 'count': len(final), 'daily_pass': len(daily),
               'scan_count': len(mkt), 'date': TODAY},
              open('/tmp/swing_scan.json', 'w'), ensure_ascii=False, indent=1)
    print(f'   耗时 {time.time()-t0:.0f}s', flush=True)
    for x in final:
        print(f"{x['sym']} {x['name']:<6} {x['px']:>7.2f} 额{x['turnover']:>6.1f}亿 "
              f"ZG{x['zs_d'][1]:>6.2f} 高{x['above_zg']:>5.1f}% | {x['bp_type']}{x['bp_val']} "
              f"{x['bp_day'][5:]} 追{(x['px']/x['bp_val']-1)*100:>4.1f}% "
              f"| 损{x['stop']:>6.2f}(-{x['stop_pct']}%) 标{x['target']:>7.2f} 赔{x['rr']}")


if __name__ == '__main__':
    main()
