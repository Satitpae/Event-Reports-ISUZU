from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path

NAMES = ('Temp Outdoor', 'CO2', 'Wind Speed', 'PM2.5', 'Humidity',
    'Commu_Status',
    'Commu_Status_PLC_P01',
    'Commu_Status_PLC_P02',
    'Commu_Status_PLC_P03',
    'Commu_Status_PLC_P04',
    'Commu_Status_WaterLevel_P01',
    'Commu_Status_WaterLevel_P02',
    'Commu_Status_WaterLevel_P03',
    'Commu_Status_WaterLevel_P04',
    'Commu_Status_WindDirection',
    'Commu_Status_WindSpeed',
    'Commu_Status_RainFall',
    'Commu_Status_PM25_CO2_Temp_Hue',
)
ASSETS = Path(__file__).resolve().parent / 'flood-assets'
if not ASSETS.is_dir():
    ASSETS = ASSETS.parent.parent / 'advreports-events'


def refresh(output, password):
    import pymysql

    now = datetime.now(timezone(timedelta(hours=7)))
    end = now.replace(tzinfo=None)
    placeholders = ','.join(['%s'] * len(NAMES))
    with pymysql.connect(
        host=os.environ.get('PQ_FLOOD_HOST', 'localhost'),
        user=os.environ.get('PQ_FLOOD_USER', 'root'),
        password=password, database='advreports_production',
        charset='utf8mb4', connect_timeout=5, read_timeout=30,
        cursorclass=pymysql.cursors.DictCursor,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.execute(
                'SELECT * FROM events WHERE DataDateTime <= %s '
                f'AND BINARY UserKey IN ({placeholders}) ORDER BY DataDateTime DESC, ID DESC',
                (end, *NAMES),
            )
            events = cursor.fetchall()
            cursor.execute('SELECT ID, Name FROM eventtype ORDER BY ID')
            event_types = cursor.fetchall()

    data = {'events': events, 'eventtype': event_types, 'year': now.year,
            'extractedAt': now.isoformat(timespec='seconds')}
    payload = json.dumps(data, ensure_ascii=False, default=serialize).replace('<', '\\u003c')
    template = (ASSETS / 'template.html').read_text(encoding='utf-8')
    core = (ASSETS / 'core.mjs').read_text(encoding='utf-8').replace('export ', '')
    app = (ASSETS / 'app.js').read_text(encoding='utf-8')
    page = template.replace('__CORE__', core).replace('__APP__', app).replace('__DATA__', payload)
    temporary = output.with_suffix('.tmp')
    temporary.write_text(page, encoding='utf-8')
    temporary.replace(output)


def serialize(value):
    if isinstance(value, bytes):
        return int.from_bytes(value, 'big')
    return str(value)
