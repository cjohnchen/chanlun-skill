#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""缠论结构图绘制：K线 + 中枢 + 笔 + 买卖点 + 背驰段 + 趋势标注，主副图双布局。

用法（由 chanlun.py draw 调用，也可独立运行）：
  python3 draw_chart.py sz399006 --level 30分钟 --bg-level 日线 --start 2026-09-15 \
      --out /workspace/创业板-缠论结构图.png \
      --mark "一买★|2026-11-26 14:30|2155.0|区间套5分 14:20" \
      --beichi "2026-09-22|2026-11-04|段A 9/22→11/4 绿柱1509" \
      --beichi "2026-11-12|2026-11-26|段B 11/12→11/26 绿柱766 → 背驰" \
      --trend "30分钟：下跌趋势 → 11/26一买后中枢下移回调"

作图规范（固化，勿随意改）：
  - A股习惯：红涨绿跌；空心=阴线、实心=阳线
  - 中枢：金色虚线矩形 + ZD/ZG 虚线 + 区间文字标签（标注格式 中枢[ZD,ZG]）
  - 笔：蓝色连线（新笔定义，由 chan_core 提供）
  - 买卖点：红▲买点、绿▼卖点；一买用大三角+带框标注，箭头精确指向极值K线
  - 背驰段：灰色虚线箭头，从段起点高点上方指向段终点低点下方，附面积数字
  - 布局：主图:副图 = 3.2:1.3；趋势/级别框靠右上（避让K线）；图例左下
  - 字体：优先 Noto Sans CJK SC，找不到自动回退；输出 150dpi
