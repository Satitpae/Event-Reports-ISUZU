export const deviceName = r => r.UserKey || '';
export function groupSetpoints(rows){
 const groups=new Map();
 for(const r of rows){if(typeof r.UserKey!=='string'||!r.UserKey.trim())continue;const type=String(r.Type??'unknown');if(!groups.has(type))groups.set(type,new Map());const names=groups.get(type);names.set(r.UserKey,(names.get(r.UserKey)||0)+1);}
 return [...groups].sort((a,b)=>Number(a[0])-Number(b[0])).map(([type,names])=>({type,setpoints:[...names].sort((a,b)=>a[0].localeCompare(b[0])).map(([name,count])=>({name,count}))}));
}
export function filterEvents(rows, f={}) {
 const query=(f.search||'').toLocaleLowerCase();
 return rows.filter(r=>(!f.from || r.DataDateTime?.slice(0,10)>=f.from)
  && (!f.to || r.DataDateTime?.slice(0,10)<=f.to)
  && (!f.device || deviceName(r)===f.device)
  && (!f.type || String(r.Type)===f.type)
  && (!f.message || r.Message===f.message)
  && (!f.month || r.DataDateTime?.startsWith(f.month))
  && (!f.day || r.DataDateTime?.slice(0,10)===f.day)
  && (f.end!=='missing' || !r.EndDateTime)
  && (f.end!=='complete' || !!r.EndDateTime)
  && (!query || [r.ID,r.EventID,r.UserKey,r.Message,r.Remark,r.Location].some(v=>String(v??'').toLocaleLowerCase().includes(query))))
  .sort((a,b)=>(b.DataDateTime||'').localeCompare(a.DataDateTime||'') || Number(b.ID)-Number(a.ID));
}
export function calendarDays(rows, month){
 const [year,m]=month.split('-').map(Number),count=new Date(Date.UTC(year,m,0)).getUTCDate();
 const days=Array.from({length:count},(_,i)=>({date:`${month}-${String(i+1).padStart(2,'0')}`,weekday:new Date(Date.UTC(year,m-1,i+1)).getUTCDay(),total:0,byType:{}}));
 for(const row of rows){if(!row.DataDateTime?.startsWith(month+'-'))continue;const day=days[Number(row.DataDateTime.slice(8,10))-1];if(!day)continue;day.total++;const type=String(row.Type??'unknown');day.byType[type]=(day.byType[type]||0)+1;}
 return days;
}
export function summarize(rows){return {total:rows.length,fail:rows.filter(r=>r.Message==='Status Fail').length,success:rows.filter(r=>r.Message==='Status Success').length,communication:rows.filter(r=>r.Message==='Communication Fail').length,web:rows.filter(r=>['101','102','103','104'].includes(String(r.Type))).length,complete:rows.filter(r=>!!r.EndDateTime).length};}
export function csv(rows){
 const cols=['ID','EventID','UserKey','Type','DataDateTime','EndDateTime','Message','AckDateTime','ResetDateTime'];
 const cell=v=>'"'+String(v??'').replace(/^[=+@-]/,"'$&").replaceAll('"','""')+'"';
 return '\ufeff'+[cols.map(cell).join(','),...rows.map(r=>cols.map(k=>cell(r[k])).join(','))].join('\r\n');
}
