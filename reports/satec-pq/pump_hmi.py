"""Read-only pump monitoring; -1 is inactive and 1 is active."""
import os
from hview_reader import read_value

CHANNELS = ((1, 2), (4, 5), (7, 8))
STATIONS = (
    dict(id='P01', name='IN FRONT OF FACTORY (BODY)', count=3),
    dict(id='P02', name='NEAR TOOL STORE', count=5),
    dict(id='P03', name='BEHIND OF WWT. PLANT', count=7),
    dict(id='P04', name='BEHIND OF BELT PRESS ROOM', count=1),
)


def build_pumps(signals, online, count=3):
    pumps = []
    for number in range(1, count+1):
        run, overload = number*3-2, number*3-1
        running, tripped = signals.get(run), signals.get(overload)
        state = 'unknown' if online else 'offline'
        if online:
            if tripped == 1:
                state = 'overload'
            elif tripped == -1 and running in (-1, 1):
                state = 'running' if running == 1 else 'standby'
        pumps.append(dict(number=number, state=state, runChannel=run,
                          overloadChannel=overload, discharge=None))
    return pumps


def read_pump_signals(host, port, device='PLC_P01', count=3):
    values = {}
    for number in range(1, count+1):
        run, overload = number*3-2, number*3-1
        for channel in (run, overload):
            try:
                values[channel] = float(read_value(host, port, device, f'P1!I/O {channel}'))
            except (OSError, ValueError):
                values[channel] = None
    return values


def build_station(config, row, signals, plc_online, water_online, checked_at):
    result = dict(id=config['id'], name=config['name'], count=config['count'],
                  plcOnline=plc_online, waterOnline=water_online, errors={},
                  waterLevel=None, waterTime=None, pumpTime=checked_at,
                  pumps=build_pumps(signals,plc_online,config['count']))
    if water_online and row:
        result.update(waterLevel=row.get('WaterLevel_'+config['id']), waterTime=str(row['DataDateTime']))
    if not water_online:
        result['errors']['water']='DeviceOffline'
    elif not row or result['waterLevel'] is None:
        result['errors']['water']='NoWaterReading'
    if not plc_online or any(p['state']=='unknown' for p in result['pumps']):
        result['errors']['pumps']='SignalsUnavailable'
    return result


def station_panels(template):
    panels=[]
    for station in STATIONS:
        tag=station['id'].lower()
        panel=template.replace('p01',tag).replace('P-01',station['id'].replace('P','P-')).replace('PLC_P01','PLC_'+station['id'])
        panel=panel.replace('IN FRONT OF FACTORY <small>(BODY)</small>',station['name'])
        # CSS class names are shared; only element IDs and their references vary.
        import re
        panel=re.sub(r'class="([^"]*)"',lambda m:'class="'+m[1].replace(tag,'p01')+'"',panel)
        panel=panel.replace('<section class="p01-station"',f'<section class="p01-station" data-station="{station["id"]}"')
        panels.append(panel)
    return '<div class="pump-stations">'+''.join(panels)+'</div>'


def outage_info(online, event_time, previous, checked_at):
    if online:
        return None,None
    if event_time:
        return str(event_time),'event'
    if previous and previous.get('plcOnline') is False and previous.get('lostSince'):
        return previous['lostSince'],previous.get('lostTimeSource','observed')
    return checked_at,'observed'


def read_stations(password, devices, communication_error=False, previous=None):
    from hmi_reader import timestamp
    import pymysql
    rows={}
    outage_events={}
    water_error=None
    def online(name):
        device=next((d for d in devices if d['device']==name),{})
        return (not communication_error and device.get('readStatus')=='value_received'
                and device.get('communicationValue')==0)
    try:
        if not password:
            raise ValueError('MySQL password is not configured')
        with pymysql.connect(host=os.environ.get('PQ_FLOOD_HOST', 'localhost'),
                             user=os.environ.get('PQ_FLOOD_USER', 'root'), password=password,
                             database='advreports_production', charset='utf8mb4',
                             connect_timeout=5, read_timeout=10,
                             cursorclass=pymysql.cursors.DictCursor) as connection:
            with connection.cursor() as cursor:
                for config in STATIONS:
                    field='WaterLevel_'+config['id']
                    cursor.execute(f'SELECT DataDateTime,{field} FROM datatbl_env_waterlevel '
                                   'WHERE Device=%s ORDER BY DataDateTime DESC LIMIT 1',(field,))
                    rows[config['id']]=cursor.fetchone()
                for config in STATIONS:
                    if online('PLC_'+config['id']) or communication_error:
                        continue
                    cursor.execute('SELECT DataDateTime FROM events WHERE BINARY UserKey=%s '
                                   'AND EndDateTime IS NULL AND DataDateTime<=NOW() '
                                   'ORDER BY DataDateTime DESC,ID DESC LIMIT 1',
                                   ('Commu_Status_PLC_'+config['id'],))
                    event=cursor.fetchone()
                    if event:outage_events[config['id']]=event['DataDateTime']
    except Exception as error:
        water_error=type(error).__name__
    results=[]
    for config in STATIONS:
        plc_online=online('PLC_'+config['id'])
        water_online=online('WaterLevel_'+config['id'])
        signals=read_pump_signals(os.environ.get('PQ_HVIEW_HOST','127.0.0.1'),
                                  int(os.environ.get('PQ_HVIEW_PORT','1001')),
                                  'PLC_'+config['id'],config['count']) if plc_online else {}
        station=build_station(config,rows.get(config['id']),signals,plc_online,water_online,timestamp())
        prior=next((s for s in (previous or []) if s.get('id')==config['id']),None)
        station['lostSince'],station['lostTimeSource']=outage_info(
            plc_online,outage_events.get(config['id']),prior,station['pumpTime'])
        if water_error:station['errors']['water']=water_error;station['waterLevel']=None
        results.append(station)
    return results
