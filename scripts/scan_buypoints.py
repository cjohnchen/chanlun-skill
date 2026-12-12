# -*- coding: utf-8 -*-
import chanlun as M, chan_core as C, json
from datetime import datetime

pool=['sh603444','sz002979','sh600563','sz300308','sh601899','sz300750','sh600519','sz000858',
      'sz002415','sh600036','sz000333','sh601318','sz300059','sh688981','sz002594','sh601012',
      'sz300124','sh603501','sz002230','sh600276','sz000725','sh601138','sz002371','sh688111',
      'sz300760','sh600309','sz002027','sh601888','sz300015','sh603259']

def load(code, scale):
    import os
    key=M.re.sub(r'[^a-zA-Z0-9]','_',M.normalize_code(code)[0])+'_'+str(scale)+'.json'
    d=json.load(open(os.path.join(M.CACHE,key)))
    return [{'day':x['day'],'o':float(x['open']),'h':float(x['high']),'l':float(x['low']),'c':float(x['close'])} for x in d]

results=[]
for code in pool:
    try:
        A={lv:C.analyze(load(code,sc),lv) for lv,sc in M.SCALES.items()}
        rt=M.realtime_price(code, A['日线']['price'])
        px=rt['price']
        t30=M.trend_30m(A,px)
        # 收集最近买点（一/二/三类，非失败），取5分与30分级别
        cands=[]
        for lv in ['30分钟','5分钟']:
            a=A[lv]
            for p in a['bp']:
                if p['type'] not in ('一买','二买','三买'): continue
                try: dt=datetime.strptime(p['day'][:10],'%Y-%m-%d')
                except: continue
                days=(datetime(2026,12,8)-dt).days
                if days<0 or days>7: continue
                # 实时价不能较买点价跌破超过2%（否则买点失效）
                drop=(px-p['val'])/p['val']*100
                if drop < -2.0: continue
                cands.append({'lv':lv,'type':p['type'],'day':p['day'][:16],'val':p['val'],
                              'note':p.get('note',''),'conf':p.get('conf',''),'drop_pct':round(drop,1),'days':days})
        if not cands: continue
        # 价格位置：距30分中枢
        z=A['30分钟']['active_zs']
        zpos=round((px-z['ZD'])/z['ZG']*100,1) if z else 0
        results.append({'code':code,'name':rt['name'],'px':px,'chg':rt['chg'],'t30':t30,
                        'zs30':[round(z['ZD'],1),round(z['ZG'],1)] if z else [],
                        'bp':sorted(cands,key=lambda x:(x['days'],-{'一买':2,'二买':1,'三买':0}.get(x['type'],0)))})
    except Exception as e:
        print('ERR',code,str(e)[:60])

json.dump(results,open('/tmp/scan_result.json','w'),ensure_ascii=False,indent=1)
print('扫描完成，有买点信号票:',len(results))
