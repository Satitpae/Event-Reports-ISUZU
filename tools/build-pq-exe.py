"""Build a data-free portable Windows x64 executable."""
from pathlib import Path
import os
import subprocess
import sys
ROOT=Path(__file__).resolve().parents[1]
SOURCE=ROOT/'reports/satec-pq'
command=[sys.executable,'-m','PyInstaller','--noconfirm','--onefile','--windowed','--name','PQDashboard','--paths',str(SOURCE),'--distpath',str(ROOT/'releases/PQ-Dashboard-1.0.11'),'--workpath',str(ROOT/'.cache/pq-pyinstaller'),'--specpath',str(ROOT/'.cache')]
for name in ['template.html','base-style.css','tou-preview.js','app.js','wave-data.js','wave-interaction.js','live-refresh.js','extract-access.ps1','data_store.py','build_preview.py']:
    command+=['--add-data',str(SOURCE/name)+';.']
for name in ('template.html', 'core.mjs', 'app.js'):
    command += ['--add-data', str(ROOT / 'reports/advreports-events' / name) + ';flood-assets']
sys.path.insert(0, str(SOURCE))
from shell_page import prepare_shell
shell_dir = ROOT / '.cache/pq-release-assets'
shell_dir.mkdir(parents=True, exist_ok=True)
shell_file = shell_dir / 'pq-integrated-preview.html'
shell_file.write_text(prepare_shell((ROOT / 'reports/pq-integrated-preview.html').read_text(encoding='utf-8')), encoding='utf-8')
command += ['--add-data', str(shell_file) + ';.']
command += ['--add-data', str(SOURCE / 'hmi-live.js') + ';.']
for name in ('p01-panel.html', 'p01-panel.css', 'p01-panel.js', 'compact-layout.css'):
    command += ['--add-data', str(SOURCE / name) + ';.']
mysql_cache = ROOT / '.cache/mysql-client'
if mysql_cache.is_dir():
    command += ['--paths', str(mysql_cache)]
command.append(str(SOURCE/'desktop_pq.py'))
environment=dict(os.environ);environment['PYINSTALLER_CONFIG_DIR']=str(ROOT/'.cache/pq-build-config')
subprocess.run(command,cwd=ROOT,env=environment,check=True)
