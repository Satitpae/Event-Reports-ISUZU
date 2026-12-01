"""Prepare the operational shell without saved preview measurements."""
import json
import re


def prepare_shell(source):
    source = source.replace('<html lang="th">', '<html lang="th" data-live="true">')
    source = source.replace('PQ Dashboard · ทดสอบเมนูหลัก', 'PQ Dashboard 1.0.11')
    source = source.replace(
        'หน้าทดสอบเมนูหลัก · ข้อมูลจากชุดทดสอบที่บันทึกไว้',
        'ระบบติดตามคุณภาพไฟฟ้าและบริหารจัดการน้ำฝนภายในโรงงาน',
    )
    source = re.sub(r'<div class="hm-scenarios".*?</div>', '', source, flags=re.S)
    source = re.sub(r'<article class="hm-device"[^>]*>.*?</article>', '', source, flags=re.S)
    source = re.sub(r'(id="hmDeviceTitle">).*?(</h2>)', r'\1สถานะการสื่อสาร\2', source)
    source = re.sub(
        r'(<section class="hm-devices".*?<p class="hm-footer">).*?(</p>)',
        r'\1กำลังอ่านสถานะการสื่อสาร…\2', source, flags=re.S,
    )
    empty = dict.fromkeys(('temperature', 'humidity', 'pm', 'co2', 'wind', 'degrees', 'direction', 'rain', 'raining'))
    empty.update(title='กำลังอ่านข้อมูล', note='', timestamp='—', sourceTimes={})
    source = re.sub(
        r'const environmentScenarios = \{.*?\n\};',
        'const environmentScenarios = '+json.dumps({'actual': empty}, ensure_ascii=False)+';',
        source, flags=re.S,
    )
    return source
