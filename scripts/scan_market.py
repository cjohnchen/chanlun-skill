# -*- coding: utf-8 -*-
"""全市场短线扫描（主板+创业板）：固化法 V1.2。
阶段1 东财列表筛主板60/00+创业板30，剔除科创688/北交所/ST/新股
阶段2 并发拉5分钟K线→今日一买
阶段3 候选拉30分钟→二买(src_si指向一买)+趋势涨/盘
阶段4 实时价→涨幅0-5%+5分价位置
全部用最新实时数据，不读旧缓存。"""
import urllib.request, json, re, sys, time
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
sys.path.insert(0, __import__('os').path.dirname(__import__('os').path.abspath(__file__)))
import chan_core as C

# 动态取当天日期；可用环境变量 SCAN_TODAY 覆盖以便复盘/测试。
import os as _os
TODAY = _os.environ.get('SCAN_TODAY') or datetime.now().strftime('%Y-%m-%d')
HDR = {'User-Agent': 'Mozilla/5.0'}

# ── V1.3 新增三道闸（2026-12-09，治"用一个月前的二买选股"和"低波动股噪声"）──
# 闸D 二买时效：二买之后已经过的交易日数 ≤ N。30分钟级别的二买是短线介入点，
#      超过一周还没发动，说明信号已被后续走势覆盖，不是买点。
MAX_B2_TDAYS = int(_os.environ.get('MAX_B2_TDAYS') or 5)
# 闸E 现价与二买位关系：低于 -3% = 二买已被跌破（信号失效）；
#      高于 +8% = 二买早已兑现走远（该找新买点，不是在本级别追）。
B2_GAP_LO, B2_GAP_HI = -3.0, 8.0
# 闸F 级别与波动匹配：近20日日均振幅 < 2% 的票，5分钟级别全是噪声
#      （实测银行股5分钟K线单根振幅仅0.2%~0.4%，-3%下杀就能凑出"底背驰"），
#      这类标的不能用5分钟下结论。
MIN_AMP = float(_os.environ.get('MIN_AMP') or 2.0)

def get(url, timeout=20):
    return urllib.request.urlopen(urllib.request.Request(url, headers=HDR), timeout=timeout).read()

def market_list():
    """新浪全A列表，筛主板60/00+创业板30，剔除科创/北交/ST/新股。

    新浪接口会随机返回空页（同一页重试又能拿到），原实现一遇空页就 break，
    导致候选从 4400+ 骤降到几百。修复：空页就地重试最多4次；连续3页确实
    为空才判定到末尾；跑两轮取并集补全随机漏页；最后做完整性校验。"""
    hdr = {'User-Agent':'Mozilla/5.0','Referer':'https://finance.sina.com.cn'}
    def fetch_page(pn):
        u = (f'https://vip.stock.finance.sina.com.cn/quotes_service/api/json_v2.php/'
             f'Market_Center.getHQNodeData?page={pn}&num=80&sort=symbol&asc=1'
             f'&node=hs_a&symbol=&_s_r_a=page')
        raw = urllib.request.urlopen(urllib.request.Request(u, headers=hdr), timeout=20).read().decode('gbk','ignore')
        return json.loads(raw) if raw.strip().startswith('[') else []

    def one_round():
        got = {}
        empty_streak = 0
        # 全A约5600只/80≈70页；留到80页确保覆盖末尾
        for pn in range(1, 81):
            d = []
            for attempt in range(4):          # 空页重试最多4次
                try:
                    d = fetch_page(pn)
                    if d: break
                except Exception:
                    d = []
                time.sleep(0.12)
            if not d:
                empty_streak += 1
                if empty_streak >= 3:         # 连续3页确实为空→到末尾
                    break
                continue
            empty_streak = 0
            for x in d:
                sym = x['symbol']; code = sym[2:]; name = x['name']
                if not code.startswith(('60','00','30')): continue
                if code.startswith(('688','689')): continue
                if 'ST' in name.upper() or name.startswith('N') or name.startswith('*'): continue
                got[sym] = {'name': name, 'code': code}
            time.sleep(0.03)
        return got

    out = one_round()
    # 完整性校验：正常主板+创业板约4424只，明显偏少说明仍有漏页→再跑一轮并集补全
    if len(out) < 4300:
        out2 = one_round()
        merged = dict(out); merged.update(out2)
        out = merged
    print('   列表抓取完成:', len(out), '只(主板+创业板)', flush=True)
    if len(out) < 4300:
        print('   ⚠ 数量偏少(正常约4424)，可能仍有接口抖动，请留意', flush=True)
    return out

