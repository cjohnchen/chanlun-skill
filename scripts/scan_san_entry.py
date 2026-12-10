# -*- coding: utf-8 -*-
"""
scan_san_entry.py — 三买后「第一根阳线」进场点每日收盘扫描

缠论口径（V6.6，2026-12-10 定稿）：
  - 三买 = 次级别向上离开中枢 → 回抽不回中枢（只锚定最新一个 30 分钟中枢）。
  - 进场点 = 回抽低点探明之后的第一根阳线（收盘价 > 开盘价）的**收盘价**。
    若回抽低点那根 K 线本身就是带下影的转阳 K 线，则取它。
  - 距离 = (今日收盘 / 进场价 - 1)。3% **只作提醒**（离进场点较远），
    **不作为剔除条件**——全部三买股一律列出，以免误伤。

用法：
  python3.11 scan_san_entry.py                # 拉全池 30 分今日数据并扫描
  python3.11 scan_san_entry.py --offline      # 用本地 cache（调试用，非当日数据）

输出：
  终端打印进场距离表；可选 --png PATH 保存横向条形图（红涨绿跌，3% 提醒线）。

依赖：chan_core.py（同目录或 skills/chanlun/scripts）、新浪 30 分 K 线接口。
"""
import os
import sys
import re
import json
import glob
import urllib.request
import concurrent.futures as cf

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
try:
    import chan_core as C
except ModuleNotFoundError:
    # 本地调试：脚本不在 skills/chanlun/scripts 目录下时，从该目录加载
    sys.path.insert(0, os.environ.get(
        'CHANLUN_SCRIPTS', os.path.expanduser('~/.codebuddy/skills/chanlun/scripts')))
    import chan_core as C

CACHE = os.environ.get('CHANLUN_CACHE', os.path.join(os.path.dirname(HERE), 'cache'))
REMIND_PCT = 3.0          # 提醒线（非过滤线）
EXCLUDE = {'sh000001', 'sz399006'}   # 指数不参与个股扫描
HDR = {'User-Agent': 'Mozilla/5.0'}


def norm(bars):
    """统一字段名：cache 为 open/high/low/close 字符串，analyze 吃 o/h/l/c 数值。"""
    out = []
    for b in bars:
        if 'o' in b:
            out.append(b)
        else:
            out.append({'day': b['day'], 'o': float(b['open']), 'h': float(b['high']),
                        'l': float(b['low']), 'c': float(b['close'])})
    return out


def fetch_30(code, datalen=1023, retry=3):
    """拉单只 30 分 K 线（新浪），返回原始数据列表。"""
    url = ('https://quotes.sina.cn/cn/api/jsonp_v2.php/var%20t=/CN_MarketDataService.getKLineData'
           f'?symbol={code}&scale=30&ma=no&datalen={datalen}')
    for _ in range(retry):
        try:
            raw = urllib.request.urlopen(urllib.request.Request(url, headers=HDR),
                                         timeout=40).read().decode('utf-8', 'ignore')
            m = re.search(r'\((\[.*\])\)', raw, re.S)
            if m:
                return json.loads(m.group(1))
        except Exception:
            pass
    return None


def first_positive_bar(bars, low_day, lookahead=6):
    """回抽低点探明后的第一根阳线（收盘>开盘）。返回 (索引, bar)。"""
    idx = None
    for i, b in enumerate(bars):
        if b['day'] >= low_day:
            idx = i
            break
    if idx is None:
        return None, None
    for i in range(idx, min(idx + lookahead, len(bars))):
        if bars[i]['c'] > bars[i]['o']:
            return i, bars[i]
    return None, None


def scan_one(code, bars):
    """扫描单只，返回进场距离记录（无三买则 None）。"""
    bars = norm(bars)
    a = C.analyze(bars, '30分')
    san = [p for p in a['bp'] if p['type'] == '三买']
    if not san:
        return None
    p = san[-1]                       # V6.6 只锚定最新中枢，最多一个三买
    ei, ebar = first_positive_bar(bars, p['day'])
    if ei is None:
        return None
    entry_px = ebar['c']
    cur = bars[-1]['c']
    chg = (cur / entry_px - 1) * 100
    return {
        'code': code, 'san_day': p['day'][:16], 'lo': p['val'], 'zg': p.get('zg'),
        'entry_day': ebar['day'][:16], 'entry_px': round(entry_px, 3),
        'cur': round(cur, 3), 'chg': round(chg, 2), 'pending': p.get('pending'),
        'bars_after': len(bars) - 1 - ei, 'last': bars[-1]['day'],
    }


