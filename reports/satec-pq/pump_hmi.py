"""Read-only pump monitoring; -1 is inactive and 1 is active."""
import os
from hview_reader import read_value

CHANNELS = ((1, 2), (4, 5), (7, 8))


def build_pumps(signals, online):
    pumps = []
    for number, (run, overload) in enumerate(CHANNELS, 1):
        running, tripped = signals.get(run), signals.get(overload)
        state = 'unknown'
        if online:
            if tripped == 1:
                state = 'overload'
            elif tripped == -1 and running in (-1, 1):
                state = 'running' if running == 1 else 'standby'
        pumps.append(dict(number=number, state=state, runChannel=run,
                          overloadChannel=overload, discharge=None))
    return pumps


def read_pump_signals(host, port):
    values = {}
    for run, overload in CHANNELS:
        for channel in (run, overload):
            try:
                values[channel] = float(read_value(host, port, 'PLC_P01', f'P1!I/O {channel}'))
            except (OSError, ValueError):
                values[channel] = None
    return values


def read_p01(password, devices, communication_error=False):
    from hmi_reader import timestamp
    import pymysql
    result = dict(id='P01', name='IN FRONT OF FACTORY (BODY)', waterLevel=None,
                  waterTime=None, errors={})
    try:
        if not password:
            raise ValueError('MySQL password is not configured')
        with pymysql.connect(host=os.environ.get('PQ_FLOOD_HOST', 'localhost'),
                             user=os.environ.get('PQ_FLOOD_USER', 'root'), password=password,
                             database='advreports_production', charset='utf8mb4',
                             connect_timeout=5, read_timeout=10,
                             cursorclass=pymysql.cursors.DictCursor) as connection:
            with connection.cursor() as cursor:
                cursor.execute('SELECT DataDateTime,WaterLevel_P01 FROM datatbl_env_waterlevel '
                               'WHERE Device=%s ORDER BY DataDateTime DESC LIMIT 1', ('WaterLevel_P01',))
                row = cursor.fetchone()
                if row:
                    result.update(waterLevel=row['WaterLevel_P01'], waterTime=str(row['DataDateTime']))
    except Exception as error:
        result['errors']['water'] = type(error).__name__
    device = next((d for d in devices if d['device'] == 'PLC_P01'), {})
    online = (not communication_error and device.get('readStatus') == 'value_received'
              and device.get('communicationValue') == 0)
    signals = read_pump_signals(os.environ.get('PQ_HVIEW_HOST', '127.0.0.1'),
                                int(os.environ.get('PQ_HVIEW_PORT', '1001'))) if online else {}
    result.update(pumps=build_pumps(signals, online), plcOnline=online, pumpTime=timestamp())
    if not online or any(p['state'] == 'unknown' for p in result['pumps']):
        result['errors']['pumps'] = 'SignalsUnavailable'
    return result
