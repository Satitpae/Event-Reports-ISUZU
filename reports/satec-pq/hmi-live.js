// The server refreshes the device snapshot independently of page navigation.
let hmiChecking = false;
function renderCommunication(snapshot) {
  const panel = document.getElementById('floodStatus');
  const grid = panel.querySelector('.hm-device-grid');
  const communicationFailed = snapshot.errors?.communication && snapshot.errors.communication !== 'SomeDevicesUnavailable';
  const cards = (snapshot.devices || []).map(device => {
    const article = document.createElement('article');
    article.className = 'hm-device';
    const valid = !communicationFailed && device.readStatus === 'value_received';
    article.dataset.communication = valid && device.communicationValue === 0 ? 'success' : valid && device.communicationValue === 1 ? 'fail' : 'unknown';
    const title = document.createElement('h4');
    title.textContent = device.device;
    const state = document.createElement('span');
    state.className = 'hm-device-state';
    state.textContent = article.dataset.communication === 'success' ? 'Success' : article.dataset.communication === 'fail' ? 'Fail' : 'ยังยืนยันสถานะไม่ได้';
    const details = document.createElement('dl');
    const field = document.createElement('div');
    field.className = 'hm-device-last';
    const label = document.createElement('dt');
    label.textContent = 'สื่อสารสำเร็จล่าสุด';
    const value = document.createElement('dd');
    value.textContent = device.lastSuccess ? device.lastSuccess.slice(8,10)+'/'+device.lastSuccess.slice(5,7)+'/'+device.lastSuccess.slice(0,4)+' '+device.lastSuccess.slice(11,19) : 'ไม่มีเวลาสำเร็จที่บันทึกไว้';
    field.append(label,value);
    details.append(field);
    article.append(title,state,details);
    return article;
  });
  grid.replaceChildren(...cards);
  document.getElementById('hmDeviceTitle').textContent = 'สถานะการสื่อสาร · '+cards.length+' อุปกรณ์';
  panel.querySelector('.hm-footer').textContent = snapshot.pending ? 'กำลังอ่านสถานะการสื่อสาร…' :
    (snapshot.errors?.communication ? 'อ่านสถานะบางส่วนไม่ได้ · ' : '') +
    'อ่านข้อมูลเมื่อ '+(snapshot.communicationReadAt || '—')+' · ตรวจข้อมูลทุก 60 วินาที';
}
async function refreshHmi() {
  if (hmiChecking || document.hidden) return;
  hmiChecking = true;
  try {
    const response = await fetch('/api/hmi', {cache:'no-store',signal:AbortSignal.timeout(10000)});
    if (!response.ok) throw new Error('HMI data unavailable');
    const snapshot = await response.json();
    if (snapshot.environment) {
      environmentScenarios.actual = snapshot.environment;
      const actualButton = document.querySelector('[data-scenario="actual"]');
      if (!actualButton || actualButton.getAttribute('aria-pressed') === 'true') {
        setEnvironmentScenario('actual');
        document.getElementById('hmDataNote').textContent =
          (snapshot.errors?.environment ? 'อ่านข้อมูลใหม่ไม่ได้ · ' : '') +
          'เวลาข้อมูล '+Object.values(snapshot.environment.sourceTimes).filter(Boolean).sort().join(' / ')+
          ' · ตรวจข้อมูลทุก 60 วินาที · เกณฑ์สีสำหรับการแสดงผล';
      }
    }
    renderStations(snapshot.stations);
    renderCommunication(snapshot);
  } catch {
    renderStations([]);
    if (document.documentElement.dataset.live === 'true') {
      document.getElementById('hmDataStatus').textContent = 'กำลังรอการเชื่อมต่อข้อมูล';
      document.getElementById('floodStatus').querySelector('.hm-footer').textContent = 'ติดต่อระบบอ่านข้อมูลไม่ได้ · กำลังลองใหม่';
      for (const card of document.querySelectorAll('#floodStatus .hm-device')) {
        card.dataset.communication = 'unknown';
        card.querySelector('.hm-device-state').textContent = 'ยังยืนยันสถานะไม่ได้';
      }
    }
  } finally {
    hmiChecking = false;
  }
}
refreshHmi();
setInterval(refreshHmi, 5000);
document.addEventListener('visibilitychange', refreshHmi);
