"""Read Environment measurements and communication status for the Flood HMI."""
from datetime import datetime, timedelta, timezone
import json
import os

from hview_reader import read_calendar, read_device

DEVICES = (
    'PLC_P01', 'PLC_P02', 'PLC_P03', 'PLC_P04',
    'Env_WindDirection', 'Env_WindSpeed', 'Env_RainFall', 'Env_PM25_CO2_Temp_Hue',
    'WaterLevel_P01', 'WaterLevel_P02', 'WaterLevel_P03', 'WaterLevel_P04',
)


def timestamp():
    return datetime.now(timezone(timedelta(hours=7))).isoformat(timespec='seconds')


def read_environment(password):
    import pymysql

    sources = (
        ('datatbl_env', 'Env_PM25_CO2_Temp_Hue'),
        ('datatbl_env_windspeed', 'Env_WindSpeed'),
        ('datatbl_env_direction', 'Env_WindDirection'),
        ('datatbl_rainfall_24', 'Env_RainFall'),
    )
    rows = {}
    with pymysql.connect(
        host=os.environ.get('PQ_FLOOD_HOST', 'localhost'),
        user=os.environ.get('PQ_FLOOD_USER', 'root'),
        password=password, database='advreports_production', charset='utf8mb4',
        connect_timeout=5, read_timeout=30, cursorclass=pymysql.cursors.DictCursor,
    ) as connection:
        with connection.cursor() as cursor:
            for table, device in sources:
                cursor.execute(
                    f'SELECT * FROM {table} WHERE Device=%s '
                    'ORDER BY DataDateTime DESC LIMIT 1', (device,),
                )
                rows[table] = cursor.fetchone() or {}
    environment = rows['datatbl_env']
    wind = rows['datatbl_env_windspeed']
    direction = rows['datatbl_env_direction']
    rain = rows['datatbl_rainfall_24']
    degrees = direction.get('WindDirection')
    compass = None
    if degrees is not None:
        compass = ('N', 'NE', 'E', 'SE', 'S', 'SW', 'W', 'NW')[int((degrees % 360 + 22.5) // 45) % 8]
    realtime_rain = rain.get('RainFall_Realtime')
    return {
        'temperature': environment.get('Temp_Outdoor'), 'humidity': environment.get('Humidity'),
        'pm': environment.get('PM25'), 'co2': environment.get('CO2'),
        'wind': wind.get('WindSpeed'), 'degrees': degrees, 'direction': compass,
        'rain': rain.get('rainfall_24hr'),
        'raining': None if realtime_rain is None else realtime_rain > 0,
        'title': 'รอข้อมูลฝน' if realtime_rain is None else 'มีฝน' if realtime_rain > 0 else 'ไม่มีฝน',
        'note': 'ข้อมูลจากเซนเซอร์ Environment',
        'timestamp': str(environment.get('DataDateTime') or ''),
        'sourceTimes': {table: str(row.get('DataDateTime') or '') for table, row in rows.items()},
        'readAt': timestamp(),
    }


def refresh(output, password):
    try:
        previous = json.loads(output.read_text(encoding='utf-8'))
    except (OSError, ValueError):
        previous = {}
    result = {'environment': previous.get('environment'), 'devices': [], 'errors': {}}
    try:
        if not password:
            raise ValueError('MySQL password is not configured')
        result['environment'] = read_environment(password)
    except Exception as error:
        result['errors']['environment'] = type(error).__name__
    try:
        host = os.environ.get('PQ_HVIEW_HOST', '127.0.0.1')
        port = int(os.environ.get('PQ_HVIEW_PORT', '1001'))
        offset = read_calendar(host, port)
        result['devices'] = [read_device(host, port, name, offset) for name in DEVICES]
        if any(row['readStatus'] != 'value_received' for row in result['devices']):
            result['errors']['communication'] = 'SomeDevicesUnavailable'
        result['communicationReadAt'] = timestamp()
    except Exception as error:
        result['devices'] = previous.get('devices', [])
        result['communicationReadAt'] = previous.get('communicationReadAt')
        result['errors']['communication'] = type(error).__name__
    from pump_hmi import read_stations
    result['stations'] = read_stations(
        password, result['devices'],
        result['errors'].get('communication') not in (None, 'SomeDevicesUnavailable'),
        previous.get('stations'),
    )
    result['checkedAt'] = timestamp()
    temporary = output.with_suffix('.tmp')
    temporary.write_text(json.dumps(result, ensure_ascii=False, allow_nan=False), encoding='utf-8')
    temporary.replace(output)
    return result
