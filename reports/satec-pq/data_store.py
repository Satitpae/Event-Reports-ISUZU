"""Indexed read cache for Dashboard API. Original MDB is never modified."""
from contextlib import closing
import json
import re
import sqlite3
from pathlib import Path

def stamp(value):
    return re.sub(r'^(\d\d)/(\d\d)/(\d\d)\s+',lambda m:'20'+m[3]+'-'+m[1]+'-'+m[2]+' ',str(value or '').strip())

def event_type(r):
    if str(r.get('Point','')).strip() in ('Power down','Power up','Device reset'):return 'power'
    if str(r.get('Effect','')).strip()=='Setup change':return 'setup'
    if str(r.get('Effect','')).strip()=='RTC set':return 'clock'
    return 'other'

def create_store(path,data,revision):
    path=Path(path)
    with closing(sqlite3.connect(path)) as c:
        c.executescript('CREATE TABLE meta (key TEXT PRIMARY KEY,value TEXT);CREATE TABLE logs (kind TEXT,time REAL,date TEXT,category TEXT,phase TEXT,cause TEXT,point TEXT,event_type TEXT,search TEXT,has_wave INTEGER,payload TEXT);CREATE TABLE waves(log INTEGER,series INTEGER,payload TEXT);CREATE INDEX log_time ON logs(kind,time DESC);CREATE INDEX log_filter ON logs(kind,date,category,phase);CREATE INDEX wave_series ON waves(log,series);')
        metadata=[]
        wavekeys=[r for name,rs in data.items() if name in ('CH1_V1 Waveform Log 1','CH2_V1 Waveform Log 2') for r in rs]
        wave_index={}
        for w in wavekeys:wave_index.setdefault((w.get('EvtType'),w.get('EvtSeq')),[]).append(w.get('DoubleTimeTrigg',0))
        match=lambda r:any(abs(t-r.get('DoubleTimeStart',0))<=1000 for t in wave_index.get((r.get('BEventType'),r.get('BEventSeq')),[]))
        for kind,name in [('pq','PQ Log'),('events','Event Log')]:
            for r in data.get(name,[]):
                t=r.get('DoubleTime',r.get('DoubleTimeStart',0))
                if not isinstance(t,(int,float)) or t<=0:continue
                r=dict(r);r['stamp']=stamp(r.get('StringTime') or r.get('StringTimeStart'));r['date']=r['stamp'][:10]
                c.execute('INSERT INTO logs VALUES(?,?,?,?,?,?,?,?,?,?,?)',(kind,t,r['date'],str(r.get('Category','')).strip(),str(r.get('Phase','')).strip(),str(r.get('Cause','')).strip(),str(r.get('Point','')).strip(),event_type(r),' '.join(str(v) for v in r.values()).lower(),int(match(r)) if kind=='pq' else 0,json.dumps(r,ensure_ascii=False,separators=(',',':'))))
        grouped={}
        for log in (1,2):
            for channel in ('V1','V2','V3','I1','I2','I3'):
                for original in data.get(f'CH{log}_{channel} Waveform Log {log}',[]):
                    if original.get('DoubleTimeStart',0)<=0:continue
                    r={**original,'waveLog':log}
                    grouped.setdefault((log,r['SeriesNo']),{}).setdefault(channel,[]).append(r)
                    if channel=='V1':metadata.append({k:v for k,v in r.items() if k!='Data'})
        for (log,series),channels in grouped.items():c.execute('INSERT INTO waves VALUES(?,?,?)',(log,series,json.dumps(channels,ensure_ascii=False,separators=(',',':'))))
        core={k:v for k,v in data.items() if k=='InstrumParams' or k.startswith('EN50160')}
        latest=max((r.get(k,0) for rs in data.values() for r in rs for k in ('DoubleTime','DoubleTimeStart','DoubleTimeEnd','DoubleTimeTrigg') if isinstance(r.get(k),(int,float))),default=0)
        value={'latest':latest,'revision':revision,'db':core,'waves':metadata,'options':{}}
        for kind in ('pq','events'):
            opts={}
            for label,col in [('month','substr(date,1,7)'),('category','category'),('phase','phase'),('cause','cause'),('point','point')]:
                opts[label]=[r[0] for r in c.execute(f'SELECT DISTINCT {col} FROM logs WHERE kind=? ORDER BY 1',(kind,))]
            opts['total']=c.execute('SELECT count(*) FROM logs WHERE kind=?',(kind,)).fetchone()[0]
            value['options'][kind]=opts
        c.execute('INSERT INTO meta VALUES(?,?)',('bootstrap',json.dumps(value,ensure_ascii=False,separators=(',',':'))))
        c.commit()

def query_store(path,kind,params):
    def arg(key,default=''):
        v=params.get(key,[default]);return v[0] if isinstance(v,list) else v
    def number(key,default):
        try:return int(arg(key,str(default)))
        except (ValueError,TypeError):return default
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro',uri=True,timeout=10)) as c:
        meta=json.loads(c.execute('SELECT value FROM meta WHERE key=?',('bootstrap',)).fetchone()[0])
        if kind=='meta':return meta
        if kind=='wave':
            row=c.execute('SELECT payload FROM waves WHERE log=? AND series=?',(number('log',1),number('series',-1))).fetchone()
            if not row:raise ValueError('ไม่พบชุดข้อมูลรูปคลื่น')
            channels=json.loads(row[0])
            return {name:channels.get(name,[]) for name in ('V1','V2','V3','I1','I2','I3')}
        if kind not in ('pq','events'):raise ValueError('Unknown data endpoint')
        where=['kind=?'];values=[kind]
        for key,col in [('month','substr(date,1,7)'),('category','category'),('phase','phase'),('cause','cause'),('point','point'),('type','event_type')]:
            v=arg(key)
            if v and v!='all':where.append(col+'=?');values.append('' if v=='__empty__' else v)
        if arg('q'):where.append('instr(search,?)>0');values.append(arg('q').strip().lower())
        sql=' FROM logs WHERE '+' AND '.join(where)
        total=c.execute('SELECT count(*)'+sql,values).fetchone()[0]
        size=100 if number('size',50)>=100 else 50
        pages=max(1,(total+size-1)//size);page=max(1,min(number('page',1),pages))
        query='SELECT payload'+sql+' ORDER BY time DESC,rowid DESC';args=list(values)
        if arg('export')!='1':query+=' LIMIT ? OFFSET ?';args.extend([size,(page-1)*size])
        rows=[json.loads(r[0]) for r in c.execute(query,args)]
        result={'revision':meta['revision'],'rows':rows,'total':total,'page':page,'size':size,'pages':pages}
        if kind=='pq':
            result['counts']=dict(c.execute('SELECT category,count(*)'+sql+' GROUP BY category',values))
            result['withWave']=c.execute('SELECT coalesce(sum(has_wave),0)'+sql,values).fetchone()[0]
        else:
            result['types']=dict(c.execute('SELECT event_type,count(*)'+sql+' GROUP BY event_type',values))
            result['points']=dict(c.execute('SELECT point,count(*)'+sql+' GROUP BY point',values))
        return result