def load_pool(offline):
    codes = sorted({os.path.basename(f).replace('_30.json', '')
                    for f in glob.glob(os.path.join(CACHE, '*_30.json'))} - EXCLUDE)
    if not codes:
        codes = ['sh600519', 'sh601888', 'sh601899', 'sz000858',
                 'sz002027', 'sz300015', 'sz300760', 'sz002979']
    data = {}
    if offline:
        for c in codes:
            f = os.path.join(CACHE, f'{c}_30.json')
            if os.path.exists(f):
                data[c] = json.load(open(f))
        return data
    def work(c):
        return c, fetch_30(c)
    with cf.ThreadPoolExecutor(max_workers=6) as ex:
        for c, d in ex.map(work, codes):
            if d:
                data[c] = d
    return data


def report(rows):
    rows.sort(key=lambda r: r['chg'])
    print('=== 三买后「第一根阳线」进场点扫描 ===')
    print(f"{'代码':<11}{'三买日':<18}{'回试低':>8}{'进场日':<18}{'进场价':>9}{'现价':>9}{'涨幅':>9}  提示")
    for r in rows:
        tag = '今日新' if r['san_day'][:10] == r['last'][:10] else '存量'
        pend = ' pending' if r['pending'] else ''
        warn = ' ⚠离进场点较远' if r['chg'] > REMIND_PCT else ''
        down = ' 跌破进场价' if r['chg'] <= 0 else ''
        print(f"{r['code']:<11}{r['san_day']:<18}{r['lo']:>8.2f}{r['entry_day']:<18}"
              f"{r['entry_px']:>9.2f}{r['cur']:>9.2f}{r['chg']:>8.1f}%  {tag}{pend}{warn}{down}")
    print(f'\n共 {len(rows)} 只三买股全部列出；>{REMIND_PCT:.0f}% 仅提醒，不剔除。')


def main():
    args = sys.argv[1:]
    offline = '--offline' in args
    png = None
    if '--png' in args:
        png = args[args.index('--png') + 1]

    data = load_pool(offline)
    rows = []
    for code, bars in data.items():
        r = scan_one(code, bars)
        if r:
            rows.append(r)
    if not rows:
        print('当前无三买信号。')
        return
    report(rows)

    if png:
        draw(rows, png)


def draw(rows, out):
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib import font_manager as fm
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    fp = '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc'
    if os.path.exists(fp):
        fm.fontManager.addfont(fp)
        plt.rcParams['font.sans-serif'] = ['Noto Sans CJK JP', 'Noto Sans CJK SC']
    plt.rcParams['axes.unicode_minus'] = False
    rows = sorted(rows, key=lambda r: r['chg'])
    chgs = [r['chg'] for r in rows]
    labels = [r['code'] for r in rows]
    colors = ['#1e8e5a' if x <= 0 else '#c0392b' for x in chgs]   # 红涨绿跌
    fig = plt.figure(figsize=(15.5, 8), facecolor='white')
    ax = fig.add_axes([0.16, 0.10, 0.78, 0.80])
    ax.axvline(REMIND_PCT, color='#b45309', lw=1.6, ls='--', zorder=2)
    ax.text(REMIND_PCT + 0.15, len(rows) - 0.35, f'{REMIND_PCT:.0f}% 提醒线（仅提示，不剔除）',
            fontsize=10, color='#b45309', weight='bold', zorder=6)
    ax.axvline(0, color='#5b6472', lw=1.0, ls=':', zorder=1)
    ax.barh(range(len(rows)), chgs, color=colors, alpha=0.85, zorder=3, height=0.6)
    for i, r in enumerate(rows):
        warn = '  ⚠离进场点较远' if r['chg'] > REMIND_PCT else ''
        ax.text(r['chg'] + 0.18, i,
                f"{r['chg']:+.1f}%  进场{r['entry_px']:.2f}→现{r['cur']:.2f}{warn}",
                fontsize=9.5, color='#111418', va='center', ha='left', zorder=5)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels(labels, fontsize=10.5, color='#111418')
    ax.set_xlabel('三买后第一根阳线进场价 → 今日收盘 涨幅（%）', fontsize=11, color='#5b6472')
    ax.grid(axis='x', color='#e3e7ed', lw=0.7, alpha=0.7)
    ax.set_axisbelow(True)
    for s in ('top', 'right', 'left'):
        ax.spines[s].set_visible(False)
    ax.tick_params(axis='y', length=0)
    ax.set_title('三买后「第一根阳线」进场点 — 离进场多远\n'
                 '全部三买股均列出；3% 只作提醒，不作为剔除标准，以免误伤',
                 fontsize=13, color='#111418', weight='bold', loc='left', pad=12)
    fig.legend(handles=[
        Patch(facecolor='#c0392b', label='阳线后上涨'),
        Patch(facecolor='#1e8e5a', label='阳线后回落/跌破进场'),
        Line2D([0], [0], color='#b45309', lw=1.6, ls='--', label='3%提醒线(不剔除)'),
    ], loc='lower right', fontsize=9.5, frameon=False, ncol=3)
    fig.savefig(out, dpi=145, facecolor='white')
    print('图已保存:', out)


if __name__ == '__main__':
    main()
