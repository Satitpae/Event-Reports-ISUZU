const pumpStationConfigs = [
  {id:'P01',count:3},{id:'P02',count:5},{id:'P03',count:7},{id:'P04',count:1}
];
function renderPumpStation(config, station) {
  const tag = config.id.toLowerCase();
  const panel = document.querySelector('.p01-station[data-station="'+config.id+'"]');
  if (!panel) return;
  const get = suffix=>document.getElementById(tag+suffix);
  const labels = {standby:['Standby','พร้อมทำงาน'],running:['Running','กำลังสูบน้ำ'],overload:['Overload','โหลดเกิน · ตรวจสอบปั๊ม'],offline:['N/A','ขาดการสื่อสาร'],unknown:['N/A','ยังยืนยันสถานะไม่ได้']};
  const online = station?.plcOnline === true;
  const pumps = Array.from({length:config.count},(_,index)=>{
    const value=station?.pumps?.[index];
    return {state:online && Object.hasOwn(labels,value?.state) ? value.state : online ? 'unknown':'offline'};
  });
  const grid = get('Pumps');
  if (grid.children.length !== config.count) {
    grid.innerHTML = Array.from({length:config.count},(_,i)=>`<article class="p01-pump" data-state="offline"><div class="p01-pump-top"><h3>Pump ${String(i+1).padStart(2,'0')}</h3><span class="p01-pump-num">${config.id}-${i+1}</span></div><svg class="p01-motor" aria-hidden="true"><use href="#${tag}Motor"></use></svg><strong class="p01-state"></strong><span class="p01-state-th"></span><div class="p01-discharge"><span>W.DISCH</span><b>N/A</b></div></article>`).join('');
  }
  [...grid.children].forEach((card,index)=>{
    const state=pumps[index].state;
    card.dataset.state=state;
    card.querySelector('.p01-state').textContent=labels[state][0];
    card.querySelector('.p01-state-th').textContent=labels[state][1];
  });
  const running=pumps.filter(p=>p.state==='running').length;
  const overload=pumps.filter(p=>p.state==='overload').length;
  const unknown=pumps.filter(p=>p.state==='unknown').length;
  get('Summary').textContent=`ปั๊มทั้งหมด ${config.count} ตัว · ` + (online ? `ทำงาน ${running} ตัว`+(overload ? ` · Overload ${overload} ตัว`:'')+(unknown ? ` · รอยืนยัน ${unknown} ตัว`:'') : 'ขาดการสื่อสาร');
  const lost=station?.lostSince;
  const lostDate=lost ? new Date(lost.includes('T')?lost:lost.replace(' ','T')+'+07:00') : null;
  const lostText=lostDate && !Number.isNaN(lostDate.valueOf()) ? lostDate.toLocaleString('th-TH-u-ca-gregory',{timeZone:'Asia/Bangkok',year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}):'';
  const detail=lostText ? (station.lostTimeSource==='event'?' · ตั้งแต่ ':' · ตรวจพบเมื่อ ')+lostText:'';
  get('Plc').textContent='PLC_'+config.id+' · '+(online?'สื่อสารได้':'ขาดการสื่อสาร'+detail);
  const value=station?.waterLevel;
  const valid=station?.waterOnline===true && !station?.errors?.water && typeof value==='number' && Number.isFinite(value) && value>=0 && value<=100;
  panel.dataset.water=valid?'available':'unavailable';
  get('Level').textContent=valid ? value.toLocaleString('en-US',{minimumFractionDigits:2,maximumFractionDigits:2}):'N/A';
  get('Fill').style.height=valid?value+'%':'0%';
  get('Tank').setAttribute('aria-label',valid?`ระดับน้ำ ${config.id} ${value}%`:`ยังไม่มีข้อมูลระดับน้ำ ${config.id}`);
  get('Time').textContent=station?.pumpTime?'ตรวจสถานะปั๊ม '+new Date(station.pumpTime).toLocaleString('th-TH-u-ca-gregory',{year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',minute:'2-digit',second:'2-digit'}):'กำลังรอข้อมูลจากระบบ';
}
function renderStations(stations) {
  for (const config of pumpStationConfigs) renderPumpStation(config,(stations||[]).find(s=>s.id===config.id));
}
renderStations([]);
