# -*- coding: utf-8 -*-
"""缠论短线介入扫描：30分已有二买 + 今日一买 + 30分趋势涨/盘 + 实时价在买点上方<5% + 5分价回中枢。
输出：候选票及完全分类。不构成投资建议。"""
import chanlun as M, chan_core as C, json, os
from datetime import datetime

pool=['sh603444','sz002979','sh600563','sz300308','sh601899','sz300750','sh600519','sz000858',
      'sz002415','sh600036','sz000333','sh601318','sz300059','sh688981','sz002594','sh601012',
      'sz300124','sh603501','sz002230','sh600276','sz000725','sh601138','sz002371','sh688111',
      'sz300760','sh600309','sz002027','sh601888','sz300015','sh603259']

def load(code, scale):
    key=M.re.sub(r'[^a-zA-Z0-9]','_',M.normalize_code(code)[0])+'_'+str(scale)+'.json'
    d=json.load(open(os.path.join(M.CACHE,key)))
    return [{'day':x['day'],'o':float(x['open']),'h':float(x['high']),'l':float(x['low']),'c':float(x['close'])} for x in d]

TODAY='2026-12-08'
# V2.4 三道闸（与 scan_market.py 同口径）
import os as _os
MAX_B2_TDAYS=int(_os.environ.get('MAX_B2_TDAYS') or 5)
B2_GAP_LO, B2_GAP_HI = -3.0, 8.0
MIN_AMP=float(_os.environ.get('MIN_AMP') or 2.0)
out=[]
for code in pool:
    try:
        A={lv:C.analyze(load(code,sc),lv) for lv,sc in M.SCALES.items()}
        rt=M.realtime_price(code,A['日线']['price']); px=rt['price']
        t30=M.trend_30m(A,px)
        if t30=='跌': continue          # 大级别下跌中的反弹剔除
        # 新增强条件：30分钟级别已有二买，且二买来自一买（src_si 指向一买）、时间不晚于今天
        a30=A['30分钟']
        one_buy_si={p.get('si') for p in a30['bp'] if p['type']=='一买'}
        b2c=[p for p in a30['bp'] if p['type']=='二买' and p.get('src_si') in one_buy_si and p['day'][:10]<=TODAY]
        if not b2c: continue
        b2=max(b2c,key=lambda p:p['day'])
        # ── V2.4 闸D 二买时效 ≤5 交易日 ──
        days=sorted({b['day'][:10] for b in load(code,30)})
        b2d=b2['day'][:10]
        if b2d not in days: continue
        age=len(days)-days.index(b2d)-1
        if age>MAX_B2_TDAYS: continue
        # ── V2.4 闸E 现价距二买位 [-3%, +8%] ──
        gap=(px-b2['val'])/b2['val']*100
        if gap<B2_GAP_LO or gap>B2_GAP_HI: continue
        # ── V2.4 闸F 近20日日均振幅 ≥2% ──
        d30=load(code,30); dm={}
        for b in d30:
            k=b['day'][:10]
            if k not in dm: dm[k]={'h':b['h'],'l':b['l'],'c':b['c']}
            else:
                dm[k]['h']=max(dm[k]['h'],b['h']); dm[k]['l']=min(dm[k]['l'],b['l']); dm[k]['c']=b['c']
        ks=sorted(dm); amps=[]
        for i in range(max(1,len(ks)-20),len(ks)):
            pc=dm[ks[i-1]]['c']
            if pc>0: amps.append((dm[ks[i]]['h']-dm[ks[i]]['l'])/pc*100)
        amp=sum(amps)/len(amps) if amps else None
        if amp is not None and amp<MIN_AMP: continue
        a5=A['5分钟']
        # 今日一买，置信高/中高优先
        bp=[p for p in a5['bp'] if p['type']=='一买' and p['day'][:10]==TODAY]
        if not bp: continue
        best=max(bp,key=lambda p:{'高':3,'中高':2,'中':1,'低':0}.get(p.get('conf',''),0))
        rise=(px-best['val'])/best['val']*100
        if rise<0 or rise>5: continue   # 跌破买点或已涨超5%
        z5=a5['active_zs']
        p5pos=('内' if z5 and z5['ZD']<=px<=z5['ZG'] else
               '上' if z5 and px>z5['ZG'] else '下')
        z30=A['30分钟']['active_zs']
        b2=[p for p in a30['bp'] if p['type']=='二买' and p.get('src_si') in one_buy_si and p['day'][:10]<=TODAY]
        last2=max(b2,key=lambda p:p['day'])
        out.append({'code':code,'name':rt['name'],'px':px,'chg':rt['chg'],'t30':t30,
                    'b2_30':last2['day'][:16],'b2_30_val':last2['val'],
                    'buy_day':best['day'][:16],'buy_val':best['val'],'conf':best.get('conf',''),
                    'rise':round(rise,1),'zs30':[round(z30['ZD'],1),round(z30['ZG'],1)],
                    'zs5':[round(z5['ZD'],1),round(z5['ZG'],1)],'p5pos':p5pos})
    except Exception as e:
        print('ERR',code,str(e)[:50])
json.dump(out,open('/tmp/shortlist.json','w'),ensure_ascii=False,indent=1)
print('符合短线介入结构:',len(out))
for x in out:
    print('%-8s %-6s 价%7.2f 30分%s 30分二买%s(%.1f) 5分一买%s(%s) 已涨%.1f%% 5分价%s中枢%s'%(
        x['code'],x['name'][:6],x['px'],x['t30'],x['b2_30'][5:],x['b2_30_val'],
        x['buy_day'][5:],x['conf'],x['rise'],x['p5pos'],x['zs5']))