def fetch_bars(sym, scale, n=1023):
    url = ('https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20t=/CN_MarketDataService.getKLineData'
           f'?symbol={sym}&scale={scale}&ma=no&datalen={n}')
    raw = get(url).decode('utf-8', 'ignore')
    m = re.search(r'\((\[.*\])\)', raw, re.S)
    if not m: raise RuntimeError('K线解析失败')
    d = json.loads(m.group(1))
    return [{'day': x['day'], 'o': float(x['open']), 'h': float(x['high']),
             'l': float(x['low']), 'c': float(x['close'])} for x in d]

def rt_price(sym, fallback):
    """腾讯实时价：字段3现价、32涨跌幅、1名称。"""
    try:
        raw = get('https://qt.gtimg.cn/q=' + sym, timeout=8).decode('gbk', 'ignore')
        f = raw.split('~')
        if len(f) > 32 and f[3] and float(f[3]) > 0:
            return {'price': float(f[3]), 'chg': float(f[32]) if f[32] else 0.0, 'name': f[1]}
    except Exception:
        pass
    return {'price': fallback, 'chg': 0.0, 'name': ''}

def day_amplitude(bars, n=20):
    """从30分钟K线按日聚合，算近 n 个交易日的日均振幅 (高-低)/前日收盘×100。零额外请求。"""
    day = {}
    for b in bars:
        d = b['day'][:10]
        if d not in day:
            day[d] = {'h': b['h'], 'l': b['l'], 'c': b['c']}
        else:
            day[d]['h'] = max(day[d]['h'], b['h'])
            day[d]['l'] = min(day[d]['l'], b['l'])
            day[d]['c'] = b['c']
    ds = sorted(day)
    if len(ds) < 3: return None
    vals = []
    for i in range(max(1, len(ds) - n), len(ds)):
        pc = day[ds[i - 1]]['c']
        if pc <= 0: continue
        vals.append((day[ds[i]]['h'] - day[ds[i]]['l']) / pc * 100)
    return sum(vals) / len(vals) if vals else None

def stage1_find_today_1buy(sym):
    """拉5分钟，找今日一买，返回置信最高者 + 5分中枢/价位置(用实时价)。"""
    bars5 = fetch_bars(sym, 5)
    a5 = C.analyze(bars5, '5分钟')
    bp = [p for p in a5['bp'] if p['type'] == '一买' and p['day'][:10] == TODAY]
    if not bp: return None
    best = max(bp, key=lambda p: {'高':3,'中高':2,'中':1,'低':0}.get(p.get('conf',''),0))
    px_info = rt_price(sym, bars5[-1]['c'])
    px = px_info['price']
    z5 = a5.get('active_zs') or (a5['zs'][-1] if a5.get('zs') else None)
    p5pos = ('内' if z5 and z5['ZD'] <= px <= z5['ZG'] else
             '上' if z5 and px > z5['ZG'] else '下')
    rise = (px - best['val']) / best['val'] * 100
    if rise < 0 or rise > 5: return None
    return {'sym': sym, 'px': px, 'chg': px_info['chg'],
            'buy_day': best['day'][:16], 'buy_val': best['val'], 'conf': best.get('conf',''),
            'rise': round(rise, 1), 'p5pos': p5pos,
            'zs5': [round(z5['ZD'],1), round(z5['ZG'],1)] if z5 else None,
            'bars5': bars5}

