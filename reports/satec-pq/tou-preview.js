// Disposable preview: timestamps are treated as local meter wall-clock time.
// Only months present in this sample are supported by the holiday calendar.
const TOU_HOLIDAYS = new Set(['2026-08-12','2026-10-13','2026-10-23']);
function touBucket(ms) {
  const date = new Date(ms), day = date.toISOString().slice(0,10);
  if (!/^2026-(08|09|10)-/.test(day)) throw Error('ยังไม่มีปฏิทิน TOU สำหรับช่วงนี้');
  if ([0,6].includes(date.getUTCDay()) || TOU_HOLIDAYS.has(day)) return 'holiday';
  const minute = date.getUTCHours()*60 + date.getUTCMinutes();
  return minute>=540 && minute<1320 ? 'on' : 'off';
}
function calculateTou(logs) {
  const days = new Map();
  const quarter = r => Math.round(r.DoubleTime/900000)*900000;
  for (let i=0;i<logs.length;i++) {
    const r=logs[i], end=quarter(r), start=end-900000;
    if (Math.abs(r.DoubleTime-end)>45000) continue;
    const date=new Date(start).toISOString().slice(0,10), bucket=touBucket(start);
    if(!days.has(date))days.set(date,{date,on:0,off:0,holiday:0,total:null,onMax:null,offMax:null,holidayMax:null,intervals:0,invalid:0});
    const d=days.get(date), maxKey=bucket+'Max';
    if(d[maxKey]===null || r['kW IMP BD']>d[maxKey]) {
      d[maxKey]=r['kW IMP BD'];
      d[maxKey+'At']=r.stamp || new Date(r.DoubleTime).toISOString().replace('T',' ').replace('Z','');
    }
    const p=logs[i-1];
    if(!p || quarter(p)!==start || Math.abs(p.DoubleTime-start)>45000 || r['kWh IMPORT']<p['kWh IMPORT']){d.invalid++;continue;}
    const delta=r['kWh IMPORT']-p['kWh IMPORT'];d[bucket]+=delta;d.total=(d.total??0)+delta;d.intervals++;
  }
  return [...days.values()].map(d=>({...d,status:d.intervals===96&&d.invalid===0?'ครบ 96 ช่วง':`บางช่วง · ${d.intervals}/96`}));
}
