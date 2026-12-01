const {readFileSync}=require('node:fs');
const vm=require('node:vm');
const assert=require('node:assert/strict');
const elements=new Map(),panels=new Map(),cards=new Map();
function element(){return {textContent:'',style:{},dataset:{},setAttribute(k,v){this[k]=v;}};}
for(const [id,count] of [['P01',3],['P02',5],['P03',7],['P04',1]]){
  panels.set(id,element());
  const group=Array.from({length:count},()=>{const e=element(),fields=new Map();e.querySelector=k=>{if(!fields.has(k))fields.set(k,element());return fields.get(k);};return e;});
  cards.set(id,group);elements.set(id.toLowerCase()+'Pumps',{children:group});
}
const context=vm.createContext({document:{querySelector(selector){const id=selector.match(/P0[1-4]/)?.[0];return panels.get(id);},getElementById(id){if(!elements.has(id))elements.set(id,element());return elements.get(id);}}});
vm.runInContext(readFileSync(__dirname+'/p01-panel.js','utf8'),context);
context.renderStations([{id:'P01',plcOnline:true,waterOnline:true,waterLevel:0,pumps:[{state:'running'},{state:'overload'},{state:'standby'}]},
{id:'P02',plcOnline:false,waterOnline:false,waterLevel:44,lostSince:'2026-12-01 15:39:51',lostTimeSource:'event',pumps:[{state:'overload'}]}]);
assert.deepEqual(cards.get('P01').map(c=>c.dataset.state),['running','overload','standby']);
assert.equal(elements.get('p01Level').textContent,'0.00');
assert.equal(elements.get('p01Fill').style.height,'0%');
assert.ok(cards.get('P02').every(c=>c.dataset.state==='offline'));
assert.equal(elements.get('p02Level').textContent,'N/A');
assert.equal(panels.get('P02').dataset.water,'unavailable');
assert.match(elements.get('p02Plc').textContent,/ตั้งแต่ .*01\/12\/2026.*15:39:51/);
context.renderStations([{id:'P03',plcOnline:true,waterOnline:true,waterLevel:101,pumps:Array.from({length:7},()=>({state:'standby'}))}]);
assert.equal(cards.get('P03').length,7);
assert.equal(elements.get('p03Level').textContent,'N/A');
context.renderStations([]);
assert.ok([...cards.values()].flat().every(c=>c.dataset.state==='offline'));
assert.match(elements.get('p04Plc').textContent,/ขาดการสื่อสาร/);
console.log('PASS: four stations, 16 pumps, overload, disconnect override, water validity, and zero level');
