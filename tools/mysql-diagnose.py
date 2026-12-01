"""Diagnose a deployed dashboard's MySQL connection without changing its data."""
import argparse
import base64
import ctypes
from ctypes import wintypes
from datetime import datetime
import json
import os
from pathlib import Path
import sys
import pymysql


def decrypt_saved(value):
    class Blob(ctypes.Structure):
        _fields_ = [('size', wintypes.DWORD), ('data', ctypes.c_void_p)]
    raw = base64.b64decode(value, validate=True)
    buffer = ctypes.create_string_buffer(raw)
    source = Blob(len(raw), ctypes.addressof(buffer))
    output = Blob()
    crypt = ctypes.WinDLL('crypt32', use_last_error=True)
    if not crypt.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 1, ctypes.byref(output)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        return ctypes.string_at(output.data, output.size).decode('utf8')
    finally:
        ctypes.windll.kernel32.LocalFree(ctypes.c_void_p(output.data))


def probe(host, user, password):
    try:
        with pymysql.connect(host=host, user=user, password=password,
                             database='advreports_production', connect_timeout=5,
                             read_timeout=10, charset='utf8mb4') as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT VERSION(), CURRENT_USER(), DATABASE()')
                version, account, database = cursor.fetchone()
                checks = []
                for table in ('events', 'eventtype', 'datatbl_env', 'datatbl_env_windspeed',
                              'datatbl_env_direction', 'datatbl_rainfall_24'):
                    cursor.execute(f'SELECT 1 FROM {table} LIMIT 1')
                    checks.append(table + ': OK')
                return f'OK host={host} user={user} server={version} account={account} database={database}\n  ' + ', '.join(checks)
    except Exception as error:
        code = error.args[0] if error.args and isinstance(error.args[0], int) else 'unknown'
        detail = str(error).replace(password, '[REDACTED]') if password else str(error)
        return f'FAILED host={host} user={user} code={code} {type(error).__name__}: {detail}'


def diagnose(data_dir):
    lines = ['PQ Dashboard MySQL diagnostic (SELECT only)', datetime.now().isoformat(timespec='seconds'),
             f'Data folder: {data_dir}']
    try:
        settings = json.loads((data_dir / 'settings.json').read_text(encoding='utf8'))
    except (OSError, ValueError) as error:
        lines.append('Cannot read settings.json: ' + type(error).__name__)
        return '\n'.join(lines)
    password = os.environ.get('PQ_FLOOD_PASSWORD')
    if not password:
        saved = data_dir / 'mysql-password.dpapi'
        if not saved.is_file():
            return '\n'.join(lines + ['mysql-password.dpapi: NOT FOUND'])
        try:
            password = decrypt_saved(saved.read_text(encoding='ascii'))
            lines.append('Saved password: decrypted successfully (not displayed)')
        except Exception as error:
            return '\n'.join(lines + ['Saved password: cannot decrypt under this Windows account: ' + type(error).__name__])
    host = os.environ.get('PQ_FLOOD_HOST', str(settings.get('pq_flood_host', 'localhost')))
    user = os.environ.get('PQ_FLOOD_USER', str(settings.get('pq_flood_user', 'root')))
    for target in dict.fromkeys((host, '127.0.0.1', '100.90.187.122')):
        lines.append(probe(target, user, password))
    lines.append('No database rows or dashboard settings were changed.')
    return '\n'.join(lines)


def main():
    base = Path(sys.executable).resolve().parent if getattr(sys, 'frozen', False) else Path.cwd()
    parser = argparse.ArgumentParser()
    parser.add_argument('--data-dir', type=Path, default=base / 'PQDashboard-data')
    args = parser.parse_args()
    folder = args.data_dir.resolve()
    # Accept a subfolder containing the portable package, without changing configuration.
    result = diagnose(folder)
    output = base / 'mysql-diagnosis.txt'
    output.write_text(result, encoding='utf8')
    print(result)
    print('\nReport:', output)
    if getattr(sys, 'frozen', False):
        os.startfile(str(output))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
