#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""缠论多级别结构分析 主入口
用法:
  python3 chanlun.py fetch <代码>                    # 拉取日/60/30/5m数据
  python3 chanlun.py analyze <代码> [--level 30分钟]  # 单级别/全级别结构分析
  python3 chanlun.py beichi <代码> --seg-a A起点,A终点 --seg-b B起点,B终点 --level 30分钟 --kind bottom
  python3 chanlun.py qijiantao <代码> --seg A起点,A终点 --kind bottom
  python3 chanlun.py report <代码>                   # 一键四级别完整报告
  python3 chanlun.py draw <代码> [--level 30分钟] [--start 日期] [--mark 类型|时间|价|说明] [--beichi 起点|终点|文字]
                                                    # 画结构图：中枢/笔/买卖点/背驰段/趋势
代码格式: sz399006 / sh600519 / 600519(自动判断)
"""
import sys, os, re, json, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chan_core import *

CACHE = os.path.expanduser('~/.codebuddy/skills/chanlun/cache')
os.makedirs(CACHE, exist_ok=True)

SCALES = {'日线': 240, '60分钟': 60, '30分钟': 30, '5分钟': 5}

def normalize_code(code):
    c = code.strip().lower()
    if c.startswith(('sh','sz','bj')):
        return c, c[:2]
    if c.startswith(('6','9')):
        return 'sh'+c, 'sh'
    if c.startswith(('0','3')):
        return 'sz'+c, 'sz'
    if c.startswith(('8','4')):
        return 'bj'+c, 'bj'
    return 'sh'+c, 'sh'

def fetch(code, scale, datalen=1023):
    sym, _ = normalize_code(code)
    url = ('https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20t=/CN_MarketDataService.getKLineData'
           f'?symbol={sym}&scale={scale}&ma=no&datalen={datalen}')
    req = urllib.request.Request(url, headers={'User-Agent':'Mozilla/5.0'})
    raw = urllib.request.urlopen(req, timeout=40).read().decode('utf-8', 'ignore')
    m = re.search(r'\((\[.*\])\)', raw, re.S)
    if not m:
        raise RuntimeError(f'数据解析失败: {raw[:100]}')
    data = json.loads(m.group(1))
    key = re.sub(r'[^a-zA-Z0-9]', '_', sym) + '_' + str(scale) + '.json'
    path = os.path.join(CACHE, key)
    json.dump(data, open(path, 'w'))
    return path, data

def load_cached(code, scale):
    sym, _ = normalize_code(code)
    key = re.sub(r'[^a-zA-Z0-9]', '_', sym) + '_' + str(scale) + '.json'
    path = os.path.join(CACHE, key)
    if not os.path.exists(path):
        return fetch(code, scale)[1]
    return json.load(open(path))

def realtime_price(code, fallback=None):
    """取实时价（腾讯 qt.gtimg.cn）：字段3=现价、30=时间、32=涨跌幅。
    用于趋势判定与当前价显示，避免用缓存K线最后一根收盘（可能过时一整天）。
    失败时回退 fallback（缓存收盘价），保证离线/接口异常仍可运行。"""
    sym, _ = normalize_code(code)
    try:
        req = urllib.request.Request('https://qt.gtimg.cn/q=' + sym,
                                     headers={'User-Agent':'Mozilla/5.0'})
        raw = urllib.request.urlopen(req, timeout=8).read().decode('gbk', 'ignore')
        f = raw.split('~')
        if len(f) > 32 and f[3] and float(f[3]) > 0:
            return {'price': float(f[3]), 'time': f[30], 'chg': float(f[32]) if f[32] else 0.0,
                    'name': f[1], 'src': 'realtime'}
    except Exception:
        pass
    return {'price': fallback, 'time': '', 'chg': 0.0, 'name': '', 'src': 'cache'}

def get_analysis(code, level=None, refresh=False):
    levels = [level] if level else list(SCALES.keys())
    out = {}
    for lv in levels:
        if refresh:
            data = fetch(code, SCALES[lv])[1]
        else:
            data = load_cached(code, SCALES[lv])
        bars = [{'day':x['day'],'o':float(x['open']),'h':float(x['high']),
                 'l':float(x['low']),'c':float(x['close']),'vol':float(x.get('volume',0))} for x in data]
        out[lv] = analyze(bars, lv)
    return out

def trend_30m(A, price=None):
    """呈现层口径：趋势只按30分钟级别定，且只归 涨/跌/盘 三分类。
    判据：现价（默认实时价）相对30分有效中枢（无则用最新中枢）——
      价 > ZG → 涨；价 < ZD → 跌；价在区间内 → 盘。
    price 缺省时回退 A['30分钟']['price']（缓存收盘），保证单测/离线可用。
    不修改 core.analyze 的 trend 字段，仅在输出层统一口径。"""
    a = A.get('30分钟')
    if a is None:
        return '盘'
    z = a.get('active_zs') or (a['zs'][-1] if a.get('zs') else None)
    if z is None:
        return '盘'
    px = price if price is not None else a['price']
    if px > z['ZG']:
        return '涨'
    if px < z['ZD']:
        return '跌'
    return '盘'

def show_structure(a, n_bi=12, trend_label=None):
    up = sum(1 for z in a['zs'] if z.get('level_up'))
    t = trend_label if trend_label is not None else a['trend']
    print(f"\n{'='*68}")
    print(f"【{a['name']}】{len(a['bars'])}根 | 笔{len(a['bis'])} 线段{len(a['segs'])} "
          f"中枢{len(a['zs'])}(线段口径){f' 升级{up}' if up else ''} | {t}")
    print('='*68)
    print(f"最新 {a['bars'][-1]['day']} 收{a['bars'][-1]['c']:.1f} DIF={a['dif'][-1]:.1f} DEA={a['dea'][-1]:.1f} 柱={a['hist'][-1]:.1f}")
    print('-- 最近线段 --')
    for s in a['segs'][-n_bi:]:
        print(f"  {s['start'][:16]:>16}→{s['end'][:16]:<16} {'↑' if s['dir']=='up' else '↓'} "
              f"{s['start_val']:7.1f}→{s['end_val']:7.1f} ({s['n_bi']}笔)")
    print('-- 最近中枢(线段口径) --')
    for z in a['zs'][-4:]:
        flag = ' [≥9段升级]' if z.get('level_up') else ''
        print(f"  {z['start'][:16]}→{z['end'][:16]} ZD={z['ZD']:7.1f} ZG={z['ZG']:7.1f} "
              f"GG={z['GG']:7.1f} DD={z['DD']:7.1f} ({z['n_seg']}段){flag}")
    if a['bp']:
        print('-- 买卖点(自动一/二/三类) --')
        for p in a['bp'][-8:]:
            print(f"  {p['type']} {p['day']} 价{p['val']} {p['note']}")

def cmd_fetch(args):
    code = args[0]
    for nm, sc in SCALES.items():
        p, d = fetch(code, sc)
        print(f'{nm}: {len(d)}根 {d[0]["day"]} → {d[-1]["day"]}  {p}')

def cmd_analyze(args):
    code = args[0]
    level = None
    if '--level' in args:
        level = args[args.index('--level')+1]
    refresh = '--refresh' in args
    A = get_analysis(code, level, refresh)
    A_all = A if '30分钟' in A else get_analysis(code, '30分钟', refresh)
    px_info = realtime_price(code, A_all.get('30分钟', {}).get('price'))
    t30 = trend_30m(A_all, px_info['price'])
    src = '实时' if px_info['src'] == 'realtime' else '缓存收盘(实时接口失败)'
    print(f'[价格来源] {src} {px_info["price"]:.2f}'
          + (f' ({px_info["time"][:12]})' if px_info['time'] else ''))
    for lv, a in A.items():
        show_structure(a, trend_label=f'趋势(30分定):{t30}')

def cmd_beichi(args):
    code = args[0]
    def getopt(k): return args[args.index(k)+1] if k in args else None
    sa, sb = getopt('--seg-a'), getopt('--seg-b')
    level = getopt('--level') or '30分钟'
    kind = getopt('--kind') or 'bottom'
    A = get_analysis(code, level)
    a = A[level]
    segA = tuple(sa.split(',')); segB = tuple(sb.split(','))
    r = detect_beichi(a['bars'], a['dif'], a['hist'], segA, segB, kind)
    print(f"\n【{level} {('底' if kind=='bottom' else '顶')}背驰判定】")
    print(f"成立={r['成立']}  置信度={r['置信度']}  主维度{r.get('主维度命中')}/3 综合分{r.get('综合分')}")
    print(f"  主维度(走势力度): {r['主维度']}")
    print(f"  辅助项(MACD降权): {r['辅助项']}")
    if r.get('A') and r.get('B'):
        for tag, s in [('段A', r['A']), ('段B', r['B'])]:
            print(f"  {tag}: 极值{s['price']:.1f} 幅度{s['amplitude']*100:.1f}% "
                  f"时长{s['duration']}根 斜率{s['slope']:.5f} "
                  f"MACD面积{s['area']}(辅) DIF极值{s['dif_extreme']:.1f}")

def cmd_qijiantao(args):
    code = args[0]
    def getopt(k): return args[args.index(k)+1] if k in args else None
    seg = tuple(getopt('--seg').split(','))
    big_lv = getopt('--big') or '30分钟'
    small_lv = getopt('--small') or '5分钟'
    kind = getopt('--kind') or 'bottom'
    A = get_analysis(code)
    q = qijiantao(A[big_lv], A[small_lv], seg, kind)
    print(f"\n【区间套 {big_lv}→{small_lv}】")
    print(q)

def cmd_report(args):
    code = args[0]
    A = get_analysis(code)
    px_info = realtime_price(code, A['日线']['bars'][-1]['c'])
    px = px_info['price']
    src = '实时' if px_info['src'] == 'realtime' else '缓存收盘(实时接口失败)'
    t30 = trend_30m(A, px)
    for lv in SCALES:
        show_structure(A[lv], n_bi=8, trend_label=f'趋势(30分定):{t30}')
    print('\n' + '='*68)
    print(f'【当前位次汇总】 趋势(按30分钟定): {t30}  ← 涨/跌/盘 三分类')
    print(f'  价格来源: {src} {px:.2f}' + (f' ({px_info["time"][:12]})' if px_info['time'] else ''))
    for lv in SCALES:
        a = A[lv]
        if not a['zs']: continue
        z = a['zs'][-1]
        pos = '上方' if px > z['ZG'] else ('下方' if px < z['ZD'] else '内部')
        print(f'  [{lv:<7}] 最新中枢[{z["ZD"]:.1f},{z["ZG"]:.1f}] → 当前价{px:.1f}在{pos}')

def cmd_draw(args):
    """把作图参数透传给 draw_chart.py；不做任何数据/标注的硬编码。"""
    from draw_chart import main as draw_main
    sys.argv = [sys.argv[0]] + args
    draw_main()

def main():
    if len(sys.argv) < 2:
        print(__doc__); return
    cmd, args = sys.argv[1], sys.argv[2:]
    {'fetch':cmd_fetch, 'analyze':cmd_analyze, 'beichi':cmd_beichi,
     'qijiantao':cmd_qijiantao, 'report':cmd_report, 'draw':cmd_draw}.get(cmd, lambda a: print(__doc__))(args)

if __name__ == '__main__':
    main()
