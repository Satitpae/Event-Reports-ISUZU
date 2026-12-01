function renderP01(station) {
  const panel = document.querySelector('.p01-station');
  if (!panel) return;
  const labels = {standby:['Standby','พร้อมทำงาน'],running:['Running','กำลังสูบน้ำ'],overload:['Overload','โหลดเกิน · ตรวจสอบปั๊ม'],unknown:['ยังยืนยันไม่ได้','กำลังรอข้อมูลสถานะ']};
  const pumps = station?.pumps || [1,2,3].map(number=>({number,state:'unknown'}));
  const grid = document.getElementById('p01Pumps');
  if (!grid.children.length) {
    grid.innerHTML = [1,2,3].map(n=>`<article class="p01-pump" data-state="unknown"><div class="p01-pump-top"><h3>Pump 0${n}</h3><span class="p01-pump-num">P01-${n}</span></div><svg class="p01-motor" aria-hidden="true"><use href="#p01Motor"></use></svg><strong class="p01-state"></strong><span class="p01-state-th"></span><div class="p01-discharge"><span>W.DISCH</span><b>N/A</b></div></article>`).join('');
  }
  [...grid.children].forEach((card,index)=>{
    const state = Object.hasOwn(labels,pumps[index]?.state) ? pumps[index].state : 'unknown';
    card.dataset.state = state;
    card.querySelector('.p01-state').textContent = labels[state][0];
    card.querySelector('.p01-state-th').textContent = labels[state][1];
  });
  const running = pumps.filter(p=>p.state==='running').length;
  const overload = pumps.filter(p=>p.state==='overload').length;
  const unknown = pumps.filter(p=>!p.state || p.state==='unknown').length;
  document.getElementById('p01Summary').textContent = `ปั๊มทั้งหมด 3 ตัว · ทำงาน ${running} ตัว` + (overload ? ` · Overload ${overload} ตัว`:'') + (unknown ? ` · รอยืนยัน ${unknown} ตัว`:'');
  document.getElementById('p01Plc').textContent = 'PLC_P01 · '+(station?.plcOnline ? 'สื่อสารได้' : 'ยังยืนยันการสื่อสารไม่ได้');
  const value = station?.waterLevel;
  const valid = typeof value==='number' && Number.isFinite(value) && value>=0 && value<=100;
  document.getElementById('p01Level').textContent = valid ? value.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}) : '—';
  document.getElementById('p01Fill').style.height = valid ? value+'%' : '0%';
  document.getElementById('p01Tank').setAttribute('aria-label',valid ? `ระดับน้ำ P-01 ${value}%`:'ยังไม่มีข้อมูลระดับน้ำ P-01');
  const waterTime = station?.waterTime || '—';
  document.getElementById('p01WaterNote').textContent = valid ? 'ข้อมูลระดับน้ำ '+waterTime : 'ยังไม่มีข้อมูลระดับน้ำ';
  document.getElementById('p01Time').textContent = station?.pumpTime ? 'ตรวจสถานะปั๊ม '+new Date(station.pumpTime).toLocaleString('th-TH',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}) : 'กำลังรอข้อมูลจากระบบ';
}
renderP01(null);
