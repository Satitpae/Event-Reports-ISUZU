(async()=>{
 await dashboardReady;
 const status=document.createElement('p');status.id='localReaderState';status.className='caption';status.setAttribute('role','status');document.querySelector('.heading').after(status);
 async function check(){
  try{const response=await fetch('/api/status',{cache:'no-store',signal:AbortSignal.timeout(5000)});if(!response.ok)throw Error();const state=await response.json();const at=state.checked_at?new Date(state.checked_at).toLocaleTimeString('th-TH',{timeZone:'Asia/Bangkok',hour12:false}):'—';status.textContent=state.state==='error'?'อ่านไฟล์ไม่สำเร็จ · แสดงข้อมูลชุดล่าสุดและรอลองใหม่':state.state==='reading'?'กำลังอ่านข้อมูล Access · แสดงข้อมูลชุดล่าสุด':`ระบบอ่านไฟล์อัตโนมัติ · ตรวจสอบล่าสุด ${at} น.`;status.title=state.message||'';if(state.revision&&state.revision!==revision)await refreshDashboard();}
  catch{status.textContent='ไม่สามารถติดต่อโปรแกรมอ่านไฟล์ · แสดงข้อมูลชุดล่าสุด';}
  setTimeout(check,5000);
 }
 check();
})();
