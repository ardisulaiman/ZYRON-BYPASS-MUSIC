import { parseAssetInput } from './input.js';
const $ = id => document.getElementById(id);
let items = [], busy = false, cancelled = false;
const message = s => { $('progress').textContent = s; };
function lock(v) {
  busy = v;
  for (const id of ['fetchBtn','extractBtn','clearBtn','zipBtn','wrapBtn','publishBtn']) $(id).disabled = v;
  if (!v) update();
}
function update() {
  const good = items.filter(x=>x.data);
  $('summary').textContent = items.length ? good.length+' berhasil dari '+items.length+' aset.' : 'Belum ada aset.';
  $('zipBtn').disabled = busy || !good.length;
  $('wrapBtn').disabled = busy || !good.some(x=>x.selected);
  $('publishBtn').disabled = busy || !good.some(x=>x.selected);
}
function save(blob, name) {
  const u = URL.createObjectURL(blob), a = document.createElement('a');
  a.href=u; a.download=name; document.body.append(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(u),30000);
}
function blobFrom64(s) {
  const raw=atob(s), bytes=new Uint8Array(raw.length);
  for(let i=0;i<raw.length;i++) bytes[i]=raw.charCodeAt(i);
  return new Blob([bytes]);
}
async function api(path, data, binary=false) {
  const r = await fetch('/api/'+path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
  if(!r.ok) { let j; try{j=await r.json()}catch{} throw new Error(j?.error || 'HTTP '+r.status); }
  return binary ? r.blob() : r.json();
}
function render() {
  const list=$('list'); list.replaceChildren(); list.className=items.length?'':'empty';
  if(!items.length) list.textContent='Hasil unduhan akan muncul di sini.';
  for(const item of items) {
    const row=document.createElement('div'); row.className='item';
    if(item.data) {
      const check=document.createElement('input'); check.type='checkbox'; check.checked=item.selected; check.disabled=busy;
      check.setAttribute('aria-label','Pilih '+item.filename);
      check.onchange=()=>{item.selected=check.checked;update()}; row.append(check);
    }
    const detail=document.createElement('div'); detail.className='details';
    const title=document.createElement('b'); title.textContent=item.filename || item.id;
    const status=document.createElement('small'); status.className=item.error?'bad':item.data?'ok':'';
    status.textContent=item.error || item.status || 'Siap diunduh';
    detail.append(title,status);row.append(detail);
    if(item.data) {
      const btn=document.createElement('button');btn.className='secondary';btn.textContent='Unduh';
      btn.onclick=()=>save(blobFrom64(item.data),item.filename);row.append(btn);
    }
    if(item.operation) {
      const btn=document.createElement('button');btn.className='secondary';btn.textContent='Cek ulang';btn.disabled=busy;
      btn.onclick=async()=>{lock(true);try{await poll(item)}catch(e){item.status=e.message}finally{lock(false);render()}};row.append(btn);
    }
    list.append(row);
  }
  update();
}
$('fetchBtn').onclick=async()=>{
  let ids;try{ids=parseAssetInput($('ids').value)}catch(e){message(e.message);return}
  if($('privateKey').checked && !$('key').value.trim()){message('Isi API key untuk unduhan privat.');return}
  cancelled=false;$('cancelBtn').disabled=false;
  items=ids.map(id=>({id,status:'Menunggu'}));lock(true);render();
  let total=0;
  try {
    for(let i=0;i<ids.length;i++) {
      if(cancelled) break;
      const item=items[i];message('Mengambil '+(i+1)+' / '+ids.length);
      try {
          const {results:[r]}=await api('download',{ids:ids[i],key:$('privateKey').checked ? $('key').value.trim() : ''});
        if(!r.ok) throw new Error(r.error);
        const size=r.data.length*0.75;
        if(total+size>200*1024*1024) throw new Error('Batas total 200 MB tercapai.');
        total+=size;Object.assign(item,{filename:r.filename,data:r.data,selected:true,status:'Siap'});
      }catch(e){item.error=e.message}
      if(i<5 || i%10===0 || i===ids.length-1) render();
    }
    message(cancelled?'Pemrosesan dihentikan.':'Pemrosesan selesai.');
  }finally{$('cancelBtn').disabled=true;lock(false);render()}
};
$('extractBtn').onclick=()=>{
  try {const ids=parseAssetInput($('ids').value);$('ids').value=ids.join('\n');message(ids.length+' ID unik berhasil diekstrak.');}
  catch(e){message(e.message)}
};
$('cancelBtn').onclick=()=>{cancelled=true;message('Menghentikan setelah permintaan saat ini selesai…')};
$('clearBtn').onclick=()=>{items=[];$('ids').value='';message('');render()};
$('zipBtn').onclick=async()=>{
  lock(true);message('Membuat ZIP…');
  try {
    const blob=await api('zip',{entries:items.filter(x=>x.data).map(x=>({name:x.filename,data:x.data}))},true);
    save(blob,'zyron-assets.zip');message('ZIP siap diunduh.');
  }catch(e){message(e.message)}finally{lock(false)}
};
$('wrapBtn').onclick=()=>{
  const chosen=items.filter(x=>x.data && x.selected);
  if(!chosen.length)return;
  const children=chosen.map((x,i)=>`<Item class="Folder" referent="F${i}"><Properties><string name="Name">Asset_${x.id}</string></Properties><Item class="StringValue" referent="V${i}"><Properties><string name="Name">RawAssetBase64</string><string name="Value">${x.data}</string></Properties></Item></Item>`).join('');
  const xml='<?xml version="1.0" encoding="utf-8"?><roblox version="4"><External>null</External><External>nil</External>'+children+'</roblox>';
  save(new Blob([xml],{type:'model/x-rbxmx'}),'zyron-asset-data.rbxmx');
  message('RBXMX berisi data aset terpilih telah dibuat.');
};
const sleep = ms=>new Promise(r=>setTimeout(r,ms));
async function poll(item) {
  for(let i=0;i<12;i++) {
    const result=await api('operation',{path:item.operation,key:$('key').value.trim()});
    if(result.done) {
      item.operation=null;
      if(result.error) {item.status='Gagal: '+(result.error.message||JSON.stringify(result.error));return}
      const id=result.response?.assetId || result.response?.path?.split('/').pop();
      item.status=id?'Published · rbxassetid://'+id:'Selesai, periksa hasil di Roblox';return;
    }
    item.status='Diproses Roblox · '+item.operation;
    render();await sleep(2500);
  }
  item.status='Masih diproses · '+item.operation;
}
$('publishBtn').onclick=async()=>{
  if(!$('consent').checked) {message('Centang konfirmasi izin terlebih dahulu.');return}
  if(!$('key').value.trim() || !/^[1-9]\d{0,18}$/.test($('creatorId').value.trim())) {message('Isi API key dan Creator ID yang valid.');return}
  const selected=items.filter(x=>x.data && x.selected && !x.submitted);
  if(!selected.length){message('Tidak ada file baru untuk dipublish.');return}
  lock(true);
  try {
    for(let i=0;i<selected.length;i++) {
      const item=selected[i];message('Publish '+(i+1)+' / '+selected.length);
      // A failed request may have reached Roblox. Prevent accidental duplicate submissions.
      item.submitted=true;item.selected=false;
      try {
        const result=await api('publish',{confirm:true,key:$('key').value.trim(),creatorType:$('creatorType').value,
          creatorId:$('creatorId').value.trim(),assetType:$('assetType').value,
          name:($('prefix').value.trim()||'Asset')+' '+item.id,description:$('desc').value,filename:item.filename,data:item.data});
        if(result.path && /^operations\/[\w-]+$/.test(result.path)) {
          item.operation=result.path;await poll(item);
        } else item.status=result.assetId?'Published · rbxassetid://'+result.assetId:'Permintaan diterima. Periksa Roblox.';
      }catch(e){item.status='Periksa Roblox sebelum mencoba lagi: '+e.message}
      render();
    }
    message('Proses publish selesai. Periksa status setiap aset.');
  }finally{lock(false);render()}
};
render();
