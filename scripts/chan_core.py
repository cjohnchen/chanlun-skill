# -*- coding: utf-8 -*-
"""缠论核心算法库 V6.7

V6.7（2026-12-12，一买二买按第15/20/21课原文修正：趋势前提 + 二类真实极值）
  用户追问"中枢和一/二/三买现在都能正确画判断了吗"→ 核查发现一买有硬伤：
  代码注释写着"缠师第15课铁律：没有趋势没有背驰"，实现却只用 price_new(价格创新极值)
  +力度打分判定背驰，完全不检查前方有无趋势中枢，盘整创新低也被报成一买。
  缠师原文：第15课"没有趋势，没有背驰；盘整中无所谓背驰"；第20课定理二
  "后GG<前DD=下跌延续，后DD>前GG=上涨延续"；第21课"上涨趋势确定后再无一买二买"。
  改动（仅一买/一卖/二买/二卖，中枢与三买不动）：
    ① 新增 _trend_before：一买前方须≥2中枢且后GG<前DD；一卖须后DD>前GG；否则跳过。
    ② 二类破不破前低/前高改用回抽段【区间真实极值】_seg_range，不再用端点 end_val。
    ③ 二类的 day/val 也定位到真实极值所在的K线/价格。
  验证：GG/DD 字段全池0异常；一买 日线63→12、30分60→9（剔掉的即无趋势盘整背驰误报）；
        中枢数与三买数不变；二类顺序矛盾0。

V6.6（2026-12-10，中枢不含进出段 / 上涨走势末尾只取下-上-下，逻辑无改动）
  用户追问"中枢包括进出段吗？"→ 先确认"不包括"；再追问"那你画的五粮液怎么回事？"
  暴露的是【画图/手工凑枢的错误】，不是程序错误。核查结论：
    - 中枢 = 至少三笔连续重叠的那一段区间；进入段、离开段都不属于中枢。
      画中枢时矩形只能框住三笔重叠区，不能把进出段的时间/价格范围框进去。
    - 缠师原文（走势类型篇）："向上走势考察下上下的次级别，向下走势考察上下上的
      次级别"——上涨走势的中枢只能由 下-上-下 三笔构成（两条向下段为边）；
      下跌走势才由 上-下-上 构成（两条向上段为边）。禁止把 上-下-上 套到上涨走势上凑枢。
  五粮液 000858 末尾实证：pos=131 enter=bi131(up)，构件 bi132/133/134（下-上-下），
    ZD=75.91 > ZG=74.46 不重叠 → 无中枢。程序不报，正确。
    此前手工用 bi133/134/135（上-下-上）凑出的 [76.36,77.30] 是下跌形态套上涨走势，
    且把进出段框进中枢，属双重错误，相关图已作废删除。
  全池回归（40 只 30 分 + 39 只日线）：中枢方向矛盾 0、三买 2/4 正常。
  本版仅补注释纪律，_build_zs_from / buy_points 逻辑一律未改。

V6.5（2026-12-10，三买锚定"最新一个中枢"+"上离开下回抽确认"）
  用户指令："三买在30分钟最新的一个中枢上下确认"。缠论三买 = 次级别向上
  离开中枢 → 回抽不跌回中枢（回抽低点 > ZG）；当下性由"最新一个中枢"锁定。
  改动（buy_points 三买段，仅三买，三卖未动）：
    ① 中枢循环由"最近 SAN_LOOKBACK_ZS 个"改为"只取最新 1 个"（zi < len-1）；
    ② 离开段搜索由 ei+1 放开到结尾——最新中枢的 ei 就在倒数几笔，
       中枢震荡（上穿后回抽跌回 ZG）由条件一自然否掉、继续找下一次。
  验证：茅台30分最新枢 1452.99–1480，12-08 上穿回抽1502>1480 → 三买；
        美的每次上穿都被打回 → 无三买。全池32只三买均挂最新枢、ZG全匹配。
  全池三买 日线8→3（5个历史旧三买被当下口径清掉）、30分7→7（换血：茅台+1、迈瑞-1）。

V6.4（2026-12-10，删三处"用幅度冒充结构"的自造判据，按缠论）
  用户指令："按正宗缠论，错的全改掉"。经 30 分钟区间套实证：
    - 中际旭创 bi63 106.50→67.20 幅度 −37%，30 分上是带 101.68–102.64 中枢的
      完整下跌走势，是合法次级别进入段；
    - 北纬 6.98→14.39 +106%，30 分上是带中枢的独立上涨。
  用幅度百分比判中枢真假/构件级别，都会误杀这类合法走势——这正是 V6.3 的错。
  三处删除：
    ① W < 0.25×三段平均幅度（伪中枢过滤）；
    ② 构件幅度 > max(2W, 0.5×低点)（构件级别过滤）；
    ③ 离开幅度 ≤ 1.5W 的"假突破"合并判据。
  中枢成立只认 ZD<ZG（三笔重叠），级别交给走势递归；噪声中枢交走势过滤。
  全池近似版（脚本）：日线笔≈次级别线段，缠师认可"大级别可用笔构筑中枢"。
  单票正宗版（30 分钟走势类型建日线中枢）另做，需 MCP 逐票拉全历史数据。
  三买已于 V6.5 改为只报最新 1 枢的当下信号（旧"最近8枢"口径已废）。

V6.3 已回滚（2026-12-10，进入段幅度门槛，见 bak15）：

V6.2（2026-12-10，线段终结删除两道自造校验，只认特征序列分型）
  用户问"最后这个线段怎么回事"——北纬日线末段 7.07→11.90 一笔直插尖顶。
  根因：build_segments 里两道我自己加的校验——
    ① _can_be_seg（反向要三笔重叠才终结）：第 67 课已把"线段被线段破坏"
       精确化为"特征序列出现分型"，分型本身即反向段成立的证据，不必再校验；
    ② "终点必须越过起点"：纯自造。北纬 seg14 从 7.07 起，首个顶分型高点
       6.88 < 起点，被否决，于是 7.07→8.35 之后的 8.35→5.39 下跌段被吞，
       整段拖成 7.07→11.90。注意：K线包含处理的自适应方向（第 65 课几何定义）
       经逐根验证是对的，未改。
  实测两版方向矛盾均 0、中枢完全一致（556/中位14）；段数 454→519，
  纯分型版把被错误合并的段拆开。删校验后北纬尾部=7.07→8.35(涨)、
  8.35→5.39(跌)、再 5.39→11.90(涨)，结构合理。

V6.1（2026-12-10，中枢区间改取真实高低点）
  依据用户发的中枢画法文章：中枢 = 至少三笔的公共重叠区，
  「边界落在重叠区真实的高低点上，不外扩」。旧版 `rng(u)` 用笔的端点值
  （start_val/end_val），而分型端点未必是笔内极值——北纬 101 笔里 19 笔、
  威尔高 80 笔里 20 笔的端点≠笔内真实高低（最大差 4.2 元），会漏掉真实边界。
  改法：`_build_zs_from(units, label, bars=None)` 的 rng 在传入 bars 时用
  `_seg_range(bars, u)`（笔覆盖 K 线的最低/最高）；build_zhongshu 透传 bars；
  analyze 两处调用都传。三道门槛（伪中枢幅度/进入段区间外/构件级别）、
  方向归属、延伸、合并、扩张均未动。
  实测（40 只日线）：方向矛盾 0、同区间重复 0、日线三买 11（未变）；
  30 分三买 9→10（区间边界微调的连带变化）。北纬 12→13 枢、威尔高 6→7 枢。
  取边公式 `max(l1,l3)/min(h1,h3)` 与"三笔全参与"经实验验证等价（笔严格首尾相接），未改。

V5.2（2026-12-09，合并条件收紧：时间连续 + 假突破）
  V5.1 的"同向区间重叠就合并"太松：北纬 2022-10~2023-03（5.72–5.86）、
  2023-07~12（5.64–6.08）、2024-02~2025-04（4.10–5.89）三个相隔半年的独立中枢
  被焊成"20 段、2.4% 宽、跨两年半"一个框——图上就是一条横线，整段周线盘整被压扁。
  修法：合并须三条同时成立——同向、区间重叠、时间连续（z.entry == p.ei+1）
  且 p 的离开是假突破（leave_amp ≤ 1.5W）；缺一条就各自保留并标 expand。
  **遗留（V5.2 未解决，已知）**：北纬仍有 5 个框不对，根因在线段层——
  日线段 82% 停在 3 笔，北纬 33 段全是 3 笔，"次级别走势类型"被低估一级，
  中枢因而又小又多（5.72–5.86 这种 2.4% 的伪中枢、4.10–5.89 这种周线级大框）。
  这一层要重做，见 /tmp 试验与对话记录。

V5.1（2026-12-09，取边方向与命名对齐）

V5.1（2026-12-09，取边方向与命名对齐："回调中枢取两个向上段，上升中枢取两个向下段"）
  V5.0 的取边公式没错（两条边恒与走势反向），错在**命名挂反**，且末尾用
  "进入段/离开段谁幅度大"重定方向，把已按进入段取好边的中枢改标成相反方向。
  一条 下-上-下 里只有一条向上段，"取两条向上段"只可能指 上-下-上——即
  下跌走势（回调）中的中枢。据此定名：
    上升中枢 = 上涨走势中的中枢 = 下-上-下 → 区间取两条**向下段**；
    回调中枢 = 下跌走势中的中枢 = 上-下-上 → 区间取两条**向上段**。
  四条修正：
    1. 命名反转：dir='up' → 上升中枢；dir='down' → 回调中枢（V5.0 正好标反）。
    2. 删除幅度投票：dir 只由进入段结构决定，不再按离开段幅度改标——
       北纬 2026-04 中枢两条边都是向下段（上升中枢的取边），却被离开段 −20%
       改标成下跌走势的中枢，标签与两条边方向相反，这就是"涨跌混枢"复活。
    3. 进入段必须来自区间外侧：起点已在 [ZD,ZG] 内的 0.6% 连接段不算进入段
       （北纬 7.78→7.83），此时 pos += 1 重找，而不是就地改方向。
    4. 同向重叠合并（第 20 课中枢中心定理一：区间重叠即延伸）：相邻、同向、
       [ZD,ZG] 重叠的两个中枢合为一个（区间取成立时那组，GG/DD 取并集，
       段数按跨度重算，≥9 段升级）；**方向不同绝不合并**。
  实测（40 只日线）：中枢 66 个（中位 2），方向与取边矛盾 0、同向区间重叠 0、
  同区间重复 0；上升中枢 29 / 回调中枢 37；全池 30 分三买仍 1 只
  （002884，2026-11-26 16.50，ZG 15.63）。威尔高日线 33.29–41.41、50.60–59.96
  均为上升中枢；北纬日线 8.57–9.57 上升中枢、6.06–6.70 回调中枢，两者不重叠。

V5.0（2026-12-09，已被 V5.1 取代；取边公式保留，命名与幅度投票已废弃）
  用户第三次追问"上涨走势的中枢和下跌走势的中枢不能混在一起"。
  查代码，两处根因：
    ① `ZD, ZG = max(l1,l2,l3), min(h1,h2,h3)`——三个构件全部参与区间。
       u1 与 u3 同向、u2 反向，把 u2 的端点算进 ZD/ZG，等于把"涨"的那一侧
       与"跌"的那一侧焊进同一个区间。第 20 课只说"由与中枢形成方向一致的
       次级别走势类型的区间重叠确定"，区间只有两条边（u1、u3）。
   ② 候选失败时 `pos += 1`，下一段的进入方向正好相反，于是**同一批段会被
       反向重解释**：威尔高日线 [36.82,39.84] 先被算成上涨走势的中枢
       （进入 seg6 up），又被算成下跌走势的中枢（进入 seg7 down）。
       同一区间既是涨的中枢又是跌的中枢——这就是"混在一起"。
  修正：
    1. 区间只取两条同向边：`ZD,ZG = max(l1,l3), min(h1,h3)`；连接段 u2 不参与。
    2. 失败推进 `pos += 2`（保持方向），只有中枢真正完成（`pos = j`）才允许
       翻转——翻转必须由"离开中枢"造成，不能由滑窗造成。
    3. 中枢方向归属：V5.0 用"进入段/离开段幅度投票"，且把 dir='up' 标成
       "回调中枢"、dir='down' 标成"回升中枢"——命名反了，且投票会改标方向。
       V5.1 已废止这两点。
    4. 构件级别门槛取 `max(2W, 50%)`：单用 50% 会漏掉 42.17→24.02（−43%，
       但跨 6 个中枢宽度）这类主跌段；单用 2W 会误伤低价股（华电 4.95 元）。
  实测（40 只 30 分，V5.0 旧标签口径）：中枢段范围重叠 0 处、同区间重复 0 处；
  中枢 1–3 个（中位 2）；三买 40→2（均为历史信号）。注意 V5.0 把两类中枢
  标反（up 标"回调"、down 标"回升"），V5.1 已更正为 上升中枢 / 回调中枢。
  V5.0 下北纬日线把 8.57–9.57（up）标"回调中枢"、6.06–7.14（down）标"回升中枢"，
  V5.1 更正后为 8.57–9.57 上升中枢、6.06–6.70 回调中枢。

V4.0（2026-12-09，已被 V5.0 取代，保留供追溯）：
  按第 17/18/20 课引入"进入段不参与成枢"：
    第 17 课"某级别走势类型中"——中枢在走势类型**之中**，走势第一段是进入段。
  V3.0 从 i=0 滑动、任意三段即算中枢，于是威尔高 30 分钟段4
  （2026-08-26→09-17，15 笔，45.00→84.50，涨 88% 的主升浪）被当成
  中枢 [80.00,84.50] 的第三构件，DD 被拉到 45.00——一段主升与一段回调
  塞进同一个中枢，正是用户说的"把涨和跌两个走势放在一起"。
  修正三条（详见 _build_zs_from）：
  1. 进入段：pos 指向进入段，中枢构件为 pos+1 / pos+2 / pos+3；
  2. 构件级别：构件幅度超过其低点 50%（主升/主跌），属本级别趋势，不作本级构件；
     不用"笔数"（随股价与波动率变化，低价股一笔只有一两分钱）与"幅度/中枢宽度"
     （中枢可宽可窄，比例失去区分度）；
  3. 离开/回抽：第 20 课"离开不算数，回抽触不触及才算数"——段终点出界后，
     下一段终点必须**回到** [ZD,ZG] 内才算延伸，否则三买/三卖成立、中枢完成。
  实测：威尔高 30 分 [80,84.5] 的 DD 45.00→70.00，北纬 30 分 GG 11.68→6.88；
  日线 2026-05 后不再形成本级中枢（26.57→95.96 属周线震荡），末个日线中枢
  回到 50.60–59.96（5 段）。该版中枢区间仍取三段全交集、且失败时 pos+=1
  会反向重解释，见 V5.0。

V3.0（2026-12-09，已被 V4.0 取代，保留供追溯）：
  中枢按"走势类型感知"组织、不再跨涨跌拼接。修正延伸判据与级别过滤，
  实测威尔高日线中枢回到 61.50–76.18；全池 30 分三买 40→2。
  该版仍从 i=0 滑动、无"进入段"概念，故有 30 分段4 吞噬问题，见 V4.0。

V2.7（2026-12-09，已被 V3.0 取代，保留供追溯）：
  V2.6 把延伸判据改成"段终点落在 [ZD,ZG] 内"，直接违背中枢中心定理一
  （第 20 课："走势中枢的延伸等价于任意区间[dn,gn]与[ZD,ZG]有重叠"）。
  现恢复为**区间重叠**，并补三条原文约束：
  1. 延伸判据：段区间 [dn,gn] 与 [ZD,ZG] 有重叠即延伸；dn>ZG 或 gn<ZD 才结束。
  2. 完成性：第 18 课"次级别的前三个走势类型都是完成的才构成中枢"——
     最后一根线段（仍在走）不参与成枢。
  3. 方向：第 20 课"由与中枢形成方向一致的次级别走势类型的区间重叠确定"——
     中枢第一段方向即该中枢的性质（下-上-下 = 上涨中的中枢，反之为下跌中的中枢）。
  线段粒度与"次级别走势类型"的差距见文件末"仍无法彻底消除的近似"。

V2.6（2026-12-09，线段两处致命修复，对应"这中枢是错的"）：
  1. _force_end：去掉 `ext_k >= start+2` 的恒假门槛；极值与终结点都限定同向笔，
     杜绝"down 段终点高于起点"的反向假段。
  2. _make_seg：ei / end / end_val 由同一极值笔决定（此前 end 取极值日、
     ei 取调用方的 e，二者不同源，出过"10-13→10-14、21 笔"的错乱线段）。
V2.5（2026-12-09）：三买/三卖回试粒度由线段改为**一笔**（SAN_RETEST_UNIT），
  止跌只验证回试后的第一次回踩。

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
  - **线段 ≠ 次级别走势类型**。缠师要的是"次级别走势类型"，本库用"本级别线段"近似
    （第 65 课认可的做法：高级图上用分型、线段）。但极端的单边行情里，一条日线线段
    可能只有 3 笔却跨两个月、66% 幅度——它内部其实含中枢，已是更高一级的走势。
    用它做 unit，该段与中枢区间必然重叠，GG/DD 会被撑到全幅（威尔高日线即如此：
    矩形 61.50–76.18，GG/DD 却是 95.96/26.57）。这不是判据错，是粒度差。
    缠师的处理是"9 段升级"（59 课）：延伸满 9 段即升级为更大级别，不再是本级中枢。
    因此：**日线中枢只做背景，交易精度以 30 分钟为准**；要根治需做级别的真递归
    （日线中枢用 30 分钟走势类型当 unit）。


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
    """标准特征序列：K 线包含处理。

    【V6.0 关键修正】合并方向不能事先固定为线段方向，必须由**序列自身走势**
    决定：合并 p 与 f 时，看 p 相对它前一根是升还是降，升取高高、降取低低。
    固定方向会把真极点当"包含"吞掉——北纬 seg5 里 9.68 这根（9.68→5.67 的
    向下笔）被按低低并入前项，高点消失，2024-12 的顶分型随之消失，
    线段一路拖到 14.39 才结束。缠论第 65 课的包含处理本来就是自适应的。
    """
    out = []
    for f in feats:
        if not out:
            out.append(dict(f)); continue
        p = out[-1]
        contain = (f['high'] >= p['high'] and f['low'] <= p['low']) or \
                  (f['high'] <= p['high'] and f['low'] >= p['low'])
        if not contain:
            out.append(dict(f)); continue
        if len(out) >= 2:
            up = out[-2]['high'] < p['high']
        else:
            up = (direction == 'up')
        if up:
            nh, nl = max(p['high'], f['high']), max(p['low'], f['low'])
            if f['high'] >= p['high']:
                p['bi'], p['end'] = f['bi'], f['end']
        else:
            nh, nl = min(p['high'], f['high']), min(p['low'], f['low'])
            if f['low'] <= p['low']:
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
    """由 bis[s..e] 合成一条线段。端点就是笔的端点，不做极值搜索。

    【V6.0】旧版在这里"截断到方向极值所在笔"、又"凑满 3 笔"，两个动作都在
    改写特征序列分型已经给出的终点：极值搜索会把终点从分型点挪到段内更远的
    高点，凑笔会把终点从第 1 笔强行拉到第 3 笔。线段端点一被改写，下一段的
    start 就跟着错，整条链的中枢起止全歪。第 67 课里线段的端点只有一个来源：
    特征序列分型中间元素对应的那根同向笔。
    """
    # 线段终点 = 段内同向笔的极值点（第 67 课：线段端点就是这段的高/低点）。
    # 分型给的是"极值已被打断"的确认位置，二者一般重合；若分型点不是极值，
    # 以极值为准，否则会切出"up 段却收在起点之下"的假段（全池曾出现 21 处）。
    ext_val, ext_k = bis[s]['start_val'], s
    for k in range(s, e + 1):
        if bis[k]['dir'] != direction:
            continue
        v = bis[k]['end_val']
        if (direction == 'up' and v > ext_val) or (direction == 'down' and v < ext_val):
            ext_val, ext_k = v, k
    return {'i': s, 'start': bis[s]['start'], 'end': bis[ext_k]['end'],
            'start_val': bis[s]['start_val'], 'end_val': round(ext_val, 3),
            'dir': direction, 'si': s, 'ei': ext_k, 'n_bi': ext_k - s + 1}


def _force_end(bis, start, direction, retrace=0.08):
    """硬性兜底：防止一条线段无限延伸（曾出现 32 笔拖一线段、反向跌 25% 未终结）。

    破坏条件（满足其一）：
      1) 反向笔相对段内极值回撤 >= retrace（默认 8%）；
      2) 反向笔创出比线段起点更极端的新极值（up 段跌破起点 / down 段升破起点）。
    极值只在**同向笔**上取，终结点也强制落在同向笔——否则会切出
    "down 段终点 60.09 高于起点 58.85"这类方向相反的假段（真实踩过的坑）。
    """
    if start + 2 >= len(bis):
        return None
    base = bis[start]['start_val']
    ext_val, ext_k = base, start
    for k in range(start, len(bis)):
        b = bis[k]
        if b['dir'] == direction:          # 同向笔：只更新极值
            v = b['end_val']
            if (direction == 'up' and v > ext_val) or (direction == 'down' and v < ext_val):
                ext_val, ext_k = v, k
            continue
        rev = min(b['start_val'], b['end_val']) if direction == 'up' else \
              max(b['start_val'], b['end_val'])
        pullback = ((ext_val - rev) / ext_val if direction == 'up' else
                    (rev - ext_val) / ext_val) if ext_val > 0 else 0.0
        new_extreme = (rev < base) if direction == 'up' else (rev > base)
        if pullback >= retrace or new_extreme:
            e = min(max(ext_k, start + 2), len(bis) - 1)
            while e > start and bis[e]['dir'] != direction:
                e -= 1
            return e
    return None


def _can_be_seg(bis, s, direction):
    """反向走势能否独立成段：从 s 起至少三笔，且首三笔有公共重叠区间。
    direction 是**前一段**的方向，反向走势即 dir != direction。"""
    if s + 2 >= len(bis):
        return False
    three = bis[s:s + 3]              # 连续三笔（方向严格交替）
    if three[0]['dir'] == direction:  # 必须从反向笔起
        return False
    lows = [min(x['start_val'], x['end_val']) for x in three]
    highs = [max(x['start_val'], x['end_val']) for x in three]
    return max(lows) < min(highs)     # 三笔有公共重叠区间


def build_segments(bis):
    """线段划分（第 67 课）：线段的破坏只由特征序列分型决定。

    缠师原文的判定链：
      ① 线段至少三笔，且前三笔有重叠；
      ② 向上线段的特征序列 = 它的**向下笔**（向下线段取向上笔）；
      ③ 特征序列按 K 线包含规则处理（方向取线段方向）；
      ④ 特征序列出现**顶分型**（向下线段为底分型）→ 线段被破坏；
      ⑤ 若分型第 1、2 元素间有缺口，需反向特征序列也出现分型才确认
         （第 67 课"第二种情况"）。
    除此之外没有任何"回撤 8%"之类的兜底——那是旧版自造的规则。
    """
    if len(bis) < 3:
        return []
    segs, start, n = [], 0, len(bis)
    while start < n:
        direction = bis[start]['dir']
        feats = _feature_elements(bis, start, direction)
        end_bi = None
        if len(feats) >= 3:
            std = _merge_feature(feats, direction)
            for t in range(1, len(std) - 1):
                if not _feature_fx(std, direction, t):
                    continue
                b = std[t]                     # 分型中间元素 = 反向笔
                cand = b['bi'] - 1             # 线段终点 = 它前面那根同向笔
                if cand < start + 2:           # 线段至少 3 笔
                    continue
                a = std[t - 1]
                # 【V6.2】删掉两道自造校验，线段终结只认第 67 课的特征序列分型：
                #   ① _can_be_seg（反向要三笔重叠）——缠论里这是"线段被线段破坏"
                #      的含义，但第 67 课已把它精确化为"特征序列出现分型"，分型
                #      本身就是反向线段成立的证据，不必再额外校验；
                #   ② "终点必须越过起点"——完全自造。北纬 seg14 从 7.07 起，
                #      首个顶分型高点 6.88 低于起点，被此校验否决，导致 7.07→8.35
                #      后的下跌段被吞、整段拖成 7.07→11.90 直插尖顶的一笔。
                #   实测两版方向矛盾都是 0、中枢完全一致，纯分型版段数 454→519，
                #  把被错误合并的段拆开（北纬尾部 7.07→8.35 涨、8.35→5.39 跌）。
                if not _feature_gap(a, b, direction) or \
                        _confirm_after_gap(bis, b['bi'], direction):
                    end_bi = cand
                    break
        if end_bi is None:
            # 无分型 = 线段尚未走完，终点取剩余同向笔的极值笔
            e = n - 1
            while e > start and bis[e]['dir'] != direction:
                e -= 1
            if e <= start:
                segs.append(_make_seg(bis, start, n - 1, direction))
            else:
                segs.append(_make_seg(bis, start, e, direction))
            break
        seg = _make_seg(bis, start, end_bi, direction)
        if seg['ei'] <= start:             # 极值就在起点笔：该分型无效，跳过这一笔
            start += 1
            continue
        segs.append(seg)
        start = seg['ei'] + 1
    return segs


# ---------------- 5. 中枢（三线段重叠 + 9段升级 / 扩张新生） ----------------
def _build_zs_from(units, label='seg', bars=None):
    """中枢构造 V5.1（走势类型内顺序扫描，严格按第 17/18/20/59 课）。

    【V5.1 关键修正：中枢命名与区间取边对齐缠师原义】
      上升中枢（上涨走势中的中枢）= 下-上-下 → 区间取**两条向下段**；
      回调中枢（下跌走势中的中枢）= 上-下-上 → 区间取**两条向上段**。
    V5.0 的取边逻辑与此一致，但把名称挂反了（把上升走势的中枢叫"回调中枢"），
    且末尾用"进入段/离开段幅度"复核方向，会把已按进入段取好边的中枢改标成
    相反方向——标签与两条边方向对不上，正是"涨跌混枢"的第二处根因。
    一条 下-上-下 里只有一条向上段，故"取两条向上段"只可能指 上-下-上，
    两条边的方向恒与走势方向相反，方向只能由进入段结构确定，不能由幅度投票。

    三段里 u1 与 u3 同向，正是这两条边；u2 是反向连接段，它的端点属于
    走势那一侧，不参与 ZD/ZG。V4.0 用三段全交集（max(l1,l2,l3)），
    等于把 u2 的端点也算进区间——这是"涨跌混做一枢"的第一处根因。

    【第二处根因：反向重解释】
    V4.0 候选失败时 `pos += 1`，下一段的进入方向必然相反，于是同一批段会被
    重新解释成相反方向的走势。威尔高日线 [36.82,39.84] 先被算成
    "上涨走势中的回调中枢"（进入 seg6 up），又被算成"下跌走势中的回升中枢"
    （进入 seg7 down）。V5.0 失败时 `pos += 2`（保持方向），只有中枢真正
    完成（`pos = j`）才允许翻转——翻转必须由"离开中枢"造成，不能由滑窗造成。

    其余约束：
      1) 进入段：pos 指向进入段，构件为 pos+1 / pos+2 / pos+3（第 17 课文）；
         进入段必须真的"从区间外把价格送进区间"，起点已在区间内的 0.6% 连接段
         不算进入段（北纬 7.78→7.83），此种情形 pos += 1 重找，而不是就地改方向；
      2) 构件级别：构件幅度 > max(2W, 低点 50%) 视为本级别趋势，不作构件；
      3) 9 段升级：第 59 课「已延伸 9 段，成为更大级别中枢」，满 9 段截断；
      4) 方向归属：dir 恒等于进入段方向（中枢所隶属的走势类型方向），
         不再用进入/离开段的幅度做投票式改标。

    延伸（第 20 课）：区间重叠即延伸，GG/DD 取枢内所有段的高低极值；
    最后一段仍在走，不参与（第 18 课"前三个走势类型都是完成的"）。
    """
    def rng(u):
        # 【V6.1】中枢区间取笔/段覆盖K线的真实高低点，不取端点值。
        # 文章标准：「边界落在重叠区真实的高低点上」。笔的端点是分型值，
        # 内部可能有更极端的K线（北纬 101 笔里 19 笔、威尔高 80 笔里 20 笔），
        # 只用端点会漏掉真实重叠边界。有 bars 就用真实极值，否则退回端点值。
        if bars is not None:
            return _seg_range(bars, u)
        a, b = u['start_val'], u['end_val']
        return (a, b) if a <= b else (b, a)

    raw = []
    n = len(units)
    pos = 0
    while pos + 3 < n:
        enter = units[pos]
        d = enter['dir']                    # 走势类型方向 = 进入段方向
        u1, u2, u3 = units[pos + 1], units[pos + 2], units[pos + 3]
        (l1, h1), (l2, h2), (l3, h3) = rng(u1), rng(u2), rng(u3)
        # 【V5.0 区间只取反向段】第 20 课："中枢区间由与中枢形成方向一致的
        # 次级别走势类型的区间重叠确定"。三个构件里 u1 与 u3 同向（段严格交替），
        # 是中枢的两条边；u2 是反向的连接段，它的端点属于走势那一侧，
        # 一旦让 u2 参与 ZD/ZG，上涨段的区间和下跌段的区间就混进了同一个中枢。
        #   上升中枢（上涨走势）= 下-上-下，两条边是向下段；
        #   回调中枢（下跌走势）= 上-下-上，两条边是向上段。
        # 中枢归哪一种只由进入段结构决定，见下方 ok_enter 约束。
        ZD, ZG = max(l1, l3), min(h1, h3)
        if ZD >= ZG:
            # 【V6.6 纪律】ZD>=ZG=不重叠=此处无中枢。上涨走势末尾取「下-上-下」
            # 不重叠时，禁止改成「上-下-上」去凑一个下跌形态的中枢——那会把
            # 进入段/离开段当成中枢构件（五粮液 76.36–77.30 错图即此）。无就是无。
            pos += 2
            continue
        W = ZG - ZD
        # 【V6.4 删幅度判据·按缠论】中枢成立与否只看"三笔是否重叠"(ZD<ZG)，
        # 重叠区再窄也是本级别中枢，只是级别低——级别由走势递归处理，不靠幅度。
        # 旧版 W < 0.25×三段平均幅度 是我自造的百分比门槛，用幅度冒充结构，
        # 会把"三笔在同一价位来回穿"直接判死。但缠论里那也是中枢（低级别），
        # 应由走势类型/级别递归去过滤，而不是在这里用百分比砍掉。已删。
        # 【进入段必须来自区间外侧】第 17 课：中枢由"一个次级别走势类型进入"后
        # 形成，进入段要真的把价格从区间外送进区间，才配当进入段。
        # 若它的起点已在 [ZD,ZG] 之内（北纬 2026-04 的 7.78→7.83，0.6% 连接段），
        # 说明 pos 停错了位置——真正的进入段是后一段，故 pos += 1 重找。
        # 这一步是"结构性找进入段"，与 V4.0 的"按幅度投票改方向"不同：
        # 改的是 pos（重新找进入段），不是给同一批段贴相反标签。
        if d == 'up':
            ok_enter = enter['start_val'] <= ZD and enter['end_val'] >= ZD
        else:
            ok_enter = enter['start_val'] >= ZG and enter['end_val'] <= ZG
        if not ok_enter:
            pos += 1
            continue
        # 【V6.4 删构件幅度门槛·按缠论】构件是否是"次级别走势类型"，要看它在
        # 次级别图上是不是一个完成的走势（有无自己的中枢），不是看它幅度大不大。
        # 旧版"幅度 > max(2W, 0.5×低点) 就不作构件"是拿幅度冒充级别：
        #   - 中际旭创 bi63 106.50→67.20 幅度 −37%，30 分上却是一个带 101.68–102.64
        #     中枢的完整下跌走势，是合法次级别进入段，却被幅度门误杀；
        #   - 北纬 6.98→14.39 +106%，30 分上带中枢的独立上涨，同理。
        # 全池脚本拉不到历史 30 分钟，故脚本版保留"日线笔≈次级别线段"的近似
        # （缠师认可"大级别可用笔构筑中枢"），构件级别交给后续走势递归，不再用幅度。已删。
        GG, DD = max(h1, h2, h3), min(l1, l2, l3)
        j = pos + 4
        while j < n - 1:                       # 最后一段仍在走，不参与
            ulo, uhi = rng(units[j])
            if uhi < ZD or ulo > ZG:
                break                          # 完全不重叠：离开
            if ZD <= units[j]['end_val'] <= ZG:
                # 终点仍在中枢区间内 = 还在中枢里震荡，延伸
                GG = max(GG, uhi)
                DD = min(DD, ulo)
                j += 1
            else:
                # 终点出界 = 离开。第 20 课："离开不算数，回抽触不触及才算数"——
                # 必须看下一段回抽是否**回到** [ZD,ZG]。回到则仍属本中枢（扩张），
                # 不回则三买/三卖成立，中枢到此完成。
                # 注意"回到"取字面义：回抽段终点必须落在 [ZD,ZG] 内。
                # 若只按"区间重叠"判，一段从 ZD 下方向上一路突破到 11.68 的暴涨
                # 也会因起点 5.70 落在区间附近而被当成"回抽"，把主升浪吞进中枢。
                if j + 1 < n - 1:
                    nlo, nhi = rng(units[j + 1])
                    if ZD <= units[j + 1]['end_val'] <= ZG:
                        GG = max(GG, uhi, nhi)
                        DD = min(DD, ulo, nlo)
                        j += 2
                        if j - (pos + 1) >= 9:
                            break
                        continue
                break
            if j - (pos + 1) >= 9:             # 第 59 课：9 段升级
                break
        m = j - (pos + 1)
        # 离开幅度：中枢收尾那一段越过区间边界的距离（未越界记 0）。
        # 只用于区分"贴着中枢边缘的假突破"与"真正出走"：
        # < 1.5W 说明只是试探、价格随后被拉回，属同一中枢的延伸；
        # > 1.5W 是有效离开（三买/三卖成立），此后形成的中枢不得再合并。
        if j < n:
            _ev = units[j]['end_val']
            leave_amp = round((_ev - ZG) if _ev > ZG else ((ZD - _ev) if _ev < ZD else 0.0), 3)
        else:
            leave_amp = None
        raw.append({'start': u1['start'], 'end': units[j - 1]['end'],
                    'ZD': round(ZD, 2), 'ZG': round(ZG, 2),
                    'GG': round(GG, 2), 'DD': round(DD, 2),
                    'si': pos + 1, 'ei': j - 1, 'entry': pos,
                    # 【V5.1】中枢的方向归属 = 进入段方向 = 所受走势类型方向。
                    # 上升中枢（上涨走势）= 下-上-下，两条边是向下段；
                    # 回调中枢（下跌走势）= 上-下-上，两条边是向上段。
                    # 两条边的方向恒与 dir 相反，两者不可混用同一区间。
                    'dir': d,
                    'kind': '上升中枢' if d == 'up' else '回调中枢',
                    'edge_dirs': (u1['dir'], u3['dir']),
                    'n_seg': m, 'n_bi': m,   # 两个键同值，兼容下游
                    'leave_amp': leave_amp,
                    'level': 'upgrade' if m >= 9 else 'base',
                    'level_up': m >= 9})
        pos = j

    # 【V5.1 删除幅度投票】V5.0 在此处用"进入段/离开段谁幅度大"重定方向，会把
    # 已按进入段取好边的中枢改标成相反方向：北纬 2026-04 中枢的两条边都是向下段
    # （上升中枢的取边），却被离开段（-20%）改标成下跌走势的中枢，标签与两条边
    # 方向相反——涨跌又混到一起。现在方向只认结构：
    #   dir = 进入段方向；两条边方向必须严格与 dir 相反，否则丢弃该中枢。
    keep = []
    for z in raw:
        want = 'down' if z['dir'] == 'up' else 'up'
        e1, e2 = z['edge_dirs']
        if not (e1 == want and e2 == want):
            continue
        ent = units[z['entry']] if z['entry'] < len(units) else None
        lev = units[z['ei'] + 1] if z['ei'] + 1 < len(units) else None
        z['enter_dir'] = ent['dir'] if ent else None
        z['leave_dir'] = lev['dir'] if lev else None
        z['trend'] = z['dir']
        keep.append(z)
    raw = keep

    # 【V5.1 同向重叠合并】第 20 课中枢中心定理一：区间重叠即延伸。
    # 相邻、**同向**、[ZD,ZG] 重叠的两个中枢，是同一个中枢被两次截断
    # （离开未成立、价格又回到区间内），必须合为一个：
    #   区间取交集（重叠部分才是中枢的核心），起止取并集，GG/DD 取并集，
    #   段数按跨度重算，≥9 段升级。
    # 方向不同的两个中枢即便区间重叠也不合并——那是走势类型换了
    # （上涨走势的中枢 vs 下跌走势的中枢），合并就是"涨跌混枢"。
    merged = []
    for z in raw:
        if merged:
            p = merged[-1]
            same = p['dir'] == z['dir']
            ov = not (z['ZG'] < p['ZD'] or z['ZD'] > p['ZG'])
            cont = z['entry'] == p['ei'] + 1
            wp = p['ZG'] - p['ZD']
            # 【V6.4 删幅度假突破判据·按缠论】离开是否成立看"是否触及/回到区间"，
            # 缠论第20课以"回抽触及中枢"定扩张，不用"离开幅度≤1.5W"这种百分比。
            # 同向+区间重叠+时间连续已足够判"同一中枢的两次震荡"，fake 恒真。
            if same and ov and cont:
                # 区间保持"成立时"的那一组（第 20 课：区间由第一、三段定，延伸不改），
                # 不做逐次取交集——否则长平台每合一次就窄一分，最后磨成一条线。
                p['GG'] = max(p['GG'], z['GG'])
                p['DD'] = min(p['DD'], z['DD'])
                p['end'] = z['end']
                p['ei'] = z['ei']
                nk = 'n_seg' if 'n_seg' in p else 'n_bi'
                p[nk] = z['ei'] - p['si'] + 1
                p['level'] = 'upgrade' if p[nk] >= 9 else 'base'
                p['level_up'] = p[nk] >= 9
                p['merged'] = p.get('merged', 0) + 1
                p.setdefault('absorbed', []).append([z['ZD'], z['ZG'], z['start'], z['end']])
                continue
        merged.append(z)
    raw = merged

    # 扩张（第 20 课）：两个同级别中枢 [ZD,ZG] 不重叠、波动区间 [DD,GG] 重叠
    # → 合成一个高一级中枢；[DD,GG] 完全不重叠 → 新生（趋势延续，级别不变）。
    for k in range(1, len(raw)):
        p, c = raw[k - 1], raw[k]
        zs_gap = c['ZG'] < p['ZD'] or c['ZD'] > p['ZG']
        vol_ov = not (c['GG'] < p['DD'] or c['DD'] > p['GG'])
        if zs_gap and vol_ov:
            # 区间不重叠、波动区间重叠 → 扩张（第 20 课）
            c['level'] = 'expand'
            c['expand_of'] = k - 1
        elif not zs_gap and p['dir'] == c['dir']:
            # 区间重叠却没能合并（时间不连续 / 离开幅度过大）→ 同一价格带上的
            # 两次独立盘整，日线本级不能算一个中枢，标扩张、级别上移
            c['level'] = 'expand'
            c['overlap_prev'] = True
            c['expand_of'] = k - 1

    return raw

def build_zhongshu(segs, bars=None):
    """本口径：三线段（次级别走势类型）重叠构造中枢。"""
    return _build_zs_from(segs, label='seg', bars=bars)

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

def _seg_bars(bars, seg):
    """线段覆盖的 K 线（按日期定位）。"""
    s, e = seg['start'], seg['end']
    return [b for b in bars if s <= b['day'] <= e]

def _seg_range(bars, seg):
    """线段区间内的 (最低价, 最高价)。必须用区间真实极值，不能用端点值代替：
    回试段若中途深跌再拉回端点上方，用 end_val 会漏判"跌回中枢"。"""
    bs = _seg_bars(bars, seg)
    if not bs:
        return (min(seg['start_val'], seg['end_val']),
                max(seg['start_val'], seg['end_val']))
    return min(b['l'] for b in bs), max(b['h'] for b in bs)

def _low_day(bars, seg):
    bs = _seg_bars(bars, seg)
    return min(bs, key=lambda b: b['l'])['day'] if bs else seg['end']

def _high_day(bars, seg):
    bs = _seg_bars(bars, seg)
    return max(bs, key=lambda b: b['h'])['day'] if bs else seg['end']

def _trend_before(zs, day, kind):
    """【V6.7 缠师第15/20/21课】一类买卖点的趋势前提。
    第15课原文：'没有趋势，没有背驰。在盘整中是无所谓背驰的'。
    第20课中枢中心定理二：'后GG<前DD 等价于下跌延续；后DD>前GG 等价于上涨延续'。
    第21课：'一个上涨趋势确定后，不可能再有一类与二类买点'。
    故一买/一卖前方必须有≥2个已完成且同向逐级移动的中枢，否则只是盘整背驰，不得报一类。
    返回 (是否成立, 前方中枢数, 判据说明)。
    """
    before = [z for z in zs if z['end'] <= day]
    if len(before) < 2:
        return False, len(before), '前方同向中枢不足2个(盘整)'
    p, l = before[-2], before[-1]
    if kind == 'bottom':
        ok = l['GG'] < p['DD']
        why = '后GG %.2f vs 前DD %.2f（下跌趋势=%s）' % (l['GG'], p['DD'], '是' if ok else '否')
    else:
        ok = l['DD'] > p['GG']
        why = '后DD %.2f vs 前GG %.2f（上涨趋势=%s）' % (l['DD'], p['GG'], '是' if ok else '否')
    return ok, len(before), why

# ============ V2.5 三买/三卖回试粒度 ============
# 缠论原文："一个次级别走势类型向上离开中枢，然后以一个次级别走势类型回试"。
# 原实现把"次级别走势类型"直接等同于"线段"，而线段至少 3 笔 —— 等于强制
# 回试必须走完一个次级别趋势，把"回抽一笔就续涨"的强势结构全部排除；
# 且回试低点取整条线段最低，必然等到跌到深处才确认，点位偏低。
# 改为一笔：回试 = 离开段最后一笔之后的第一笔反向笔，其低点/高点即回试极值。
# 止跌验证同步降到笔级：该笔之后任何一笔再破极值，即判三买/三卖破坏。
# 'bi' 为默认实战口径；'seg' 保留旧行为以便 A/B 对比。
SAN_RETEST_UNIT = 'bi'
# 只判最近 N 个中枢（当下性约束）。回测统计历史样本时可临时放大。
SAN_LOOKBACK_ZS = 8      # 笔中枢数量多，回看窗口相应放宽（原 2 只够线段中枢）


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
            # 【V6.7】缠师铁律"没有趋势没有背驰"：一买前方须有≥2同向中枢逐级降低，
            # 一卖前方须有≥2同向中枢逐级抬高；否则是盘整背驰，不得冒充趋势一类买卖点。
            tok, nz, twhy = _trend_before(zs, pday, kind)
            if not tok:
                continue
            pts.append({'type': ptype, 'day': pday, 'val': round(val, 1),
                        'note': f"自动背驰 {r['置信度']} 主{r['主维度命中']}/3 辅{int(r['综合分']-r['主维度命中']>0)}；趋势前提:{twhy}",
                        'conf': r['置信度'], 'si': k})
            one_buy_idx[k] = (ptype, val)
            # 二类：一类后【第一个反向线段】的终点不破一类极点。
            # 一买→先反弹(向上段)→再回抽(向下段)，二买=回抽段的低点，不是反弹高点。
            # 用线段而非笔：笔级回抽太密，会把一买后的第一次小反弹误当二买。
            rev = 'down' if kind == 'bottom' else 'up'
            back = next((x for x in segs[k+1:] if x['dir'] == rev), None)
            if back:
                # 【V6.7】二类=一买后第二段次级别走势的低点。破不破前低必须用
                # 回抽段的【区间真实极值】，不能用端点值——与中枢用真实高低点同理，
                # 回抽段若中途下探再拉回端点上方，用 end_val 会漏判"破前低"。
                blo, bhi = _seg_range(bars, back)
                bval = blo if kind == 'bottom' else bhi
                bday = _low_day(bars, back) if kind == 'bottom' else _high_day(bars, back)
                good = (bval > val) if kind == 'bottom' else (bval < val)
                # 二类名称必须跟一类方向一致：一买→二买，一卖→二卖。
                if kind == 'bottom':
                    b2type = '二买' if good else '二买失败'
                    note2 = '一买后首次回抽段真实低点%.2f不破前低%.2f' % (bval, val) if good else \
                            '回抽段真实低点%.2f破前低%.2f，二类不成立' % (bval, val)
                else:
                    b2type = '二卖' if good else '二卖失败'
                    note2 = '一卖后首次回抽段真实高点%.2f不破前高%.2f' % (bval, val) if good else \
                            '回抽段真实高点%.2f破前高%.2f，二类不成立' % (bval, val)
                pts.append({'type': b2type, 'day': bday,
                            'val': round(bval, 1),
                            'note': note2,
                            'si': back.get('si'),   # 二类自身所在线段
                            'src_si': k})           # 来源一类点所在线段
    # ---------- 三类（基于线段中枢） ----------
    # 三买的本质：次级别走势向上离开中枢 → 次级别回调 → 回调低点不进中枢。
    # 三个硬约束决定"回调"是否成立，缺一不可，否则会把暴涨后的任意回踩、
    # 甚至中枢内部的震荡都标成三买：
    #   ① 回试低点必须高于 ZG（不跌回中枢）；
    #   ② 回试低点不能离 ZG 太远（>6% 已走出本级别，属上涨中继）；
    #   ③ 回试幅度不能吞掉离开段的绝大部分（>75% 是反向趋势，不是回调）。
    # 另加中枢自身的有效性门槛（段数/宽度）与"只判最近 2 个中枢"的当下性约束。
    SAN_MAX_DIST = 0.06      # 回试低点高出 ZG 的上限
    SAN_MAX_DROP = 0.30      # 回试自离开段高点的最大跌幅（超过即暴跌，非回调）
    SAN_MAX_NSEG = 9         # 中枢段数上限（9 段已升级为更大级别）
    SAN_MIN_WIDTH = 0.008    # 中枢宽度下限：笔中枢比线段中枢窄得多（30 分常见 1–2%），原 2.5% 会把它们全滤掉
    # 【V2.5 口径修正】回试的粒度由模块级 SAN_RETEST_UNIT 控制（见文件头），
    # 便于 A/B 对比：'bi' 实战口径 / 'seg' 旧口径。
    # 【V6.5 缠论口径】三买只锚定"最新一个中枢"：当下性由最新中枢锁定，
    # 上离开+下回抽不回中枢，全部在这一个中枢上确认。旧版扫最近 SAN_LOOKBACK_ZS 个，
    # 会把历史中枢的旧三买也报出来，不是当下信号。

    for zi, z in enumerate(zs):
        if zi < len(zs) - 1:          # 只取最新 1 个中枢（V6.5）
            continue
        width = (z['ZG'] - z['ZD']) / z['ZD'] if z['ZD'] else 0.0
        if z['n_seg'] > SAN_MAX_NSEG or width < SAN_MIN_WIDTH:
            continue
        # 【bug 修复】z['ei'] 是线段数组下标，s['si'] 是笔数组下标。
        # 旧写法 `s['si'] > z['ei']` 拿两个不同量纲的下标比较，
        # 中枢内部的线段几乎全部满足条件，等于把中枢内任意上冲回踩都当三买。
        #
        # 另：中枢的 ei 取的是"与中枢区间有重叠的最后一段"，而离开段本身
        # 往往就是这最后一段（从 ZD 涨穿 ZG），所以离开段必须从中枢起始
        # 线段开始找，不能只从 ei+1 开始。
        hit = None
        # 【V6.5】最新中枢口径：离开段从中枢最后一段(ei)起，一直扫到结尾，
        # 找第一次"上穿ZG+回抽不回中枢"。中枢震荡（上穿后回抽跌回ZG）会被
        # 条件一自然否掉、继续找下一次，不会误报——这就是"上下确认"。
        # 旧版 _k1=ei+1 只扫中枢后第一段，只适用于历史中枢（ei 离末尾远）；
        # 锁定最新中枢后 ei 就是倒数几笔，必须放开到结尾才找得到离开段。
        _k0 = max(z['si'], z['ei'])
        # 【V6.0】中枢是笔中枢，si/ei 是**笔**下标，离开段必须到 bis 里找。
        _k1 = len(bis) - 2
        bi0 = None
        for k in range(_k0, _k1 + 1):
            s = bis[k]
            if s['dir'] != 'up':
                continue
            s_lo, s_hi = _seg_range(bars, s)
            if not (s_lo <= z['ZG'] < s['end_val']):
                continue                      # 未从中枢内向上穿越 ZG
            if s['end_val'] <= z['ZG'] * 1.005:
                continue                      # 仅冒头 0.5% 以内，仍属中枢波动
            # 回试粒度：默认按"一笔"判，见 SAN_RETEST_UNIT 注释。
            pend_now = False
            if SAN_RETEST_UNIT == 'bi':
                # 【V6.0】笔的 'ei' 是它在 bars 里的 K 线下标，不是笔数组下标。
                # 用 s['ei']+1 去索引 bis 会跳到尾部（002884 的 bi68 ei=81），
                # 判成"回试还没出现"，三买因此全池归零。回试笔就是 k+1。
                bi0 = k + 1
                if bi0 >= len(bis):
                    continue                  # 离开段刚收在最后一笔，回试笔还没出现
                back = bis[bi0]
                if back['dir'] != 'down':
                    continue
                if bi0 == len(bis) - 1:
                    # 回试笔就是最后一笔：低点仍可能延伸，只能算待确认。
                    pend_now = True
                later_units = bis[bi0 + 1:]
            else:
                back = segs[k + 1]
                if back['dir'] != 'down':
                    continue                  # 紧邻不是回试，则本次不算
                later_units = segs[k + 2:]
            if back['end'] < z['end']:
                continue                      # 回试仍在中枢时间范围内：中枢尚未结束
            b_lo, b_hi = _seg_range(bars, back)
            b_day = _low_day(bars, back)
            # 【条件一】回试低点必须严格高于 ZG（不跌回中枢）。
            if b_lo <= z['ZG']:
                hit = ('fail', s, back, b_lo, b_hi, b_day, None, k,
                       '回试低点%.2f跌回ZG%.2f' % (b_lo, z['ZG']))
                continue                      # 本段不是离开段，继续看下一段
            # 【条件二·止跌】
            # 笔口径只验证"回试之后的第一次回踩"：回试一笔(down)→反弹一笔(up)
            # →二次回踩一笔(down)，若二次回踩跌破回试低点，说明反弹夭折、三买破坏。
            # 不要求"永不再破"——三买后涨两成再回调 8% 跌破当初低点是正常的，
            # 那属于持仓止损，不该反向否定三买。旧线段口径则是全程不得跌破，
            # 等于用持仓期的波动来否定建仓信号，偏严。
            # 【V6.0 删掉"二次回踩"否决】三买的定义只有一条：离开中枢后第一次
            # 回抽**不跌回中枢**。回抽之后再创新低属于三买后的走弱（该由止损管），
            # 不构成"三买不成立"——用后市的波动去否定建仓信号，等于永远开不了仓。
            # 旧版这条曾把 002884 2026-11-05 那个标准三买（16.64 > ZG 15.92）
            # 直接否掉，全池日线/30 分钟三买因此归零。
            if False:
                pass
            else:
                low_later = min((_seg_range(bars, x)[0] for x in later_units), default=None)
                if low_later is not None and low_later < b_lo:
                    hit = ('fail', s, back, b_lo, b_hi, b_day, None, k,
                           '回试低点%.2f被后续跌破至%.2f' % (b_lo, low_later))
                    continue
            dist = b_lo / z['ZG'] - 1
            drop = (s_hi - b_lo) / s_hi if s_hi > 0 else 0.0
            if dist > SAN_MAX_DIST or drop > SAN_MAX_DROP:
                # 离 ZG 太远 / 自高点暴跌：本位置不构成本级别三买，
                # 但后面可能形成新的"离开—回试"，继续往后找。
                continue
            hit = ('ok', s, back, b_lo, b_hi, b_day, (dist, drop), k, None)
            break
        if not hit:
            continue
        kind, s, back, b_lo, b_hi, b_day, extra, k0, failmsg = hit
        if kind == 'fail':
            pts.append({'type': '三买失败', 'day': b_day, 'val': round(b_lo, 1),
                        'zg': z['ZG'], 'si': k0,
                        'note': '%s，三买不成立' % failmsg})
            continue
        dist, drop = extra
        # 回试若是最后一笔/最后一根线段，说明回试仍在进行：低点可能继续下探，
        # 这个"三买"只是当前暂未被跌破，不能等同于已完成确认。
        if SAN_RETEST_UNIT == 'bi':
            pend = pend_now
            r2 = 'none' if pend else ('wait' if bi0 + 2 >= len(bis) else 'done')
        else:
            pend = (back is segs[-1])
            r2 = 'none'
        pts.append({'type': '三买', 'day': b_day, 'val': round(b_lo, 1),
                    'zg': z['ZG'], 'hi': round(b_hi, 1), 'pending': pend, 'si': k0,
                    'dist_zg': round(dist * 100, 1), 'drop': round(drop * 100, 1),
                    'n_seg': z['n_seg'], 'width': round(width * 100, 1),
                    'unit': SAN_RETEST_UNIT, 'retest2': r2,
                    'note': '回试%s低点%.2f高于ZG%.2f(+%.1f%%)，自高点回落%.1f%%%s%s'
                            % ('一笔' if SAN_RETEST_UNIT == 'bi' else '段',
                               b_lo, z['ZG'], dist * 100, drop * 100,
                               '，回试进行中' if pend else '',
                               '，二次回踩待现' if r2 == 'wait' else '')})

    # ---------- 三类卖点（对称口径） ----------
    for zi, z in enumerate(zs):
        if zi < len(zs) - SAN_LOOKBACK_ZS:
            continue
        width = (z['ZG'] - z['ZD']) / z['ZD'] if z['ZD'] else 0.0
        if z['n_seg'] > SAN_MAX_NSEG or width < SAN_MIN_WIDTH:
            continue
        hit = None
        # 离开段只可能是"中枢最后一段(ei)"或"中枢后第一段(ei+1)"。
        # 从 z['si'] 起扫会把中枢内部的反复穿越全当成离开，这正是旧口径
        # 把箱体震荡标成三买的第二个来源（第一个是量纲 bug）。
        _k0 = max(z['si'], z['ei'])
        _k1 = min(len(bis) - 2, z['ei'] + 1)
        bi0 = None
        pend_now = False
        for k in range(_k0, _k1 + 1):
            s = bis[k]
            if s['dir'] != 'down':
                continue
            s_lo, s_hi = _seg_range(bars, s)
            if not (s['end_val'] < z['ZD'] <= s_hi):
                continue
            if s['end_val'] >= z['ZD'] * 0.995:
                continue
            if SAN_RETEST_UNIT == 'bi':
                # 【V6.0】笔的 'ei' 是它在 bars 里的 K 线下标，不是笔数组下标。
                # 用 s['ei']+1 去索引 bis 会跳到尾部（002884 的 bi68 ei=81），
                # 判成"回试还没出现"，三买因此全池归零。回试笔就是 k+1。
                bi0 = k + 1
                if bi0 >= len(bis):
                    continue
                back = bis[bi0]
                if back['dir'] != 'up':
                    continue
                if bi0 == len(bis) - 1:
                    pend_now = True
                later_units = bis[bi0 + 1:]
            else:
                back = segs[k + 1]
                if back['dir'] != 'up':
                    continue
                later_units = segs[k + 2:]
            if back['end'] < z['end']:
                continue
            b_lo, b_hi = _seg_range(bars, back)
            b_day = _high_day(bars, back)
            # 【条件一】回抽高点必须严格低于 ZD（不升回中枢）。
            if b_hi >= z['ZD']:
                hit = ('fail', s, back, b_hi, b_day, None, k,
                       '回抽高点%.2f升回ZD%.2f' % (b_hi, z['ZD']))
                continue                      # 本段不是离开段，继续看下一段
            # 【条件二·止跌】笔口径只验证回抽后的第一次反抽（bi0+2 的 up 笔）。
            if SAN_RETEST_UNIT == 'bi':
                if bi0 + 2 < len(bis) and bis[bi0 + 2]['dir'] == 'up':
                    d2_hi = _seg_range(bars, bis[bi0 + 2])[1]
                    if d2_hi > b_hi:
                        hit = ('fail', s, back, b_hi, b_day, None, k,
                               '回抽一笔后二次反抽升破%.2f' % d2_hi)
                        continue
            else:
                high_later = max((_seg_range(bars, x)[1] for x in later_units), default=None)
                if high_later is not None and high_later > b_hi:
                    hit = ('fail', s, back, b_hi, b_day, None, k,
                           '回抽高点%.2f被后续升破至%.2f' % (b_hi, high_later))
                    continue
            dist = 1 - b_hi / z['ZD']
            rise = (b_hi - s_lo) / s_lo if s_lo > 0 else 0.0
            if dist > SAN_MAX_DIST or rise > SAN_MAX_DROP:
                continue
            hit = ('ok', s, back, b_hi, b_day, (dist, rise), k, None)
            break
        if not hit:
            continue
        kind, s, back, b_hi, b_day, extra, k0, failmsg = hit
        if kind == 'fail':
            pts.append({'type': '三卖失败', 'day': b_day, 'val': round(b_hi, 1),
                        'zd': z['ZD'], 'si': k0,
                        'note': '%s，三卖不成立' % failmsg})
            continue
        dist, rise = extra
        pend = pend_now if SAN_RETEST_UNIT == 'bi' else (back is segs[-1])
        pts.append({'type': '三卖', 'day': b_day, 'val': round(b_hi, 1),
                    'zd': z['ZD'], 'dist_zd': round(dist * 100, 1), 'si': k0,
                    'rise': round(rise * 100, 1), 'pending': pend,
                    'unit': SAN_RETEST_UNIT,
                    'note': '回抽%s高点%.2f低于ZD%.2f(-%.1f%%)'
                            % ('一笔' if SAN_RETEST_UNIT == 'bi' else '段',
                               b_hi, z['ZD'], dist * 100)})
    # 同一(日期,价位)只能留一条标注：按优先级保留最可信者。
    # 原来只处理"成立 vs 失败/待确认"，漏掉"失败 vs 失败""待确认 vs 失败"，
    # 导致同一价位同时挂"三买失败+二买失败""三买待确认+三卖失败"等矛盾标注。
    # 三买/三卖优先于二类：同价位同时出现"二买+三买"时，
    # 三买是"离开中枢后回试不破"的更强结构，被二买吃掉会让扫描器漏掉。
    priority = {'一买':0,'一卖':0,'三买':1,'三卖':1,'二买':2,'二卖':2,
                '三买待确认':3,'三卖待确认':3,'三买失败':5,'三卖失败':5,
                '二买失败':6,'二卖失败':6}
    pts.sort(key=lambda p: (p['day'][:16], round(p['val'],1), priority.get(p['type'], 9)))
    dedup = []
    for p in pts:
        key = (p['day'][:16], round(p['val'], 1))
        # 同价位已有任意标注：因按优先级排序，留下的就是最高优先级的那条。
        # 但若是同向且都成立（如二买与三买同价），这是共振而非冲突，须在 note 里留痕。
        prev = next((q for q in dedup
                     if q['day'][:16] == key[0] and round(q['val'], 1) == key[1]), None)
        if prev is not None:
            same_side = ('买' in prev['type']) == ('买' in p['type'])
            if same_side and '失败' not in prev['type'] and '失败' not in p['type']:
                if p['type'] not in prev['note']:
                    prev['note'] += '｜与%s同价共振' % p['type']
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
    # 【V6.0】日线级别的中枢用**笔**建：缠论原文「30 分钟以上大级别完全可以用
    # 分笔来构筑中枢」，因为日线一笔 ≈ 次级别（30 分钟）的一个线段。用线段建
    # 中枢得到的是**更大一级**（周线级）的中枢，把它当日线中枢用，级别就高了一级，
    # 框又宽又怪（北纬 4.10–5.89 的 44% 大框就是这么来的）。
    zs = _build_zs_from(bis, label='bi', bars=bars)  # 日线级：三笔中枢（真实高低点）
    zs_seg = build_zhongshu(segs, bars=bars)  # 更高级别：三线段中枢（真实高低点）
    cl = [b['c'] for b in bars]
    dif, dea, hist = macd(cl)
    price = cl[-1] if cl else 0.0
    active_zs, active_pos = nearest_active_zs(zs, price)
    return {'name': name, 'bars': bars, 'm': m, 'fx': fx,
            'bis': bis, 'segs': segs, 'zs': zs, 'zs_seg': zs_seg,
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
