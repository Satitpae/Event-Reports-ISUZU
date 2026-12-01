"""Read HView device names and communication values over its TCP service."""
import argparse
from datetime import datetime, timezone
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


def read_device(host, port, name):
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
    if args.device:
        names = args.device
    else:
        devices = request(args.host, args.port, '<ENMDEV >', '<ENMDEV ')
        names = devices.split(',') if devices else []
    result = {
        'readAt': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'host': args.host,
        'port': args.port,
        'devices': [
            read_device(args.host, args.port, name)
            for name in names if name.casefold() != 'system'
        ],
    }
    payload = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        temporary = args.output.with_suffix(args.output.suffix + '.tmp')
        temporary.write_text(payload, encoding='utf-8')
        temporary.replace(args.output)
    print(payload)


if __name__ == '__main__':
    main()

