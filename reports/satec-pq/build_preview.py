"""Build an offline, partial-export PM175 dashboard; no meter or network writes."""
import argparse
import json
import re
import hashlib
from datetime import datetime
from html import escape
from types import SimpleNamespace
from pathlib import Path

ROOT = Path(__file__).resolve().parent
def build_dashboard(database,source,output=None,live=False):
    args=SimpleNamespace(database=Path(database),source=Path(source),output=Path(output) if output else None,live=live)
    tables = json.loads(args.database.read_text(encoding='utf-8-sig'))
    data = {t['table']:t['rows'] for t in tables}
    from data_store import create_store
    target=args.output.parent if args.output else ROOT
    store=target/'data.sqlite'
    temporary=target/'data-build.sqlite'
    if temporary.exists():temporary.unlink()
    create_store(temporary,data,hashlib.sha256(args.source.read_bytes()).hexdigest())
    import os
    os.replace(temporary,store)
    data={}
    css = (ROOT/'base-style.css').read_text(encoding='utf8')
    template = (ROOT/'template.html').read_text(encoding='utf8')
    timestamps = []
    for table in tables:
        for row in table['rows']:
            for numeric, label in [('DoubleTime','StringTime'),('DoubleTimeStart','StringTimeStart'),('DoubleTimeEnd','StringTimeEnd'),('DoubleTimeTrigg','StringTimeTrigg')]:
                if isinstance(row.get(numeric), (int,float)) and row[numeric] > 0 and row.get(label,'').strip():
                    timestamps.append((row[numeric], row[label].strip(), table['table']))
    if timestamps:
        _, last_stamp, last_table = max(timestamps, key=lambda item:item[0])
        last_time = datetime.strptime(last_stamp, '%m/%d/%y  %H:%M:%S.%f')
        # PAS timestamps are meter wall-clock values; do not add a timezone offset.
        latest_label = 'ข้อมูลล่าสุด ' + last_time.strftime('%d/%m/%Y %H:%M') + ' น.'
        latest_title = 'เวลาบันทึกล่าสุดในฐานข้อมูล ('+last_table+') อ้างอิงเวลามิเตอร์'
    else:
        latest_label = 'ไม่พบเวลาบันทึกข้อมูล'
        latest_title = 'ไม่มี timestamp ที่อ่านได้ในไฟล์ชุดนี้'
    template = template.replace('__LATEST_DATA__', escape(latest_label)).replace('__LATEST_TITLE__', escape(latest_title,quote=True))
    template = template.replace('__STYLE__', css).replace('__TOU__', (ROOT/'tou-preview.js').read_text(encoding='utf8'))
    template = template.replace('__DATA__', json.dumps(data,ensure_ascii=False).replace('<','\\u003c'))
    template = template.replace('__TABLE_COUNT__', str(len(tables)))
    template = template.replace('__APP__', (ROOT/'wave-data.js').read_text(encoding='utf8')+'\n'+(ROOT/'wave-interaction.js').read_text(encoding='utf8')+'\n'+(ROOT/'app.js').read_text(encoding='utf8'))
    if args.live:
        template=template.replace('</html>','<script>'+ (ROOT/'live-refresh.js').read_text(encoding='utf8').replace('__LIVE_REVISION__',json.dumps(hashlib.sha256(args.source.read_bytes()).hexdigest()))+'</script></html>')
    if args.output:
        args.output.write_text(template,encoding='utf8')
    else:
        (ROOT/'dashboard.html').write_text(template,encoding='utf8')
        import shutil
        shutil.copy2(store,ROOT.parent/'satec-access/data.sqlite')
        # Reuse the existing loopback preview server without changing the original dashboard.
        (ROOT.parent/'satec-access/pq.html').write_text(template,encoding='utf8')
        (ROOT.parent/'satec-access/dashboard.html').write_text(template,encoding='utf8')
        (ROOT.parent/'satec-access/index.html').write_text('<!doctype html><meta charset=\"utf-8\"><meta http-equiv=\"refresh\" content=\"0;url=dashboard.html\"><a href=\"dashboard.html\">PM175 Dashboard</a>',encoding='utf8')
    summary = {'source':'Hv_Meter.mdb','sha256':hashlib.sha256(args.source.read_bytes()).hexdigest(),'partial_export':True,'tables':[]}
    for t in tables:
        rows=t['rows']; valid=[r for r in rows if r.get('DoubleTime',r.get('DoubleTimeStart',1))>0]
        summary['tables'].append({'name':t['table'],'rows':len(rows),'usable_rows':len(valid),'fields':[c['name'] for c in t['columns']]})
    ((args.output.parent if args.output else ROOT)/'audit.json').write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding='utf8')
    print('Built:',ROOT/'dashboard.html')
    print('Preview: http://127.0.0.1:8774/pq.html')

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument('--database',type=Path,default=ROOT/'database.json')
    parser.add_argument('--source',type=Path,default=ROOT/'source.mdb')
    parser.add_argument('--output',type=Path)
    parser.add_argument('--live',action='store_true')
    args=parser.parse_args()
    build_dashboard(args.database,args.source,args.output,args.live)
