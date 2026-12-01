// PM175 Modbus guide 3.9: primary=(sample-offset)*multiplier/divisor.
// PAS MDB SampleRate is milliseconds/sample (consistent with frequency*points/cycle).
function waveSeriesData(selected,waves){
 const names=['V1','V2','V3','I1','I2','I3'];
 const records=waves.V1.filter(r=>r.waveLog===selected.waveLog&&r.SeriesNo===selected.SeriesNo).sort((a,b)=>a.RecordNo-b.RecordNo);
 const start=records[0].DoubleTimeStart,rows=[],metadata=[];
 for(const [recordIndex,base] of records.entries()){
  const channels=names.map(name=>({name,r:waves[name].find(r=>r.waveLog===base.waveLog&&r.SeriesNo===base.SeriesNo&&r.RecordNo===base.RecordNo&&r.DoubleTimeStart===base.DoubleTimeStart)}));
  for(const c of channels){c.samples=c.r?String(c.r.Data).split(',').map(Number):[];metadata.push(c);}
  let step=1000/(base.SampleFreq*base.PointsPerCycle);
  if(!Number.isFinite(step)||step<=0)throw Error('Waveform sampling frequency ไม่ถูกต้อง');
  // MDB record timestamps have millisecond precision. Distribute samples between
  // adjacent starts using the average interval; frequency can change in an event.
  const next=records[recordIndex+1],duration=next?next.DoubleTimeStart-base.DoubleTimeStart:null;
  if(duration>0)step=duration/base.PointsPerRecord;
  for(let i=0;i<base.PointsPerRecord;i++){
   const time=base.DoubleTimeStart+i*step,row={DoubleTime:time,elapsedMs:time-start,stamp:new Date(Math.round(time)).toISOString().replace('T',' ').replace('Z',''),record:base.RecordNo};
   for(const c of channels){const raw=c.samples[i];row['raw_'+c.name]=raw??null;row[c.name]=c.r&&Number.isFinite(raw)&&c.r.ScaleAD>0?(raw-c.r.ZeroOffs)*c.r.Scale/c.r.ScaleAD/(c.name.startsWith('V')?1000:1):null;}
   rows.push(row);
  }
 }
 const last=records.at(-1),end=last.DoubleTimeStart+last.PointsPerRecord*1000/(last.SampleFreq*last.PointsPerCycle);
 return {rows,metadata,start,end,trigger:records[0].DoubleTimeTrigg,records};
}
function wavePhasorData(state){
 const cursor=state.rows[state.cursor],record=state.records.find(r=>r.RecordNo===cursor.record);
 const n=record.PointsPerCycle,first=state.rows.findIndex(r=>r.record===record.RecordNo),last=state.rows.findLastIndex(r=>r.record===record.RecordNo);
 const start=Math.max(first,Math.min(state.cursor,last-n+1)),window=state.rows.slice(start,start+n);
 const channels=['V1','V2','V3','I1','I2','I3'].map(name=>{
  const values=window.map(r=>r[name]);if(values.length!==n||values.some(v=>v===null||!Number.isFinite(v)))return {name,rms:null,fundamental:null,valid:false};
  let real=0,imag=0,sum=0;values.forEach((v,i)=>{real+=v*Math.cos(2*Math.PI*i/n)*2/n;imag-=v*Math.sin(2*Math.PI*i/n)*2/n;sum+=v*v;});
  const rms=Math.sqrt(sum/n),fundamental=Math.hypot(real,imag)/Math.sqrt(2),valid=rms>0&&fundamental/rms>=.5;
  return {name,rms,fundamental,phase:Math.atan2(imag,real)*180/Math.PI,valid};
 });
 const reference=channels[0];channels.forEach(c=>{c.angle=c.valid&&reference.valid?((c.phase-reference.phase+540)%360)-180:null;});
 return {channels,start:window[0].stamp,end:window.at(-1).stamp,n,referenceValid:reference.valid};
}