def stage2_check_30m(cand):
    """拉30分钟，验证二买(src_si指向一买)+趋势涨/盘。"""
    sym = cand['sym']
    try:
        bars30 = fetch_bars(sym, 30)
        a30 = C.analyze(bars30, '30分钟')
        one_buy_si = {p.get('si') for p in a30['bp'] if p['type'] == '一买'}
        b2 = [p for p in a30['bp'] if p['type']=='二买' and p.get('src_si') in one_buy_si and p['day'][:10] <= TODAY]
        if not b2: return None
        last2 = max(b2, key=lambda p: p['day'])
        px = cand['px']
        # ── 闸D 二买时效 ──
        days = sorted({b['day'][:10] for b in bars30})
        b2d = last2['day'][:10]
        if b2d not in days: return None
        age = len(days) - days.index(b2d) - 1          # 二买之后已经过的交易日数
        if age > MAX_B2_TDAYS: return None
        # ── 闸E 现价距二买位 ──
        gap = (px - last2['val']) / last2['val'] * 100
        if gap < B2_GAP_LO or gap > B2_GAP_HI: return None
        # ── 闸F 日均振幅（级别与波动是否匹配）──
        amp = day_amplitude(bars30, 20)
        if amp is not None and amp < MIN_AMP: return None
        # 趋势：现价 vs 30分最新中枢
        z30 = a30.get('active_zs') or (a30['zs'][-1] if a30.get('zs') else None)
        if not z30: return None
        t30 = '涨' if px > z30['ZG'] else ('跌' if px < z30['ZD'] else '盘')
        if t30 == '跌': return None
        cand.update({'b2_day': last2['day'][:16], 'b2_val': last2['val'], 't30': t30,
                     'b2_age': age, 'b2_gap': round(gap, 1),
                     'amp20': (round(amp, 2) if amp is not None else None),
                     'zs30': [round(z30['ZD'],1), round(z30['ZG'],1)]})
        cand.pop('bars5', None)
        return cand
    except Exception:
        return None

def main():
    t0 = time.time()
    print('[1/3] 拉全市场列表...', flush=True)
    mkt = market_list()
    print('   主板+创业板候选', len(mkt), '只', flush=True)
    print('[2/3] 并发扫描5分钟今日一买...', flush=True)
    cands = []
    with ThreadPoolExecutor(max_workers=16) as ex:
        futs = {ex.submit(stage1_find_today_1buy, sym): sym for sym in mkt}
        for i, f in enumerate(as_completed(futs), 1):
            try:
                r = f.result()
                if r: cands.append(r)
            except Exception:
                pass
            if i % 500 == 0: print('   已扫', i, '/', len(mkt), '命中一买', len(cands), flush=True)
    print('   5分今日一买+涨幅合格:', len(cands), '只', flush=True)
    print('[3/3] 验证30分二买+趋势...', flush=True)
    final = []
    with ThreadPoolExecutor(max_workers=8) as ex:
        futs = {ex.submit(stage2_check_30m, c): c['sym'] for c in cands}
        for f in as_completed(futs):
            r = f.result()
            if r: final.append(r)
    final.sort(key=lambda x: -{'高':3,'中高':2,'中':1,'低':0}.get(x['conf'],0))
    print('   最终符合:', len(final), '只', flush=True)
    print('   %d 只（闸D 二买≤%d交易日 / 闸E 现价距二买%+.0f%%~%+.0f%% / 闸F 日均振幅≥%.1f%%）'%(
        len(final), MAX_B2_TDAYS, B2_GAP_LO, B2_GAP_HI, MIN_AMP), flush=True)
    print('='*70)
    for x in final:
        nm = mkt.get(x['sym'],{}).get('name','')[:6]
        print('%-9s %-6s 价%7.2f(%+.1f%%) 30分%s 二买%s(%.1f) 龄%d日 距%+.1f%% 振幅%.1f%% 5分一买%s(%s) 涨%.1f%% 5分价%s中枢%s'%(
            x['sym'], nm, x['px'], x['chg'], x['t30'], x['b2_day'][5:], x['b2_val'],
            x['b2_age'], x['b2_gap'], (x['amp20'] or 0),
            x['buy_day'][5:], x['conf'], x['rise'], x['p5pos'], x['zs5']))
    json.dump({'final': final, 'count': len(final), 'scan_count': len(mkt)},
              open('/tmp/market_scan.json','w'), ensure_ascii=False, indent=1)
    print('耗时 %.1f 分钟' % ((time.time()-t0)/60), flush=True)

if __name__ == '__main__':
    main()
