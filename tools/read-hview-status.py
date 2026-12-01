"""Read HView device names and communication values over its TCP service."""
import argparse
from datetime import date, datetime, timedelta, timezone
import json
import math
from pathlib import Path
import socket


def request(host, port, command, prefix):
    with socket.create_connection((host, port), timeout=5) as client:
        client.settimeout(5)
        client.sendall(command.encode('cp874'))
        response = bytearray()
        while not response.endswith(b'>'):
            chunk = client.recv(4096)
            if not chunk:
                raise ConnectionError('HView closed the connection before completing its reply')
            response.extend(chunk)
            if len(response) > 1024 * 1024:
                raise ValueError('HView reply exceeded the size limit')
    text = response.decode('cp874')
    if text == '<ERR>':
        raise ValueError('HView rejected the requested data point')
    if not text.startswith(prefix):
        raise ValueError('Unexpected HView reply')
    return text[len(prefix):-1]


def safe_name(value):
    if not value or any(character in value for character in '<>|!\r\n\x00'):
        raise ValueError('Unsupported delimiter in HView device or topic name')
    return value


def read_value(host, port, device, parameter):
    return request(
        host, port, f'<GETVAR {device}|{parameter}>',
        f'<RETVAR {device}|{parameter}|',
    )


def read_calendar(host, port):
    values = {
        field: int(read_value(host, port, 'System', f'RTC!{field}'))
        for field in ('Date', 'Day', 'Month', 'Year')
    }
    return date(values['Year'], values['Month'], values['Day']).toordinal() - values['Date']


def decode_last_success(raw_date, raw_time, calendar_offset):
    day = int(raw_date)
    milliseconds = int(raw_time)
    if day == 0:
        return None
    if not 0 <= milliseconds < 86400000:
        raise ValueError('LastSuccessTime is outside a single day')
    if calendar_offset is None:
        return None
    value = datetime.combine(date.fromordinal(day + calendar_offset), datetime.min.time())
    return (value + timedelta(milliseconds=milliseconds)).isoformat(timespec='milliseconds')


def read_device(host, port, name, calendar_offset=None):
    safe_name(name)
    result = {'device': name, 'communicationValue': None, 'source': None}
    try:
        topics = request(host, port, f'<ENMTPC {name}>', f'<ENMTPC {name}|')
        result['topics'] = topics.split(',') if topics else []
        status_topics = [topic for topic in result['topics'] if topic in ('Info', 'Property')]
        if not status_topics:
            result['readStatus'] = 'communication_topic_unavailable'
            return result
        errors = []
        for topic in status_topics:
            parameter = f'{topic}!CommStatus'
            try:
                value = request(
                    host, port, f'<GETVAR {name}|{parameter}>',
                    f'<RETVAR {name}|{parameter}|',
                )
                numeric_value = float(value)
                if not math.isfinite(numeric_value):
                    raise ValueError('Communication status is not a finite number')
                result.update(
                    communicationValue=numeric_value,
                    source=f'{name}!{parameter}',
                    readStatus='value_received',
                )
                try:
                    raw_date = read_value(host, port, name, f'{topic}!LastSuccessDate')
                    raw_time = read_value(host, port, name, f'{topic}!LastSuccessTime')
                    result.update(
                        lastSuccessDateRaw=raw_date,
                        lastSuccessTimeRaw=raw_time,
                        lastSuccess=decode_last_success(raw_date, raw_time, calendar_offset),
                    )
                except (OSError, ValueError, OverflowError) as error:
                    result['lastSuccessError'] = str(error)
                return result
            except (OSError, ValueError) as error:
                errors.append(str(error))
        result.update(readStatus='value_unavailable', errors=errors)
    except (OSError, ValueError) as error:
        result.update(readStatus='read_failed', error=str(error))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', default='127.0.0.1')
    parser.add_argument('--port', type=int, default=1001)
    parser.add_argument('--device', action='append', help='Read only this device, repeatable')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    try:
        calendar_offset = read_calendar(args.host, args.port)
        calendar_error = None
    except (OSError, ValueError, OverflowError) as error:
        calendar_offset = None
        calendar_error = str(error)
    if args.device:
        names = args.device
    else:
        devices = request(args.host, args.port, '<ENMDEV >', '<ENMDEV ')
        names = devices.split(',') if devices else []
    result = {
        'host': args.host,
        'port': args.port,
        'devices': [
            read_device(args.host, args.port, name, calendar_offset)
            for name in names if name.casefold() != 'system'
        ],
    }
    result['readAt'] = datetime.now(timezone.utc).isoformat(timespec='seconds')
    if calendar_error:
        result['calendarError'] = calendar_error
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        temporary = args.output.with_suffix(args.output.suffix + '.tmp')
        temporary.write_text(payload, encoding='utf-8')
        temporary.replace(args.output)
    print(payload)


if __name__ == '__main__':
    main()

