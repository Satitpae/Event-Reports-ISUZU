"""Portable Windows controller for the local-only PM175 dashboard."""
import argparse
import base64
import json
import os
from pathlib import Path
import subprocess
import sys
import urllib.request
import webbrowser

def protect_password(value, decrypt=False):
    import ctypes
    from ctypes import wintypes

    class DataBlob(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('data', ctypes.c_void_p)]

    raw = base64.b64decode(value, validate=True) if decrypt else value.encode('utf-8')
    buffer = ctypes.create_string_buffer(raw)
    source = DataBlob(len(raw), ctypes.addressof(buffer))
    output = DataBlob()
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    operation = crypt.CryptUnprotectData if decrypt else crypt.CryptProtectData
    if not operation(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        result = ctypes.string_at(output.data, output.size)
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(output.data))
    return result.decode('utf-8') if decrypt else base64.b64encode(result).decode('ascii')


def engine_command(source,port,runtime,once=False,host='127.0.0.1'):
    command=[sys.executable]
    if not getattr(sys,'frozen',False):command.append(str(Path(__file__).resolve()))
    command+=['--engine','--source',str(source),'--port',str(port),'--runtime',str(runtime),'--interval','60','--host',host]
    if once:command.append('--once')
    return command

def main():
    if '--engine' in sys.argv:
        sys.argv.remove('--engine')
        from local_live import main as engine_main
        return engine_main()
    import tkinter as tk
    from tkinter import ttk,filedialog,messagebox,simpledialog
    parser=argparse.ArgumentParser();parser.add_argument('--data-dir',type=Path);args=parser.parse_args()
    app_dir=Path(sys.executable).resolve().parent if getattr(sys,'frozen',False) else Path(__file__).resolve().parent
    data_dir=(args.data_dir or app_dir/'PQDashboard-data').resolve();data_dir.mkdir(parents=True,exist_ok=True)
    settings_path=data_dir/'settings.json'
    password_path=data_dir/'mysql-password.dpapi'
    try:settings=json.loads(settings_path.read_text(encoding='utf8'))
    except (OSError,ValueError):settings={}
    window=tk.Tk();window.title('บริษัท อีซูซุมอเตอร์ (ประเทศไทย) จำกัด · PQ Dashboard 1.0.11');window.geometry('800x500');window.minsize(740,460)
    style=ttk.Style();style.theme_use('clam');style.configure('TLabel',font=('Tahoma',10));style.configure('TButton',font=('Tahoma',10),padding=8)
    frame=ttk.Frame(window,padding=24);frame.pack(fill='both',expand=True)
    ttk.Label(frame,text='PQ Dashboard',font=('Tahoma',21,'bold')).pack(anchor='w')
    ttk.Label(frame,text='SATEC PM175 · Local Power Quality Monitoring').pack(anchor='w',pady=(4,18))
    source=tk.StringVar(value=settings.get('source',r'D:\Datalog\Hv_Meter.mdb'));port=tk.StringVar(value=str(settings.get('port',5100)))
    row=ttk.Frame(frame);row.pack(fill='x');ttk.Label(row,text='ไฟล์ Access').pack(anchor='w')
    entry=ttk.Entry(row,textvariable=source);entry.pack(side='left',fill='x',expand=True,pady=6)
    def browse():
        path=filedialog.askopenfilename(title='เลือกฐานข้อมูลจาก PAS',filetypes=[('Access database','*.mdb *.accdb')])
        if path:source.set(path)
    select_button=ttk.Button(row,text='เลือกไฟล์',command=browse);select_button.pack(side='left',padx=(8,0))
    row2=ttk.Frame(frame);row2.pack(fill='x',pady=8);ttk.Label(row2,text='พอร์ตเว็บ').pack(side='left');port_entry=ttk.Entry(row2,textvariable=port,width=8);port_entry.pack(side='left',padx=10);ttk.Label(row2,text='ตรวจข้อมูลทุก 60 วินาที').pack(side='left',padx=12)
    bind_host=tk.StringVar(value=settings.get('bind_host','100.90.187.122'))
    host_row=ttk.Frame(frame);host_row.pack(fill='x',pady=4);ttk.Label(host_row,text='IP ที่รับการเชื่อมต่อ').pack(side='left');host_entry=ttk.Combobox(host_row,textvariable=bind_host,values=['127.0.0.1','100.90.187.122'],width=20);host_entry.pack(side='left',padx=10);ttk.Label(host_row,text='เลือก IP ของ VPN เพื่อเปิดจากเครื่องอื่น').pack(side='left')
    status=tk.StringVar(value='พร้อมใช้งาน · เลือกไฟล์ Access แล้วกดเริ่มระบบ')
    ttk.Label(frame,textvariable=status,wraplength=650).pack(anchor='w',pady=(12,8))
    process=None;process_log=None;checking=False;active_port=None;active_host=None;url=None;open_when_ready=False
    def validate():
        path=Path(source.get()).expanduser().resolve()
        if not path.is_file():raise ValueError('ไม่พบไฟล์ Access กรุณาตรวจเส้นทางหรือเลือกไฟล์ใหม่')
        number=int(port.get())
        if not 1024<=number<=65535:raise ValueError('พอร์ตต้องอยู่ระหว่าง 1024–65535')
        from local_live import validate_bind_host
        host=validate_bind_host(bind_host.get())
        temp=settings_path.with_suffix('.tmp');temp.write_text(json.dumps({**settings,'source':str(path),'port':number,'bind_host':host},ensure_ascii=False,indent=2),encoding='utf8');os.replace(temp,settings_path)
        return path,number,host
    def start(once=False, auto_open=False):
        nonlocal process,process_log,checking,active_port,active_host,url,open_when_ready
        if process and process.poll() is None:return
        try:
            path,number,host=validate()
            if not once:
                import socket
                with socket.socket() as probe:probe.bind((host,number))
            environment = dict(os.environ)
            for key, default in (
                ('PQ_FLOOD_HOST', 'localhost'), ('PQ_FLOOD_USER', 'root'),
                ('PQ_HVIEW_HOST', '127.0.0.1'), ('PQ_HVIEW_PORT', '1001'),
            ):
                environment.setdefault(key, str(settings.get(key.lower(), default)))
            if not once and not environment.get('PQ_FLOOD_PASSWORD'):
                try:
                    password = protect_password(password_path.read_text(encoding='ascii'), decrypt=True)
                except (OSError, ValueError, subprocess.SubprocessError):
                    password = simpledialog.askstring('Flood Prevention System', 'กรอกรหัส MySQL สำหรับบัญชีที่ตั้งไว้ครั้งแรก', show='*', parent=window)
                    if password:
                        try:
                            encrypted = protect_password(password)
                            temporary = password_path.with_suffix('.tmp')
                            temporary.write_text(encrypted, encoding='ascii')
                            temporary.replace(password_path)
                        except (OSError, ValueError, subprocess.SubprocessError):
                            messagebox.showwarning('MySQL', 'เริ่มระบบได้ แต่ Windows บันทึกรหัสไม่ได้ รอบถัดไปจะถามอีกครั้ง', parent=window)
                if password:
                    environment['PQ_FLOOD_PASSWORD'] = password
            open_when_ready=auto_open
            process_log=(data_dir/'launcher.log').open('ab');checking=once;active_port=number;active_host=host;url=f'http://{host}:{number}'
            process=subprocess.Popen(engine_command(path,number,data_dir/'runtime',once,host=host),stdout=process_log,stderr=process_log,env=environment,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            status.set('กำลังตรวจสอบตัวอ่าน ACE และนำเข้าข้อมูล…' if once else 'กำลังเริ่มระบบและอ่านข้อมูล Access…')
            entry.configure(state='disabled');port_entry.configure(state='disabled');host_entry.configure(state='disabled');select_button.configure(state='disabled');start_button.configure(state='disabled');check_button.configure(state='disabled')
        except (OSError,ValueError) as error:messagebox.showerror('ไม่สามารถเริ่มระบบ',str(error)+'\nหากพอร์ตถูกใช้งาน ให้หยุดโปรแกรมเดิมหรือเปลี่ยนพอร์ต',parent=window)
    def stop():
        nonlocal process,process_log
        if process and process.poll() is None:
            if os.name=='nt':
                subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0),timeout=10)
            else:process.terminate()
            try:process.wait(timeout=5)
            except subprocess.TimeoutExpired:process.kill();process.wait(timeout=5)
        process=None
        if process_log:process_log.close();process_log=None
        for widget in [entry,port_entry,host_entry,select_button,start_button,check_button]:widget.configure(state='normal')
        status.set('หยุดระบบแล้ว')
    def open_dashboard():
        if process and process.poll() is None and not checking:webbrowser.open(url)
        else:messagebox.showinfo('Dashboard','กรุณากดเริ่มระบบก่อน',parent=window)
    def tick():
        nonlocal open_when_ready
        if process:
            code=process.poll()
            if code is not None:
                was_check=checking
                try:
                    state=json.loads((data_dir/'runtime/state.json').read_text(encoding='utf8'))['status'] if code==0 else json.loads((data_dir/'runtime/last-result.json').read_text(encoding='utf8'))
                except (OSError,ValueError,KeyError):state={}
                stop()
                status.set('ตรวจสอบสำเร็จ · อ่าน Access และสร้าง Dashboard ได้' if was_check and code==0 else (state.get('message') or 'โปรแกรมอ่านหยุดทำงาน กรุณาตรวจบันทึกการทำงาน'))
            elif not checking:
                try:
                    with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(f'http://{active_host}:{active_port}/api/status',timeout=.3) as response:state=json.load(response)
                    label={'ready':'กำลังทำงาน','reading':'กำลังอ่านข้อมูล Access','error':'อ่านไม่สำเร็จ · รอลองใหม่','starting':'กำลังเริ่มระบบ'}.get(state.get('state'),'กำลังทำงาน')
                    if open_when_ready and state.get('state')=='ready':
                        open_when_ready=False
                        webbrowser.open(url)
                    status.set(label+' · '+(state.get('message')or''))
                except (OSError,ValueError):pass
        window.after(2000,tick)
    buttons=ttk.Frame(frame);buttons.pack(fill='x',pady=8)
    check_button=ttk.Button(buttons,text='ตรวจสอบเครื่อง',command=lambda:start(True));check_button.pack(side='left')
    start_button=ttk.Button(buttons,text='เริ่มระบบ',command=start);start_button.pack(side='left',padx=6)
    ttk.Button(buttons,text='เปิด Dashboard',command=open_dashboard).pack(side='left',padx=6)
    ttk.Button(buttons,text='หยุดระบบ',command=stop).pack(side='left',padx=6)
    help_row=ttk.Frame(frame);help_row.pack(fill='x',pady=8)
    ttk.Button(help_row,text='Microsoft Access Runtime',command=lambda:webbrowser.open('https://support.microsoft.com/en-us/access/download-and-install-microsoft-365-access-runtime')).pack(side='left')
    ttk.Button(help_row,text='เปิดโฟลเดอร์บันทึก',command=lambda:os.startfile(str(data_dir))).pack(side='left',padx=8)
    ttk.Label(frame,text='ข้อมูลและการตั้งค่า: '+str(data_dir),wraplength=650,font=('Tahoma',8)).pack(anchor='w',pady=(10,0))
    ttk.Label(frame,text='ปิดโปรแกรมเพื่อหยุดระบบ · การเข้าถึงขึ้นอยู่กับ IP และสิทธิ์เครือข่ายที่กำหนด',font=('Tahoma',8)).pack(anchor='w',pady=4)
    def close():stop();window.destroy()
    window.protocol('WM_DELETE_WINDOW',close);window.after(500,tick);window.after(100,lambda:start(auto_open=True));window.mainloop();return 0

if __name__=='__main__':raise SystemExit(main())

