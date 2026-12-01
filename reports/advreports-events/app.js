const dataset=JSON.parse(document.getElementById('data').textContent);
const all=dataset.events.filter(r=>typeof r.UserKey==='string'&&r.UserKey.trim()).map(r=>r.UserKey.startsWith('Commu_Status_') ? {...r,UserKey:'Commu_Status'} : r), types=new Map(dataset.eventtype.map(r=>[String(r.ID),r.Name]));
const $=id=>document.getElementById(id), fmt=n=>n.toLocaleString('en-US');
const escapeHtml=v=>String(v??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const dateLabel=v=>v?v.slice(8,10)+'/'+v.slice(5,7)+'/'+v.slice(0,4)+(v.length>10?' '+v.slice(11):''):'—';
const fields=['from','to','device','type','message','month','search'];
const typeColors={'0':'#4c88c4','1':'#467ac0','2':'#c85b63','3':'#913b70','4':'#8074bb','5':'#8b9b55','6':'#697c92','7':'#aa805d','101':'#3c9b91','102':'#71bcb4','103':'#d5965b','104':'#599cac','2001':'#5c759d'};
const typeColor=id=>typeColors[id]||'#8996a6';
const typeLabel=id=>types.get(String(id))||`Type ${id}`;
const foundTypes=[...new Set(all.map(r=>String(r.Type??'unknown')))].sort((a,b)=>Number(a)-Number(b));
const typeLegend=()=>foundTypes.map(id=>`<span><i style="background:${typeColor(id)}"></i>${escapeHtml(typeLabel(id))} (${escapeHtml(id)})</span>`).join('');
let historySelection=null,filtered=[],page=1,timer,selectedDay='',calendarMonth='';
function option(select,value,label){const o=document.createElement('option');o.value=value;o.textContent=label;select.append(o);}
const environmentSetpoints=['Temp Outdoor','CO2','Wind Speed','PM2.5','Humidity'];
const devices=new Map([...environmentSetpoints,'Commu_Status'].map(name=>[name,name]));
for(const r of all){const name=deviceName(r);if(name)devices.set(name,name);}
for(const [v,n] of [...devices].sort((a,b)=>a[0].localeCompare(b[0])))option($('device'),v,n);
for(const [id,name] of types)option($('type'),id,`${name} (${id})`);
for(const msg of [...new Set(all.map(r=>r.Message).filter(Boolean))].sort())option($('message'),msg,msg);
const timestamps=all.map(r=>r.DataDateTime).filter(Boolean).sort();
const snapshotDay=dataset.extractedAt?.slice(0,10)||timestamps.at(-1)?.slice(0,10);
const firstMonth=dataset.month||timestamps[0]?.slice(0,7)||snapshotDay?.slice(0,7)||`${dataset.year}-01`;
const latestMonth=dataset.month||timestamps.at(-1)?.slice(0,7)||firstMonth;
const months=[];
const cursor=new Date(firstMonth+'-01T00:00:00Z');
for(let key=firstMonth;key<=latestMonth;key=cursor.toISOString().slice(0,7)){
 months.push(key);
 const label=cursor.toLocaleDateString('th-TH-u-ca-gregory',{month:'long',year:'numeric',timeZone:'UTC'});
 option($('month'),key,label);
 option($('calendarMonth'),key,label);
 cursor.setUTCMonth(cursor.getUTCMonth()+1);
}
calendarMonth=latestMonth;
const latestEvent = timestamps.at(-1);
$('coverage').textContent = latestEvent ? 'ข้อมูลล่าสุด ' + dateLabel(latestEvent).slice(0,16) + ' น.' : 'ไม่พบข้อมูลเหตุการณ์';
document.title='Event Reports · EMS';
function duration(r){if(!r.EndDateTime)return '—';const d=(Date.parse(r.EndDateTime.replace(' ','T')+'Z')-Date.parse(r.DataDateTime.replace(' ','T')+'Z'))/1000;if(!Number.isFinite(d)||d<0)return 'ตรวจสอบเวลา';const days=Math.floor(d/86400),h=Math.floor(d%86400/3600),m=Math.floor(d%3600/60);return `${days?days+' วัน ':''}${h} ชม. ${m} นาที ${d%60} วิ.`;}
function tag(r){const cls=r.Message==='Status Fail'?'fail':r.Message==='Status Success'?'success':'';return `<span class="tag ${cls}">${escapeHtml(r.Message||'—')}</span>`;}
function render(){
 historySelection=null;
 const f={...Object.fromEntries(fields.map(k=>[k,$(k).value])),day:selectedDay};
 const invalid=f.from&&f.to&&f.from>f.to;
 filtered=invalid?[]:filterEvents(all,f);
 const countsBySetpoint = new Map();
 for (const row of invalid?[]:filterEvents(all,{...f,device:''})) countsBySetpoint.set(row.UserKey, (countsBySetpoint.get(row.UserKey) || 0) + 1);
 const countFor = name => countsBySetpoint.get(name) || 0;
 $('setpointTotals').innerHTML = [...environmentSetpoints,'Commu_Status'].map(name =>
   `<button class="card type-card ${f.device===name?'selected':''}" data-setpoint="${name}" aria-pressed="${f.device===name}"><div class="label">${name}</div><div class="number">${fmt(countFor(name))}</div></button>`
 ).join('');
 $('filterNote').textContent=invalid?'วันที่เริ่มต้องไม่เกินวันที่สิ้นสุด':`แสดง ${fmt(filtered.length)} จาก ${fmt(all.length)} บันทึก${selectedDay?' · วันที่ '+dateLabel(selectedDay):''} · เรียงเวลาใหม่ไปเก่า`;
 $('historyTitle').textContent=selectedDay?`ประวัติเหตุการณ์วันที่ ${dateLabel(selectedDay)}`:'ประวัติเหตุการณ์';
 const cardRows=invalid?[]:filterEvents(all,{...f,type:''});
 const countsForCards=new Map();for(const r of cardRows){const id=String(r.Type??'unknown');countsForCards.set(id,(countsForCards.get(id)||0)+1);}
 $('cards').innerHTML=`<button class="card type-card ${!f.type?'selected':''}" data-type="" aria-pressed="${!f.type}"><div class="label">ทุก Type</div><div class="number">${fmt(cardRows.length)}</div></button>`+foundTypes.map(id=>`<button class="card type-card ${f.type===id?'selected':''}" data-type="${escapeHtml(id)}" aria-pressed="${f.type===id}" style="--type-color:${typeColor(id)}"><div class="label">${escapeHtml(typeLabel(id))} <small>(${escapeHtml(id)})</small></div><div class="number">${fmt(countsForCards.get(id)||0)}</div></button>`).join('');
 const typeCounts=new Map();
 for(const r of filtered){typeCounts.set(String(r.Type),(typeCounts.get(String(r.Type))||0)+1);}
 $('typeCounts').innerHTML=[...typeCounts].sort((a,b)=>b[1]-a[1]).map(([id,n])=>`<tr><td><button class="link" data-type="${escapeHtml(id)}"><i class="type-dot" style="background:${typeColor(id)}"></i>${escapeHtml(typeLabel(id))}</button></td><td>${escapeHtml(id)}</td><td>${fmt(n)}</td></tr>`).join('')||'<tr><td colspan="3">ไม่พบข้อมูล</td></tr>';
 renderCalendar(f,invalid);renderSetpoints();charts(f,invalid);renderRows();$('export').disabled=!filtered.length;
}
function renderSetpoints(){
 $('dailySetpoints').hidden=!selectedDay;
 if(!selectedDay)return;
 const groups=groupSetpoints(filtered),names=new Set(filtered.map(r=>r.UserKey));
 $('dailySetpointTitle').textContent=`Setpoint วันที่ ${dateLabel(selectedDay)}`;
 $('dailySetpointNote').textContent=`${names.size} ชื่อ · ${groups.length} Type · ${fmt(filtered.length)} บันทึกตามตัวกรอง`;
 $('dailySetpointGroups').innerHTML=groups.map(g=>`<section class="setpoint-type"><h3><i class="type-dot" style="background:${typeColor(g.type)}"></i>${escapeHtml(typeLabel(g.type))} (Type ${escapeHtml(g.type)}) <small>· ${g.setpoints.length} ชื่อ</small></h3><div class="tablewrap"><table><thead><tr><th>ชื่อ Setpoint (UserKey)</th><th>จำนวนบันทึก</th><th>รายการ</th></tr></thead><tbody>${g.setpoints.map(s=>`<tr><td style="white-space:normal">${escapeHtml(s.name)}</td><td>${fmt(s.count)}</td><td><button class="link" data-setpoint="${escapeHtml(s.name)}" data-setpoint-type="${escapeHtml(g.type)}">ดูบันทึก</button></td></tr>`).join('')}</tbody></table></div></section>`).join('')||'<p class="empty">ไม่มี Setpoint ที่ตรงกับตัวกรองในวันนี้</p>';
}
function renderCalendar(f,invalid){
 const context=invalid?[]:filterEvents(all,{...f,month:calendarMonth,day:''});
 const days=calendarDays(context,calendarMonth),max=Math.max(1,...days.map(d=>d.total));
 $('calendarMonth').value=calendarMonth;
 $('calendarPrev').disabled=calendarMonth===firstMonth;$('calendarNext').disabled=calendarMonth===latestMonth;
 $('calendarNote').textContent=`แบ่งตาม Type · เดือนนี้ ${fmt(context.length)} บันทึกตามตัวกรอง · คลิกวันที่เพื่อดูรายการด้านล่าง`;
 $('calendarLegend').innerHTML=typeLegend();
 $('daySelection').textContent=selectedDay?`เลือก ${dateLabel(selectedDay)} · ${fmt(filtered.length)} บันทึก`:'ยังไม่ได้เลือกวัน · ตารางด้านล่างแสดงตามตัวกรอง';
 let cells='<div class="calendar-pad" aria-hidden="true"></div>'.repeat((days[0].weekday+6)%7);
 cells+=days.map(d=>{const future=d.date>snapshotDay,excluded=(!invalid&&((f.from&&d.date<f.from)||(f.to&&d.date>f.to))),selected=selectedDay===d.date;const entries=Object.entries(d.byType).sort((a,b)=>b[1]-a[1]);const label=future?'หลังเวลาอ่านข้อมูล':excluded?'นอกช่วงที่กรอง':d.total?`${fmt(d.total)} บันทึก`:'ไม่มีบันทึกตามตัวกรอง';const breakdown=entries.map(([id,n])=>`${typeLabel(id)} (${id}): ${fmt(n)}`).join(', ');const aria=`${dateLabel(d.date)} ${label}${breakdown?', '+breakdown:''}`;
 return `<button class="calendar-day ${selected?'selected':''} ${future||excluded?'unavailable':''}" data-day="${d.date}" aria-pressed="${selected}" aria-label="${escapeHtml(aria)}" title="${escapeHtml(aria)}" ${future||excluded?'disabled':''}><span class="day-number">${Number(d.date.slice(8))}</span><span class="day-total">${d.total?fmt(d.total):'—'}</span><span class="day-caption">${d.total?'บันทึก':future?'หลัง snapshot':excluded?'นอกช่วง':'ไม่มีบันทึก'}</span>${d.total?`<span class="day-bar" style="opacity:${.3+.7*d.total/max}">${entries.map(([id,n])=>`<i style="width:${n/d.total*100}%;background:${typeColor(id)}"></i>`).join('')}</span><span class="day-breakdown" aria-hidden="true">${entries.slice(0,3).map(([id,n])=>`<span><i class="type-dot" style="background:${typeColor(id)}"></i><span class="type-long">${escapeHtml(typeLabel(id))}</span><span class="type-short">${escapeHtml(id)}</span>: ${fmt(n)}</span>`).join('')}${entries.length>3?`<span class="muted">+${entries.length-3} Type</span>`:''}</span>`:''}</button>`;
 }).join('');
 $('calendarGrid').innerHTML=cells;
}
function charts(f,invalid){
 // Keep the other Setpoints visible while drilling into one name.
 const rankingRows=invalid?[]:filterEvents(all,{...f,device:''});
 const ranks=new Map();for(const r of rankingRows){const n=deviceName(r);if(n){const key=n;if(!ranks.has(key))ranks.set(key,{name:n,n:0});ranks.get(key).n++;}}
 const ordered=[...ranks].sort((a,b)=>b[1].n-a[1].n).slice(0,8),top=ordered[0]?.[1].n||1;
 $('rankingSelection').textContent=f.device?`กำลังดู: ${f.device}`:'ทุก Setpoint · คลิกชื่อเพื่อกรอง คลิกชื่อเดิมซ้ำเพื่อกลับ';
 $('clearSetpoint').hidden=!f.device;
 $('ranking').innerHTML=ordered.map(([key,v])=>`<button class="rank ${f.device===key?'rank-selected':''}" aria-pressed="${f.device===key}" data-device="${escapeHtml(key)}" title="${f.device===key?'ยกเลิกการเลือก':'ดู'} ${escapeHtml(v.name)}"><span>${escapeHtml(v.name)}</span><span class="track"><span style="width:${v.n/top*100}%"></span></span><b>${fmt(v.n)}</b></button>`).join('')||'<div class="empty">ไม่มีจุดสัญญาณในผลที่เลือก</div>';
}
function renderRows(){
 const historyRows=historySelection ? filtered.filter(r=>r.UserKey===historySelection.name && String(r.Type)===historySelection.type) : filtered;
 $('clearHistorySelection').hidden=!historySelection;
 $('historySelection').textContent=historySelection ? `${historySelection.name} · Type ${historySelection.type}` : '';

 const size=Number($('pageSize').value),pages=Math.max(1,Math.ceil(historyRows.length/size));page=Math.max(1,Math.min(page,pages));const start=(page-1)*size;
$('rows').innerHTML=historyRows.slice(start,start+size).map(r=>`<tr><td><span class="history-label" aria-hidden="true">เวลาเริ่ม</span><span>${dateLabel(r.DataDateTime)}</span></td><td><span class="history-label" aria-hidden="true">Setpoint / UserKey</span><span>${escapeHtml(r.UserKey||'ไม่ระบุ UserKey')}</span></td><td><span class="history-label" aria-hidden="true">ประเภท</span><span>${escapeHtml(types.get(String(r.Type))||r.Type||'—')}</span></td><td><span class="history-label" aria-hidden="true">ข้อความ</span><span>${tag(r)}</span></td><td><span class="history-label" aria-hidden="true">เวลาจบ</span><span>${dateLabel(r.EndDateTime)}</span></td><td><span class="history-label" aria-hidden="true">ระยะเวลาของรายการ</span><span>${duration(r)}</span></td></tr>`).join('')||'<tr><td colspan="6" class="empty">ไม่พบเหตุการณ์ที่ตรงกับตัวกรอง</td></tr>';
 $('count').textContent=`${fmt(historyRows.length)} บันทึก`; $('pageInfo').textContent=`${historyRows.length?fmt(start+1):0}–${fmt(Math.min(start+size,historyRows.length))} · หน้า ${page}/${fmt(pages)}`;
 $('prev').disabled=page===1;$('next').disabled=page>=pages;
}
for(const id of fields)$(id).addEventListener(id==='search'?'input':'change',()=>{clearTimeout(timer);if(['from','to','month'].includes(id))selectedDay='';if(id==='month'&&$('month').value)calendarMonth=$('month').value;timer=setTimeout(()=>{page=1;render();},id==='search'?150:0);});
$('reset').onclick=()=>{clearTimeout(timer);for(const id of fields)$(id).value='';selectedDay='';calendarMonth=latestMonth;page=1;render();};
$('prev').onclick=()=>{page--;renderRows();};$('next').onclick=()=>{page++;renderRows();};$('pageSize').onchange=()=>{page=1;renderRows();};
$('calendarGrid').onclick=e=>{const b=e.target.closest('[data-day]');if(b&&!b.disabled){selectedDay=b.dataset.day;page=1;render();$('dailySetpointTitle').scrollIntoView({behavior:'smooth',block:'start'});$('dailySetpointTitle').focus({preventScroll:true});}};
function changeCalendar(month){calendarMonth=month;$('month').value=month;selectedDay='';page=1;render();}
$('calendarMonth').onchange=()=>changeCalendar($('calendarMonth').value);
for(const [id,step] of [['calendarPrev',-1],['calendarNext',1]])$(id).onclick=()=>{const month=months[months.indexOf(calendarMonth)+step];if(month)changeCalendar(month);};
$('calendarLatest').onclick=()=>changeCalendar(latestMonth);
$('calendarAll').onclick=()=>{selectedDay='';$('month').value=calendarMonth;page=1;render();};
function showHistory(){$('historyTitle').scrollIntoView({behavior:'smooth',block:'start'});$('historyTitle').focus({preventScroll:true});}
$('calendarDetails').onclick=showHistory;
function selectSetpointCard(e){
 const card=e.target.closest('[data-setpoint]');
 if(!card)return;
 const device=$('device');
 device.value=device.value===card.dataset.setpoint?'':card.dataset.setpoint;
 page=1;
 render();
 showHistory();
}
$('setpointTotals').onclick=selectSetpointCard;
$('ranking').onclick=e=>{const b=e.target.closest('[data-device]');if(b){$('device').value=$('device').value===b.dataset.device?'':b.dataset.device;page=1;render();}};
$('clearSetpoint').onclick=()=>{$('device').value='';page=1;render();};
function selectType(e){const b=e.target.closest('[data-type]');if(b){$('type').value=b.dataset.type;page=1;render();}}
$('cards').onclick=selectType;$('typeCounts').onclick=selectType;
$('dailySetpointGroups').onclick=e=>{
 const button=e.target.closest('[data-setpoint]');
 if(!button)return;
 historySelection={name:button.dataset.setpoint,type:button.dataset.setpointType};
 page=1;
 renderRows();
 showHistory();
};
$('clearHistorySelection').onclick=()=>{historySelection=null;page=1;renderRows();};
$('export').onclick=()=>{const url=URL.createObjectURL(new Blob([csv(filtered)],{type:'text/csv;charset=utf-8'})),a=document.createElement('a');a.href=url;a.download=`event-reports-${selectedDay||$('month').value||dataset.year}.csv`;a.click();setTimeout(()=>URL.revokeObjectURL(url),1000);};
render();
