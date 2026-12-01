// Shared range and cursor keep voltage/current on the same sample.
let waveState={rows:[],from:0,to:0,cursor:0,pinned:false};
function waveWindow(length,from,to){
  const last=Math.max(0,length-1);from=Math.max(0,Math.min(last,Math.round(from)));
  to=Math.max(from,Math.min(last,Math.round(to)));
  return {from,to};
}
function waveRange(from,to){Object.assign(waveState,waveWindow(waveState.rows.length,from,to));waveState.cursor=Math.max(waveState.from,Math.min(waveState.to,waveState.cursor));drawWaveCharts();}
function waveZoom(factor,anchor=waveState.cursor){
  const s=waveState,size=s.to-s.from+1,next=Math.min(s.rows.length,Math.max(8,Math.round(size*factor)));
  const ratio=(anchor-s.from)/Math.max(1,size-1);let from=Math.round(anchor-ratio*(next-1));
  from=Math.max(0,Math.min(s.rows.length-next,from));waveRange(from,from+next-1);
}
function interactiveWaves(rows,meta={}){waveState={...meta,rows,from:0,to:Math.max(0,rows.length-1),cursor:0,pinned:false};drawWaveCharts();}
function drawWaveCharts(){
  for(const [id,keys] of [['waveV',['V1','V2','V3']],['waveI',['I1','I2','I3']]]){
    const el=$(id),s=waveState;
    plot(id,s.rows.slice(s.from,s.to+1),keys.map((key,i)=>({key,label:id==='waveV'?['V12','V23','V31'][i]:key})),{samples:true,sampleOffset:s.from,waveTime:true});
    const svg=el.querySelector('svg');if(!svg)continue;
    svg.setAttribute('tabindex','0');svg.setAttribute('aria-label',`รูปคลื่น ${keys.join(' ')} เวลา ${fmt(s.rows[s.from].elapsedMs,2)} ถึง ${fmt(s.rows[s.to].elapsedMs,2)} ms`);
    const toolbar=document.createElement('div');toolbar.className='wave-tools';
    for(const [label,action] of [['ขยาย' ,()=>waveZoom(.5)],['ย่อ',()=>waveZoom(2)],['เลื่อนซ้าย',()=>wavePan(-1)],['เลื่อนขวา',()=>wavePan(1)],['แสดงทั้งหมด',()=>waveRange(0,s.rows.length-1)],['ยกเลิกการตรึง',()=>{s.pinned=false;updateWaveCursor();}]]){
      const b=document.createElement('button');b.type='button';b.textContent=label;b.addEventListener('click',action);toolbar.append(b);
    }
    const range=document.createElement('span');range.className='caption';range.textContent=`${fmt(s.rows[s.from].elapsedMs,2)}–${fmt(s.rows[s.to].elapsedMs,2)} ms · ${s.to-s.from+1}/${s.rows.length} จุด`;toolbar.append(range);
    let existing=el.parentElement.querySelector('.wave-tools');if(existing)existing.replaceWith(toolbar);else el.before(toolbar);
    let readout=el.parentElement.querySelector('.wave-readout');if(!readout){readout=document.createElement('div');readout.className='wave-readout';readout.setAttribute('aria-live','polite');el.after(readout);}
    let slider=el.parentElement.querySelector('.wave-cursor');if(!slider){const label=document.createElement('label');label.className='wave-cursor';label.textContent='เลือกจุดเวลา';slider=document.createElement('input');slider.type='range';slider.setAttribute('aria-label',`เลือก sample ${keys.join(' / ')}`);slider.addEventListener('input',()=>{waveState.cursor=Number(slider.value);waveState.pinned=true;updateWaveCursor();});label.append(slider);readout.after(label);}else slider=slider.querySelector('input');
    slider.min=s.from;slider.max=s.to;slider.step=1;slider.value=s.cursor;
    const at=e=>{const r=svg.getBoundingClientRect(),w=svg.viewBox.baseVal.width;const t=s.rows[s.from].elapsedMs+Math.max(0,Math.min(1,((e.clientX-r.left)/r.width*w-72)/(w-92)))*(s.rows[s.to].elapsedMs-s.rows[s.from].elapsedMs);let best=s.from;for(let i=s.from+1;i<=s.to;i++)if(Math.abs(s.rows[i].elapsedMs-t)<Math.abs(s.rows[best].elapsedMs-t))best=i;return best;};
    svg.addEventListener('pointermove',e=>{if(s.pinned)return;s.cursor=at(e);updateWaveCursor();});
    svg.addEventListener('click',e=>{s.cursor=at(e);s.pinned=true;updateWaveCursor();});
    svg.addEventListener('wheel',e=>{if(!e.ctrlKey)return;e.preventDefault();s.cursor=at(e);waveZoom(e.deltaY<0?.5:2,s.cursor);},{passive:false});
    svg.addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight','Home','End','Escape','+','-','='].includes(e.key)){e.preventDefault();if(e.key==='Escape')s.pinned=false;else if(['+','='].includes(e.key)){waveZoom(.5);return;}else if(e.key==='-'){waveZoom(2);return;}else{s.cursor=e.key==='Home'?s.from:e.key==='End'?s.to:Math.max(s.from,Math.min(s.to,s.cursor+(e.key==='ArrowLeft'?-1:1)));s.pinned=true;}updateWaveCursor();}});
  }
  updateWaveCursor();
}
function wavePan(direction){const s=waveState,size=s.to-s.from+1;let start=s.from+direction*Math.max(1,Math.round(size/2));start=Math.max(0,Math.min(s.rows.length-size,start));waveRange(start,start+size-1);}
function updateWaveCursor(){
 const s=waveState,row=s.rows[s.cursor];if(!row)return;
 for(const [id,keys] of [['waveV',['V1','V2','V3']],['waveI',['I1','I2','I3']]]){
  const el=$(id),svg=el.querySelector('svg');if(!svg)continue;
  el.parentElement.querySelector('.wave-readout').textContent=`${s.pinned?'จุดที่เลือก':'ค่าที่ตำแหน่งเคอร์เซอร์'} · ${row.stamp} · t = ${fmt(row.elapsedMs,3)} ms · `+keys.map((k,i)=>`${id==='waveV'?['V12','V23','V31'][i]:k} = ${fmt(row[k],3)} ${id==='waveV'?'kV':'A'}`).join(' | ');
  el.parentElement.querySelector('.wave-cursor input').value=s.cursor;
  svg.querySelector('.wave-marker')?.remove();svg.querySelector('.wave-trigger')?.remove();
  const w=svg.viewBox.baseVal.width,x=72+(row.elapsedMs-s.rows[s.from].elapsedMs)/Math.max(.0001,s.rows[s.to].elapsedMs-s.rows[s.from].elapsedMs)*(w-92);
  const values=s.rows.slice(s.from,s.to+1).flatMap(r=>keys.map(k=>r[k])).filter(v=>v!==null&&Number.isFinite(v));let lo=Math.min(...values),hi=Math.max(...values),pad=(hi-lo||Math.abs(hi)*.05||1)*.1;lo-=pad;hi+=pad;
  const ns='http://www.w3.org/2000/svg',g=document.createElementNS(ns,'g');g.setAttribute('class','wave-marker');g.setAttribute('pointer-events','none');const line=document.createElementNS(ns,'line');for(const [k,v] of Object.entries({x1:x,x2:x,y1:20,y2:214,stroke:'#77818c','stroke-dasharray':'4 3'}))line.setAttribute(k,v);g.append(line);
  const triggerMs=s.trigger-s.start;if(triggerMs>=s.rows[s.from].elapsedMs&&triggerMs<=s.rows[s.to].elapsedMs){const tx=72+(triggerMs-s.rows[s.from].elapsedMs)/Math.max(.0001,s.rows[s.to].elapsedMs-s.rows[s.from].elapsedMs)*(w-92),tg=document.createElementNS(ns,'g');tg.setAttribute('class','wave-trigger');tg.setAttribute('pointer-events','none');const tl=document.createElementNS(ns,'line');for(const[k,v]of Object.entries({x1:tx,x2:tx,y1:20,y2:214,stroke:'#c43b40','stroke-dasharray':'6 3'}))tl.setAttribute(k,v);const label=document.createElementNS(ns,'text');label.setAttribute('x',Math.min(tx+4,w-70));label.setAttribute('y',30);label.setAttribute('fill','#c43b40');label.setAttribute('font-size','11');label.textContent='Trigger';tg.append(tl,label);svg.append(tg);}
  keys.forEach((key,i)=>{if(row[key]===null||!Number.isFinite(row[key]))return;const c=document.createElementNS(ns,'circle');for(const [k,v]of Object.entries({cx:x,cy:214-(row[key]-lo)/(hi-lo)*194,r:4,fill:colors[i],stroke:'white','stroke-width':1.5}))c.setAttribute(k,v);g.append(c);});svg.append(g);
 }
 renderWavePhasor();
}
function renderWavePhasor(){
 const analysis=wavePhasorData(waveState),names={V1:'V12',V2:'V23',V3:'V31',I1:'I1',I2:'I2',I3:'I3'};
 $('phasorWindow').textContent=`คำนวณจาก ${analysis.start} ถึง ${analysis.end} · ${analysis.n} จุด / 1 คาบ · อ้างอิง V12 = 0°`;
 table($('phasorRows'),analysis.channels.map(c=>[names[c.name],fmt(c.rms,3),fmt(c.fundamental,3),c.angle===null?'—':fmt(c.angle,1)+'°',c.name.startsWith('V')?'kV':'A']));
 const cx=200,cy=160,radius=118;let drawing='';
 for(const r of [59,118])drawing+=`<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#e4e9ef"/>`;
 for(const a of [0,30,60,90,120,150,180,210,240,270,300,330]){const rad=a*Math.PI/180,x=cx+radius*Math.cos(rad),y=cy-radius*Math.sin(rad);drawing+=`<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="#edf0f3"/><text x="${cx+(radius+18)*Math.cos(rad)}" y="${cy-(radius+18)*Math.sin(rad)+4}" text-anchor="middle" font-size="10" fill="#77818c">${a}°</text>`;}
 for(const group of ['V','I']){const channels=analysis.channels.filter(c=>c.name.startsWith(group)&&c.angle!==null),max=Math.max(...channels.map(c=>c.fundamental),0);channels.forEach((c,i)=>{const length=max?c.fundamental/max*radius*(group==='I'?.8:1):0,angle=c.angle*Math.PI/180,x=cx+length*Math.cos(angle),y=cy-length*Math.sin(angle),color=colors[Number(c.name.slice(1))-1];const head=8,backX=x-head*Math.cos(angle),backY=y+head*Math.sin(angle);drawing+=`<line x1="${cx}" y1="${cy}" x2="${x}" y2="${y}" stroke="${color}" stroke-width="2" ${group==='I'?'stroke-dasharray="5 3"':''}/><polygon points="${x},${y} ${backX+4*Math.sin(angle)},${backY+4*Math.cos(angle)} ${backX-4*Math.sin(angle)},${backY-4*Math.cos(angle)}" fill="${color}"/><text x="${x+8}" y="${y+(group==='I'?14:-6)}" font-size="12" fill="${color}">${names[c.name]}</text>`;});}
 if(!analysis.referenceValid)drawing+=`<rect x="40" y="140" width="320" height="40" rx="6" fill="white" opacity=".95"/><text x="200" y="164" text-anchor="middle" font-size="12" fill="#8b6b43">สัญญาณอ้างอิงไม่เพียงพอสำหรับแสดงมุมเฟส</text>`;
 $('phasorPlot').innerHTML=`<svg viewBox="0 0 400 330" width="100%" height="100%" role="img" aria-label="แผนภาพเฟสคำนวณจากรูปคลื่น">${drawing}</svg>`;
}