"""
import sys, os, argparse
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from chan_core import analyze
from chanlun import normalize_code, load_cached, SCALES

RED, GREEN, BLUE, GOLD = '#d9001b', '#17a34a', '#1f6fb2', '#d4a017'


def pick_font():
    """按优先级挑可用中文字体，避免换机器后方块字。"""
    from matplotlib import font_manager as fm
    names = {f.name for f in fm.fontManager.ttflist}
    for c in ['Noto Sans CJK SC', 'Noto Sans CJK JP', 'Microsoft YaHei',
              'SimHei', 'WenQuanYi Zen Hei', 'Arial Unicode MS']:
        if c in names:
            return c
    return 'DejaVu Sans'


def load_bars(code, scale):
    data = load_cached(code, SCALES[scale])
    bars = [{'day': x['day'], 'o': float(x['open']), 'h': float(x['high']),
             'l': float(x['low']), 'c': float(x['close'])} for x in data]
    return analyze(bars, scale), bars


def slice_bars(bars, start, n_bars):
    if start:
        idx = next((i for i, b in enumerate(bars) if b['day'] >= start), 0)
    else:
        idx = max(0, len(bars) - n_bars)
    return idx, bars[idx:]


def idx_of(bars, day):
    """取第一个 >= day 的K线索引（与报告定位口径一致）。"""
    return next((i for i, b in enumerate(bars) if b['day'] >= day), None)


def draw_kline(ax, bars):
    for i, b in enumerate(bars):
        c = RED if b['c'] >= b['o'] else GREEN
        ax.plot([i, i], [b['l'], b['h']], color=c, lw=0.8, zorder=2)
        ax.add_patch(Rectangle((i - 0.35, min(b['o'], b['c'])), 0.7,
                               max(abs(b['c'] - b['o']), 0.5),
                               facecolor=c if b['c'] >= b['o'] else 'white',
                               edgecolor=c, lw=0.8, zorder=2))
    ax.plot(range(len(bars)), [b['c'] for b in bars], color='#888', lw=0.6, alpha=0.5, zorder=1)


def draw_zs(ax, zs, bars, prefix=''):
    """中枢金色虚线矩形：ZD/ZG 虚线 + 区间文字标签。"""
    if not bars:
        return
    for z in zs:
        if z['end'] < bars[0]['day'] or z['start'] > bars[-1]['day']:
            continue
        s = max(z['start'], bars[0]['day'])
        e = min(z['end'], bars[-1]['day'])
        i0 = idx_of(bars, s)
        i1 = next((i for i in range(len(bars) - 1, -1, -1) if bars[i]['day'] <= e), None)
        if i0 is None or i1 is None or i1 <= i0:
            continue
        ax.add_patch(Rectangle((i0, z['ZD']), i1 - i0, z['ZG'] - z['ZD'],
                               facecolor='#ffd966', alpha=0.18, edgecolor=GOLD,
                               lw=1.6, ls='--', zorder=3))
        span = z['ZG'] - z['ZD']
        ax.text((i0 + i1) / 2, z['ZG'] + span * 0.06,
                f"{prefix}中枢 [{z['ZD']:.0f},{z['ZG']:.0f}]",
                ha='center', va='bottom', fontsize=9, color='#9a6b00',
                fontweight='bold', zorder=6)
        ax.plot([i0, i1], [z['ZD'], z['ZD']], color=GOLD, lw=1, ls=':', alpha=0.8, zorder=3)
        ax.plot([i0, i1], [z['ZG'], z['ZG']], color=GOLD, lw=1, ls=':', alpha=0.8, zorder=3)


def draw_bis(ax, bis, bars, start):
    """笔：蓝色连线，端点只标在显示区间内。"""
    for b in bis:
        if b['end'] < start:
            continue
        i0 = idx_of(bars, b['start'])
        i1 = idx_of(bars, b['end'])
        if i0 is None or i1 is None:
            continue
        ax.plot([i0, i1], [b['start_val'], b['end_val']],
                color=BLUE, lw=1.8, alpha=0.7, zorder=4)


def draw_points(ax, bp, bars, marks, bp_from=None):
    """买卖点：红▲买点、绿▼卖点；--mark 指定的关键点用大三角+带框标注。
    bp_from：只画该日期之后的买卖点，避免密集区间标注刷屏（作图规范）。"""
    seen = set()
    for p in bp:
        if bp_from and p['day'][:10] < bp_from:
            continue
        key = (p['day'][:16], p['type'])
        if key in seen:
            continue
        seen.add(key)
        i = idx_of(bars, p['day'])
        if i is None:
            continue
        is_buy = '买' in p['type']
        if is_buy:
            ax.scatter([i], [p['val']], marker='^', s=120, color=RED,
                       edgecolor='white', lw=1, zorder=8)
            ax.annotate(p['type'], xy=(i, p['val']), xytext=(0, 10),
                        textcoords='offset points', ha='center', fontsize=8,
                        color=RED, zorder=9)
        else:
            ax.scatter([i], [p['val']], marker='v', s=120, color=GREEN,
                       edgecolor='white', lw=1, zorder=8)
            ax.annotate(p['type'], xy=(i, p['val']), xytext=(0, -14),
                        textcoords='offset points', ha='center', fontsize=8,
                        color=GREEN, zorder=9)
    # 手动关键点（一买/一卖等，带框、箭头精确指向极值K线）
    for spec in marks:
        parts = spec.split('|')
        if len(parts) < 3:
            continue
        label, day, val = parts[0], parts[1], float(parts[2])
        note = parts[3] if len(parts) > 3 else ''
        i = idx_of(bars, day)
        if i is None:
            continue
        color = RED if ('买' in label) else GREEN
        ax.scatter([i], [val], marker='^' if color == RED else 'v', s=260,
                   color=color, edgecolor='white', lw=1.5, zorder=9)
        text = f'{label} {val:.1f}' + (f'\n({note})' if note else '')
        # 标注框往左上偏移，避免压住K线与中枢；箭头落点即极值K线
        span = max(b['h'] for b in bars) - min(b['l'] for b in bars)
        ax.annotate(text, xy=(i, val), xytext=(i - max(18, len(bars) // 14), val + span * 0.13),
                    fontsize=10, color=color, fontweight='bold',
                    arrowprops=dict(arrowstyle='->', color=color, lw=1.5),
                    bbox=dict(boxstyle='round,pad=0.3', fc='#fff5f5' if color == RED else '#f2fff5',
                              ec=color, alpha=0.95), zorder=10)


def draw_beichi(ax, segs, bars):
    """背驰段：灰色虚线箭头，从段起点高点上方指向终点低点下方。"""
    if not bars:
        return
    span = max(b['h'] for b in bars) - min(b['l'] for b in bars)
    for spec in segs:
        parts = spec.split('|')
        if len(parts) < 2:
            continue
        i0 = idx_of(bars, parts[0])
        i1 = idx_of(bars, parts[1])
        if i0 is None or i1 is None:
            continue
        label = parts[2] if len(parts) > 2 else '背驰段'
        y0 = bars[i0]['h'] + span * 0.05
        y1 = bars[i1]['l'] - span * 0.05
        ax.annotate('', xy=(i1, y1), xytext=(i0, y0),
                    arrowprops=dict(arrowstyle='->', color='#666', lw=1.6, ls='--'), zorder=5)
        # 文字放箭头中点（而非起点上方），避免段起点接近图顶时被挤出绘图区；
        # 加白色半透明底框，防止压在中枢黄色矩形上时对比度不足、糊成一团
        ax.text((i0 + i1) / 2, (y0 + y1) / 2 + span * 0.02, label,
                fontsize=8.5, color='#444', ha='center', zorder=6,
                bbox=dict(boxstyle='round,pad=0.2', fc='white', ec='none', alpha=0.75))


def setup_axis(ax, bars, title, ylabel, trend=None, legend=True):
    px = bars[-1]['c']
    ax.axhline(px, color='#333', lw=1, ls='-.', alpha=0.6, zorder=3)
    ax.text(len(bars) - 1, px + (max(b['h'] for b in bars) - min(b['l'] for b in bars)) * 0.01,
            f' 现价 {px:.1f}', fontsize=10, color='#222', fontweight='bold', ha='right')
    if trend:
        ax.text(0.99, 0.97, trend, transform=ax.transAxes, fontsize=10,
                color='#8b1a1a', fontweight='bold', va='top', ha='right',
                bbox=dict(boxstyle='round,pad=0.4', fc='#fff8f0', ec=GOLD, alpha=0.95))
    ax.set_title(title, fontsize=14, fontweight='bold', pad=12)
    if ylabel:
        ax.set_ylabel(ylabel, fontsize=11)
    ax.grid(True, alpha=0.25)
    ax.set_xlim(-5, len(bars) + 5)
    step = max(1, len(bars) // 14)
    ticks = list(range(0, len(bars), step))
    ax.set_xticks(ticks)
    ax.set_xticklabels([bars[i]['day'][5:10] for i in ticks], fontsize=9)
    for s in ax.spines.values():
        s.set_color('#ccc')
    if legend:
        ax.legend(handles=[
            Line2D([0], [0], color=BLUE, lw=2, label='缠论笔'),
            Line2D([0], [0], color=GOLD, lw=2, ls='--', label='中枢[ZD,ZG]'),
            Line2D([0], [0], marker='^', color='w', markerfacecolor=RED, markersize=10, label='买点'),
            Line2D([0], [0], marker='v', color='w', markerfacecolor=GREEN, markersize=10, label='卖点'),
        ], loc='lower left', fontsize=9, framealpha=0.95)


def main():
    ap = argparse.ArgumentParser(description='缠论结构图：中枢/笔/买卖点/背驰段/趋势')
    ap.add_argument('code', help='代码，如 sz399006 / 600563')
    ap.add_argument('--level', default='30分钟', help='主图级别（默认30分钟）')
    ap.add_argument('--bg-level', default='日线', help='副图级别（默认日线）')
    ap.add_argument('--start', help='主图起始日期，如 2026-09-15；不填则取最近 --bars 根')
    ap.add_argument('--bars', type=int, default=250, help='主图最近K线根数（默认250）')
    ap.add_argument('--bg-start', help='副图起始日期')
    ap.add_argument('--bg-bars', type=int, default=120, help='副图最近K线根数（默认120）')
    ap.add_argument('--out', help='输出PNG路径，默认 /workspace/<代码>-缠论结构图.png')
    ap.add_argument('--title', help='主图标题')
    ap.add_argument('--trend', help='主图趋势标注文字')
    ap.add_argument('--bg-trend', help='副图趋势标注文字')
    ap.add_argument('--mark', action='append', default=[], help='关键点 类型|时间|价|说明，可多次')
    ap.add_argument('--bp-from', help='只画该日期之后的买卖点，避免密集区间刷屏')
    ap.add_argument('--beichi', action='append', default=[], help='背驰段 起点|终点|文字，可多次')
    a = ap.parse_args()

    plt.rcParams['font.sans-serif'] = [pick_font(), 'DejaVu Sans']
    plt.rcParams['axes.unicode_minus'] = False

    A, B = load_bars(a.code, a.level)
    i0, bars = slice_bars(B, a.start, a.bars)
    fig = plt.figure(figsize=(17, 12), facecolor='#faf9f6')
    if a.bg_level:
        gs = fig.add_gridspec(2, 1, height_ratios=[3.2, 1.3], hspace=0.22)
        ax = fig.add_subplot(gs[0])
    else:
        ax = fig.add_subplot(111)

    draw_kline(ax, bars)
    draw_zs(ax, A['zs'], bars)
    draw_bis(ax, A['bis'], bars, bars[0]['day'])
    draw_points(ax, A['bp'], bars, a.mark, a.bp_from)
    draw_beichi(ax, a.beichi, bars)
    setup_axis(ax, bars, a.title or f'{a.code} · {a.level}结构图（中枢 / 笔 / 买卖点 / 背驰段）',
               '点位', a.trend)

    if a.bg_level:
        Ab, Bb = load_bars(a.code, a.bg_level)
        _, bgbars = slice_bars(Bb, a.bg_start, a.bg_bars)
        ax2 = fig.add_subplot(gs[1])
        draw_kline(ax2, bgbars)
        draw_zs(ax2, Ab['zs'], bgbars, a.bg_level + '')
        setup_axis(ax2, bgbars, f'{a.bg_level}背景（大级别位次）', None, a.bg_trend, legend=False)

    sym, _ = normalize_code(a.code)
    out = a.out or f'/workspace/{sym}-缠论结构图.png'
    fig.savefig(out, dpi=150, bbox_inches='tight', facecolor=fig.get_facecolor())
    print(f'结构图已保存: {out}  ({a.level}主图{len(bars)}根' +
          (f' + {a.bg_level}副图)' if a.bg_level else ')'))


if __name__ == '__main__':
    main()
