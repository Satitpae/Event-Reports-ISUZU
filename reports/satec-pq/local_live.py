"""Local-only Access polling prototype. Never opens the source database for writing."""
import gzip
from urllib.parse import urlsplit,parse_qs
from data_store import query_store
import argparse
import hashlib
import ipaddress
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from socketserver import TCPServer

ROOT=Path(__file__).resolve().parent
def now():return datetime.now(timezone(timedelta(hours=7))).isoformat(timespec='seconds')
def fingerprint(path):
    digest=hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda:stream.read(1024*1024),b''):digest.update(block)
    return digest.hexdigest()
def access_hosts():
    windows=Path(os.environ.get('WINDIR',r'C:\Windows'))
    hosts=[windows/'System32/WindowsPowerShell/v1.0/powershell.exe',windows/'SysWOW64/WindowsPowerShell/v1.0/powershell.exe']
    found=[str(path) for path in hosts if path.is_file()]
    return found or [shutil.which('powershell.exe') or 'powershell.exe']

def ace_extract(source,output):
    quote=lambda value:"'"+str(value).replace("'","''")+"'"
    script=(ROOT/'extract-access.ps1').read_text(encoding='utf8')
    command='[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new(); & {\n'+script+'\n} -Database '+quote(source)+' -Output '+quote(output)
    failures=[]
    for host in access_hosts():
        result=subprocess.run([host,'-NoProfile','-NonInteractive','-Command',command],capture_output=True,timeout=120,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        if result.returncode==0:
            provider=result.stdout.decode('utf8',errors='replace').strip()
            logging.info('Access reader selected: %s (%s)',provider,host)
            return provider
        detail=result.stderr.decode('utf8',errors='replace')
        logging.error('Access host failed: %s: %s',host,detail)
        failures.append(detail)
    if failures and all('PQ_PROVIDER_MISSING' in item for item in failures):
        raise RuntimeError('ไม่พบตัวอ่าน Access ทั้ง 32/64-bit กรุณาติดตั้ง Microsoft 365 Access Runtime ให้ตรงกับ Office แล้วลองใหม่')
    raise RuntimeError('อ่านไฟล์ Access ไม่สำเร็จ กรุณาตรวจสิทธิ์ ไฟล์ที่กำลังใช้งาน หรือรูปแบบฐานข้อมูล ดูรายละเอียดใน reader.log')
def build_page(database,source,output):
    from build_preview import build_dashboard
    build_dashboard(database,source,output,live=True)

class Reader:
    def __init__(self,source,runtime,extract=ace_extract,build=build_page,settle_seconds=2):
        self.source=Path(source).resolve();self.runtime=Path(runtime).resolve();self.runtime.mkdir(parents=True,exist_ok=True)
        self.extract=extract;self.build=build;self.settle_seconds=settle_seconds;self.page=self.runtime/'dashboard.html'
        self._lock=threading.Lock();self._status={'state':'starting','revision':None,'checked_at':None,'imported_at':None,'message':'กำลังเตรียมข้อมูล'}
        assets=['template.html','base-style.css','app.js','wave-data.js','wave-interaction.js','live-refresh.js','data_store.py','build_preview.py']
        digest=hashlib.sha256()
        for name in assets:digest.update((ROOT/name).read_bytes())
        self.renderer_revision=digest.hexdigest();self.refresh_required=True
        try:
            saved=json.loads((self.runtime/'state.json').read_text(encoding='utf8'))
            if saved.get('source')==str(self.source) and self.page.exists():
                self._status.update(saved['status'])
                self.refresh_required=saved.get('renderer_revision')!=self.renderer_revision or not (self.runtime/'data.sqlite').exists()
        except (OSError,ValueError,KeyError):pass
    def status(self):
        with self._lock:return dict(self._status)
    def update(self,**values):
        with self._lock:self._status.update(values)
    def scan(self,force=False):
        self.update(checked_at=now())
        try:
            initial=self.source.stat();revision=fingerprint(self.source)
            if revision==self.status()['revision'] and not force and not self.refresh_required:
                self.update(state='ready',message='ข้อมูลเป็นปัจจุบันตามไฟล์ต้นทาง');return False
            self.update(state='reading',message='กำลังอ่านข้อมูล Access')
            if self.settle_seconds:time.sleep(self.settle_seconds)
            stable=self.source.stat()
            if (initial.st_size,initial.st_mtime_ns)!=(stable.st_size,stable.st_mtime_ns):raise RuntimeError('ไฟล์อยู่ระหว่างเปลี่ยนแปลง จะอ่านใหม่ในรอบถัดไป')
            with tempfile.TemporaryDirectory(prefix='snapshot-',dir=self.runtime) as folder:
                stage=Path(folder);snapshot=stage/'source.mdb';database=stage/'database.json';output=stage/'dashboard.html'
                shutil.copyfile(self.source,snapshot)
                if fingerprint(snapshot)!=revision:raise RuntimeError('ไฟล์เปลี่ยนขณะสร้างสำเนา จะลองใหม่')
                self.extract(snapshot,database)
                if fingerprint(self.source)!=revision:raise RuntimeError('ไฟล์เปลี่ยนระหว่างอ่าน จะลองใหม่')
                json.loads(database.read_text(encoding='utf-8-sig'))
                self.build(database,snapshot,output)
                if not output.is_file() or output.stat().st_size==0:raise RuntimeError('ไม่พบหน้า Dashboard ที่สร้างเสร็จ')
                if (stage/'data.sqlite').exists():os.replace(stage/'data.sqlite',self.runtime/'data.sqlite')
                os.replace(output,self.page)
            self.update(state='ready',revision=revision,imported_at=now(),message='อัปเดตข้อมูลสำเร็จ')
            temporary=self.runtime/'state.tmp';temporary.write_text(json.dumps({'source':str(self.source),'renderer_revision':self.renderer_revision,'status':self.status()},ensure_ascii=False),encoding='utf8');os.replace(temporary,self.runtime/'state.json')
            self.refresh_required=False
            logging.info('Published new database snapshot %s',revision[:12]);return True
        except Exception as error:
            self.update(state='error',message=str(error));logging.exception('Read failed; keeping last published dashboard')
            try:
                temp=self.runtime/'last-result.tmp';temp.write_text(json.dumps(self.status(),ensure_ascii=False),encoding='utf8');os.replace(temp,self.runtime/'last-result.json')
            except OSError:pass
            return False

class LocalServer(ThreadingHTTPServer):
    daemon_threads=True
    def server_bind(self):
        TCPServer.server_bind(self);self.server_name='localhost';self.server_port=self.server_address[1]

def validate_bind_host(value):
    address=ipaddress.ip_address(value.strip())
    if address.version!=4 or address.is_unspecified or address.is_multicast or str(address)=='255.255.255.255':
        raise ValueError('ระบุ IPv4 ของ VPN หรือ 127.0.0.1 โดยไม่ใช้ 0.0.0.0')
    return str(address)

def main():
    parser=argparse.ArgumentParser();parser.add_argument('--source',type=Path,default=Path(r'D:\Datalog\Hv_Meter.mdb'));parser.add_argument('--port',type=int,default=5100);parser.add_argument('--host',default='127.0.0.1');parser.add_argument('--interval',type=int,default=60);parser.add_argument('--once',action='store_true');parser.add_argument('--runtime',type=Path,default=ROOT/'local-runtime');args=parser.parse_args()
    if args.interval<5:parser.error('interval must be at least 5 seconds')
    try:args.host=validate_bind_host(args.host)
    except ValueError as error:parser.error(str(error))
    reader=Reader(args.source,args.runtime)
    log=RotatingFileHandler(reader.runtime/'reader.log',maxBytes=1024*1024,backupCount=3,encoding='utf8');logging.basicConfig(level=logging.INFO,handlers=[log],format='%(asctime)s %(levelname)s %(message)s')
    if args.once:
        reader.scan(force=True);print(json.dumps(reader.status(),ensure_ascii=False));return 0 if reader.status()['state']=='ready' else 1
    shell_path = ROOT / 'pq-integrated-preview.html'
    if not shell_path.is_file():
        shell_path = ROOT.parent / shell_path.name
    from shell_page import prepare_shell
    shell_text = prepare_shell(shell_path.read_text(encoding='utf-8'))
    from pump_hmi import station_panels
    shell_text = shell_text.replace('<div id="p01Mount"></div>', station_panels((ROOT / 'p01-panel.html').read_text(encoding='utf-8')))
    shell_text = shell_text.replace('</head>', '<style>'+(ROOT / 'p01-panel.css').read_text(encoding='utf-8')+'</style></head>')
    shell_text = shell_text.replace('</head>', '<style id="compact-layout">'+(ROOT / 'compact-layout.css').read_text(encoding='utf-8')+'</style></head>')
    shell_text = shell_text.replace('</body>', '<script>'+(ROOT / 'p01-panel.js').read_text(encoding='utf-8')+'</script></body>')
    live_script = (ROOT / 'hmi-live.js').read_text(encoding='utf-8')
    shell_page = shell_text.replace('</body>', '<script>'+live_script+'</script></body>').encode('utf-8')
    flood_page = reader.runtime / 'flood.html'
    hmi_data = reader.runtime / 'hmi.json'
    flood_password = os.environ.pop('PQ_FLOOD_PASSWORD', '')
    flood_error = threading.Event()
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path=self.path.split('?',1)[0]
            if path=='/api/status':body=json.dumps(reader.status(),ensure_ascii=False).encode('utf8');kind='application/json; charset=utf-8';code=200
            elif path == '/api/hmi':
                try:
                    body = hmi_data.read_bytes()
                    code = 200
                except FileNotFoundError:
                    body = b'{"environment":null,"devices":[],"pending":true}'
                    code = 200
                kind = 'application/json; charset=utf-8'
            elif path == '/flood':
                try:
                    body = flood_page.read_bytes()
                    if flood_error.is_set() or not flood_password:
                        body = '<meta charset="utf-8"><p>แสดงข้อมูล Flood ที่บันทึกไว้ การอ่านข้อมูลใหม่ยังไม่พร้อม</p>'.encode('utf-8') + body
                except FileNotFoundError:
                    body = '<meta charset="utf-8"><p>ยังไม่มีข้อมูล Flood กรุณาตรวจการเชื่อมต่อ MySQL แล้วกดโหลดข้อมูลใหม่</p>'.encode('utf-8')
                code = 200
                kind = 'text/html; charset=utf-8'
            elif path.startswith('/api/data/'):
                try:
                    body=json.dumps(query_store(reader.runtime/'data.sqlite',path.rsplit('/',1)[-1],parse_qs(urlsplit(self.path).query)),ensure_ascii=False,separators=(',',':')).encode('utf8');kind='application/json; charset=utf-8';code=200
                except (ValueError,FileNotFoundError):self.send_error(404);return
                except Exception:logging.exception('Data request failed');self.send_error(503);return
            elif path == '/':
                body, code, kind = shell_page, 200, 'text/html; charset=utf-8'
            elif path in ['/dashboard.html','/pq.html']:
                try:
                    if not reader.status()['revision']:raise FileNotFoundError()
                    body=reader.page.read_bytes();code=200
                except FileNotFoundError:body='<meta charset="utf-8"><h2>กำลังเตรียมข้อมูล</h2><p>กรุณารอการอ่าน Access รอบแรก แล้วรีเฟรชหน้านี้</p><script>setTimeout(()=>location.reload(),5000)</script>'.encode('utf8');code=503
                kind='text/html; charset=utf-8'
            else:self.send_error(404);return
            compressed='gzip' in self.headers.get('Accept-Encoding','') and len(body)>1024
            if compressed:body=gzip.compress(body,compresslevel=5)
            self.send_response(code)
            if compressed:self.send_header('Content-Encoding','gzip')
            self.send_header('Vary','Accept-Encoding')
            self.send_header('Content-Type',kind);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
        def log_message(self,*args):pass
    stop=threading.Event()
    def poll():
        while not stop.is_set():reader.scan();stop.wait(args.interval)
    def poll_flood():
        from flood_reader import refresh
        while not stop.is_set():
            try:
                refresh(flood_page, flood_password)
                flood_error.clear()
            except Exception as error:
                flood_error.set()
                logging.warning('Flood read failed (%s)', type(error).__name__)
            stop.wait(args.interval)
    def poll_hmi():
        from hmi_reader import refresh
        while not stop.is_set():
            try:
                refresh(hmi_data, flood_password)
            except Exception as error:
                logging.warning('HMI read failed (%s)', type(error).__name__)
            stop.wait(args.interval)
    with LocalServer((args.host,args.port),Handler) as server:
        threading.Thread(target=poll_hmi, daemon=True).start()
        if flood_password:
            threading.Thread(target=poll_flood, daemon=True).start()
        worker=threading.Thread(target=poll,daemon=True);worker.start();print(f'Local PQ Dashboard: http://{args.host}:{args.port}/',flush=True)
        try:server.serve_forever(poll_interval=.5)
        except KeyboardInterrupt:pass
        finally:stop.set()
    return 0
if __name__=='__main__':raise SystemExit(main())
