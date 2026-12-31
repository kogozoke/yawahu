#!/usr/bin/env python3
"""Read-only, minute-closed public Binance market movement radar. No trading."""
import argparse, concurrent.futures as cf, datetime as dt, json, pathlib, statistics, sys, threading, time, urllib.error, urllib.request, urllib.parse

SPOT='https://api.binance.com'; FUT='https://fapi.binance.com'; STOP=threading.Event()
class AccessDenied(Exception): pass

def get(base,path):
    if STOP.is_set(): raise AccessDenied('Scan stopped after access restriction')
    try:
        with urllib.request.urlopen(base+path,timeout=12) as r: return json.load(r)
    except urllib.error.HTTPError as e:
        if e.code in (403,418,429,451):
            STOP.set(); raise AccessDenied(f'{base}: HTTP {e.code}; no bypass or retry') from e
        raise

def eligible(info, futures=False):
    return {x['symbol'] for x in info['symbols'] if x.get('status')=='TRADING' and x.get('quoteAsset')=='USDT' and (not futures or x.get('contractType')=='PERPETUAL')}

def candles(sym,kind,now):
    base,path=(SPOT,'/api/v3/klines') if kind=='spot' else (FUT,'/fapi/v1/klines')
    rows=get(base,path+'?'+urllib.parse.urlencode(dict(symbol=sym,interval='1m',limit=45,endTime=now-1)))
    return {int(r[0]):(float(r[4]),float(r[7]),float(r[10])) for r in rows if int(r[6])<now}

def features(data,t):
    prior=[t-i*60000 for i in range(1,21)]
    if t not in data or any(k not in data for k in prior):return None
    price,vol,buy=data[t]; ref=data[t-180000][0]; med=statistics.median(data[k][1] for k in prior)
    if min(ref,med,vol)<=0:return None
    return dict(price=price,move=(price/ref-1)*100,mult=vol/med,volume=vol,buy=buy/vol)

def signal(s,f):
    if not f:return None
    sign=1 if f['move']>0 else -1
    m=abs(f['move']); pressure=lambda x:x['buy'] if sign>0 else 1-x['buy']
    both=s is not None
    # two independent alarm lanes; derivatives-only is stricter, not confirmed by spot.
    if both:
        if sign*s['move']<.4 or s['mult']<1.5 or f['mult']<2 or s['volume']+f['volume']<25000:return None
        if min(pressure(s),pressure(f))<.55:return None
        if .5<=m<=2:kind='EARLY_VOLUME'
        elif m>2 and f['mult']>=4 and s['mult']>=3:kind='FAST_MOVE'
        else:return None
    else:
        if f['mult']<4 or f['volume']<40000 or pressure(f)<.62:return None
        if .6<=m<=2:kind='FUTURES_ONLY_EARLY'
        elif m>2 and f['mult']>=6:kind='FUTURES_ONLY_FAST'
        else:return None
    return dict(kind=kind,direction='YUKARI' if sign>0 else 'ASAGI',price=f['price'],futures_3m_pct=round(f['move'],3),futures_volume_multiple=round(f['mult'],2),futures_quote_volume=round(f['volume'],2),spot_3m_pct=round(s['move'],3) if s else None,spot_volume_multiple=round(s['mult'],2) if s else None)

def scan_symbol(sym,spot,now,lookback):
    f=candles(sym,'futures',now)
    candidates=[]
    for t in range(now-lookback*60000,now,60000):
        ff=features(f,t)
        if ff and abs(ff['move'])>=.5 and ff['mult']>=2 and (ff['buy'] if ff['move']>0 else 1-ff['buy'])>=.55:
            candidates.append((t,ff))
    if not candidates:return []
    s=candles(sym,'spot',now) if spot else None
    results=[]
    for t,ff in candidates:
        ss=features(s,t) if s is not None else None
        if spot and ss is None:continue # missing confirmation is not futures-only eligibility
        a=signal(ss,ff)
        if a:results.append(dict(a,symbol=sym,closed_at_utc=dt.datetime.fromtimestamp((t+60000)/1000,dt.timezone.utc).isoformat(),close_ms=t+60000))
    # One strongest alert per symbol and lane, do not generate entries.
    best={}
    for a in results:
        k=a['kind']; score=abs(a['futures_3m_pct'])*min(a['futures_volume_multiple'],20)
        if k not in best or score>best[k][0]:best[k]=(score,a)
    return [v[1] for v in best.values()]

def run(lookback,max_symbols):
    now=int(time.time()*1000)//60000*60000
    si=get(SPOT,'/api/v3/exchangeInfo'); fi=get(FUT,'/fapi/v1/exchangeInfo'); st=get(SPOT,'/api/v3/ticker/24hr'); ft=get(FUT,'/fapi/v1/ticker/24hr')
    sp=eligible(si); fu=eligible(fi,True)
    sv={x['symbol']:float(x['quoteVolume']) for x in st}; fv={x['symbol']:float(x['quoteVolume']) for x in ft}
    universe=sorted([s for s in fu if fv.get(s,0)>=5e6],key=lambda s:-fv[s])
    if max_symbols:universe=universe[:max_symbols]
    alerts=[];errors=[]; done=0
    with cf.ThreadPoolExecutor(max_workers=5) as pool:
        jobs={pool.submit(scan_symbol,s,s in sp,now,lookback):s for s in universe}
        for job in cf.as_completed(jobs):
            try:alerts.extend(job.result());done+=1
            except Exception as e:errors.append({'symbol':jobs[job],'error':str(e)[:160]})
    if STOP.is_set():raise AccessDenied('Binance access denied/rate limited; scan stopped, no retry')
    alerts.sort(key=lambda x:(x['close_ms'],abs(x['futures_3m_pct'])),reverse=True)
    return dict(mode='OBSERVATION_ONLY',status='ok' if not errors else 'partial',closed_through_utc=dt.datetime.fromtimestamp(now/1000,dt.timezone.utc).isoformat(),lookback_minutes=lookback,eligible=len(universe),scanned=done,errors=errors,alerts=alerts,notice='Market observation only; not a forecast or an order. Scheduled delivery may be late.')

def main():
    p=argparse.ArgumentParser();p.add_argument('--lookback',type=int,default=10,choices=range(1,21));p.add_argument('--max-symbols',type=int,default=0);p.add_argument('--out',default='radar-result.json');args=p.parse_args()
    result=run(args.lookback,args.max_symbols); print(json.dumps(result,ensure_ascii=False),flush=True);pathlib.Path(args.out).write_text(json.dumps(result,ensure_ascii=False,indent=2))
    if not result['scanned']:raise SystemExit('No confirmed market coverage')
if __name__=='__main__':main()
