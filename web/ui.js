const $ = id => document.getElementById(id);
if(new URLSearchParams(location.search).get("desktop")==="1") {
  document.body.classList.add("desktop");
  $("stop").closest(".panel").style.display="none";
  $("winmin").onclick=()=>window.pywebview?.api.minimize();
  $("winmax").onclick=()=>window.pywebview?.api.maximize();
  $("winclose").onclick=async()=>{ if(!activeJobs || await approve("Pekerjaan masih berjalan. Tutup aplikasi?")) window.pywebview?.api.close(); };
}
let token = new URLSearchParams(location.hash.slice(1)).get("token") || sessionStorage.getItem("zyron-token");
if (token) { sessionStorage.setItem("zyron-token",token); history.replaceState(null,"",location.pathname); }
let library = [], queue = [], activeJobs = 0, noticeTimer;
let currentView="dashboard", libraryLimit=100, permissionLimit=100, progressFrame=0, queueFrame=0;
const genres=["BKB INDO","BKB ENGLISH","RNB","Pop","Hip Hop","EDM","Dangdut","Other"];
const selectedAssets=new Set();
function genreOptions(select,all=false) {
  if(all) select.append(new Option("Semua genre",""));
  genres.forEach(g=>select.append(new Option(g,g)));
}
document.querySelectorAll(".genre-filter").forEach(s=>genreOptions(s,true));
function genreSelect(value,change) {
  const s=el("select","genre-select"); genreOptions(s); s.value=genres.includes(value)?value:"Other";
  s.onchange=()=>change(s.value); return s;
}
function notify(s) { $("notice").textContent=s; $("notice").classList.remove("hidden"); clearTimeout(noticeTimer); noticeTimer=setTimeout(()=>$("notice").classList.add("hidden"),6000); }
function approve(message) {
  return new Promise(resolve=>{
    const d=$("confirmdialog"); $("confirmtext").textContent=message;
    const finish=value=>{d.close();resolve(value);};
    $("confirmyes").onclick=()=>finish(true); $("confirmno").onclick=()=>finish(false);
    d.oncancel=e=>{e.preventDefault();finish(false);}; d.showModal();
  });
}
let runEntries=new Map();
let runNodes=new Map();
function renderProgress() {
  if(progressFrame) return;
  progressFrame=requestAnimationFrame(()=>{progressFrame=0; drawProgress();});
}
function drawProgress() {
  const list=$("runlist");
  let finished=0;
  for(const a of runEntries.values()) {
    if(a.done) finished++;
    let node=runNodes.get(a);
    if(!node) {
      const row=el("div","row"), grow=el("div","grow"), status=el("small");
      const bar=el("div","mini-progress"), fill=el("i");
      bar.append(fill); grow.append(el("strong","",a.title),status,bar); row.append(grow); list.append(row);
      node={status,fill}; runNodes.set(a,node);
    }
    if(node.status.textContent!==a.phase) node.status.textContent=a.phase;
    node.status.className=a.error?"run-error":a.done?"run-ok":"";
    const width=(a.step||0)+"%";
    if(node.fill.style.width!==width) node.fill.style.width=width;
  }
  $("runbar").max=Math.max(1,runEntries.size); $("runbar").value=finished;
  $("runstate").textContent=finished+" / "+runEntries.size+" selesai";
}
function updateProgress(a) {
  const row=runEntries.get(a.source); if(!row) return;
  if(a.phase) {
    row.phase=a.phase;
    const pct=a.phase.match(/^Mengunggah (\d+)%/);
    row.step=pct?65+Number(pct[1])*.25:a.phase.startsWith("Mengunduh")?20:a.phase==="Mengonversi"?45:
      a.phase==="Mengunggah ke Roblox"?65:a.phase==="Menunggu Roblox"?95:10;
  } else {
    row.done=true; row.step=100; row.error=a.error;
    row.phase=a.error?"Gagal: "+a.error:"Tersimpan · "+a.id+" · "+a.status;
    const item=queue.find(x=>x.source===a.source);
    if(item) { item.done=!!a.id; item.status=row.phase; }
    if(!queueFrame) queueFrame=requestAnimationFrame(()=>{queueFrame=0;renderQueue();});
  }
  renderProgress();
}
async function api(path, data, raw, filename) {
  const headers = {"X-Zyron-Token":token || ""};
  if (filename) headers["X-File-Name"]=filename;
  if (data !== undefined && !raw) headers["Content-Type"]="application/json";
  const r=await fetch(path,{method:data===undefined?"GET":"POST",headers,body:data===undefined?undefined:raw?data:JSON.stringify(data)});
  const result=await r.json();
  if (!r.ok) throw Error(result.error || "Permintaan gagal");
  return result;
}
function go(view) {
  currentView=view;
  document.querySelectorAll(".view").forEach(x=>x.classList.toggle("hidden",x.id!==view));
  document.querySelectorAll(".nav").forEach(x=>x.classList.toggle("active",x.dataset.view===view));
  $("crumb").textContent=view[0].toUpperCase()+view.slice(1);
  if(view==="library" || view==="permissions" || view==="dashboard") renderLibrary();
}
document.querySelectorAll("[data-view],[data-go]").forEach(x=>x.onclick=()=>go(x.dataset.view||x.dataset.go));
function el(tag,cls,txt) { const e=document.createElement(tag); if(cls)e.className=cls; if(txt!==undefined)e.textContent=txt; return e; }
function empty(parent,msg) { parent.append(el("div","empty",msg)); }
function button(label,fn) { const b=el("button","ghost",label); b.onclick=fn; return b; }
async function copy(s) { try { await navigator.clipboard.writeText(s); notify("Disalin ke clipboard"); } catch(e) { notify("Clipboard tidak tersedia."); } }
function format(a) { return (a.display_title||a.title)+" - "+a.id; }
function assetRow(a,mode) {
  const row=el("div","row"), grow=el("div","grow");
  const title=el("strong","",a.display_title||a.title); title.title=a.original_title||a.title;
  grow.append(title,el("small","",a.id+" · "+(a.status||"Unknown")));
  row.append(grow);
  if(mode==="select") {
    const check=el("input"); check.type="checkbox"; check.value=a.id; check.checked=selectedAssets.has(a.id);
    check.onchange=()=>check.checked?selectedAssets.add(a.id):selectedAssets.delete(a.id); row.prepend(check);
    row.append(el("span","tag",a.genre||"Other"));
  }
  else if(mode==="library") {
    row.append(genreSelect(a.genre,async genre=>{
      try { await api("/api/genre",{id:a.id,genre}); await refresh(); } catch(e) { notify(e.message); }
    }),button("Salin",()=>copy(format(a))),button("Akses",()=>{
      selectedAssets.add(a.id); $("permgenre").value=""; go("permissions");
    }));
  }
  return row;
}
function renderLibrary() {
  $("total").textContent=library.length;
  $("access").textContent=library.reduce((n,a)=>n+(a.permissions||[]).length,0);
  $("queued").textContent=activeJobs;
  const recent=$("recent"), list=$("librarylist"), sel=$("selectlist");
  if(currentView==="dashboard") {
    recent.replaceChildren();
    if(!library.length) empty(recent,"Belum ada audio tersimpan. Mulai dari Upload audio.");
    else library.slice(0,5).forEach(a=>recent.append(assetRow(a,"recent")));
  }
  if(currentView==="library") {
    list.replaceChildren();
    const q=$("search").value.toLowerCase();
    const filtered=library.filter(a=>(a.title+" "+a.id+" "+(a.original_title||"")).toLowerCase().includes(q) &&
      (!$("librarygenre").value || a.genre===$("librarygenre").value));
    if(!filtered.length) empty(list,"Tidak ada aset yang cocok.");
    filtered.slice(0,libraryLimit).forEach(a=>list.append(assetRow(a,"library")));
    if(filtered.length>libraryLimit) list.append(button("Tampilkan lagi",()=>{libraryLimit+=100;renderLibrary();}));
  }
  if(currentView==="permissions") {
    sel.replaceChildren();
    const available=library.filter(a=>!$("permgenre").value || a.genre===$("permgenre").value);
    if(!available.length) empty(sel,"Tidak ada aset untuk genre ini.");
    available.slice(0,permissionLimit).forEach(a=>sel.append(assetRow(a,"select")));
    if(available.length>permissionLimit) sel.append(button("Tampilkan lagi",()=>{permissionLimit+=100;renderLibrary();}));
  }
}
async function refresh() { library=await api("/api/library"); renderLibrary(); }
function renderQueue() {
  const root=$("queue"); root.replaceChildren();
  if(!queue.length) { empty(root,"Antrean kosong."); return; }
  queue.forEach((a,i)=>{
    const row=el("div","row"), grow=el("div","grow"), input=el("input");
    input.value=a.title; input.maxLength=50; input.setAttribute("aria-label","Judul audio");
    input.oninput=()=>a.title=input.value;
    grow.append(input,el("small","",a.status||"Siap"));
    input.disabled=!!a.done;
    row.append(grow,genreSelect(a.genre,g=>a.genre=g),button("Hapus",()=>{queue.splice(i,1);renderQueue();})); root.append(row);
  });
}
async function poll(id,onItem) {
  activeJobs++; renderLibrary();
  try {
    let seen=0;
    while(true) {
      const s=await api("/api/jobs/"+id);
      s.items.slice(seen).forEach(onItem); seen=s.items.length;
      Object.values(s.stages||{}).forEach(onItem);
      if(s.state!=="running") { if(s.state==="error") throw Error(s.message); break; }
      await new Promise(r=>setTimeout(r,1100));
    }
  } finally { activeJobs--; await refresh(); }
}
$("detect").onclick=async()=>{
  const urls=$("urls").value.split(/\r?\n/).map(s=>s.trim()).filter(Boolean);
  if(!urls.length) return notify("Masukkan link YouTube atau TikTok.");
  $("detect").disabled=true;
  $("detecterrors").replaceChildren();
  let failures=0;
  try {
    const {job}=await api("/api/detect",{urls,browser:$("uselogin").checked?$("browser").value:null});
    await poll(job,a=>{
      if(a.error) {
        failures++;
        $("detecterrors").append(el("p","run-error",a.source+" · "+a.error));
        return;
      }
      if(!queue.some(x=>x.source===a.source)) queue.push({...a,status:"Siap"});
      renderQueue();
    });
    notify(failures?"Deteksi selesai. "+failures+" link gagal, lihat pesan di bawah sumber.":"Deteksi selesai.");
  } catch(e) { notify(e.message); } finally { $("detect").disabled=false; }
};
$("files").onchange=async e=>{
  try {
    for(const f of e.target.files) {
      const {source}=await api("/api/file",f,true,"file."+f.name.split(".").pop().toLowerCase());
      const original_title=f.name.replace(/\.[^.]+$/,"");
      const {genre,title}=await api("/api/classify",{title:original_title});
      queue.push({source,title,original_title,genre,status:"File lokal"});
    }
    renderQueue();
  } catch(err) { notify(err.message); } finally { e.target.value=""; }
};
$("showkey").onclick=()=>{ $("key").type=$("key").type==="password"?"text":"password"; };
$("uploadgo").onclick=async()=>{
  const pending=queue.filter(x=>!x.done);
  if(!pending.length || !$("key").value.trim() || !/^\d+$/.test($("creator").value.trim()) || !$("rights").checked)
    return notify("Isi antrean, Creator ID, API key, dan konfirmasi hak audio.");
  if(!await approve("Upload "+pending.length+" audio ke Roblox?")) return;
  $("uploadgo").disabled=true;
  runEntries=new Map(pending.map(a=>[a.source,{title:a.title,phase:"Menunggu antrean",step:0}]));
  runNodes.clear(); $("runlist").replaceChildren();
  $("runprogress").classList.remove("hidden"); renderProgress();
  try {
    const {job}=await api("/api/upload",{key:$("key").value,creator:$("creator").value,kind:$("kind").value,
      speed:$("speed").value,volume:$("volume").value,duration:$("duration").value,items:pending,
      browser:$("uselogin").checked?$("browser").value:null});
    await poll(job,updateProgress);
    notify("Batch selesai. Periksa hasil setiap item di panel progres.");
  } catch(e) { notify(e.message); } finally { $("uploadgo").disabled=false; }
};
$("search").oninput=renderLibrary;
$("librarygenre").onchange=renderLibrary;
$("permgenre").onchange=renderLibrary;
$("selectgenre").onclick=()=>{
  const g=$("permgenre").value;
  library.filter(a=>!g||a.genre===g).forEach(a=>selectedAssets.add(a.id)); renderLibrary();
};
$("clearselect").onclick=()=>{selectedAssets.clear();renderLibrary();};
$("copyall").onclick=()=>copy(library.map(format).join("\n"));
$("grantgo").onclick=async()=>{
  const ids=[...selectedAssets];
  if(!ids.length || !$("target").value.trim() || !$("permkey").value.trim()) return notify("Pilih aset, target, dan API key.");
  if(!await approve("Berikan izin Use untuk "+ids.length+" aset?")) return;
  $("grantgo").disabled=true;
  try {
    const {job}=await api("/api/grant",{ids,key:$("permkey").value,kind:$("targetkind").value,target:$("target").value});
    await poll(job,a=>notify(a.id+" · "+(a.error||a.status)));
  } catch(e) { notify(e.message); } finally { $("grantgo").disabled=false; }
};
$("importgo").onclick=async()=>{
  const rows=$("importtext").value.split(/\r?\n/).map(s=>{const m=s.match(/^(.+)\s+-\s+(\d+)\s*$/);return m?{title:m[1],id:m[2]}:null;}).filter(Boolean);
  if(!rows.length) return notify("Format: Judul - Asset ID");
  try { await api("/api/import",{rows}); await refresh(); notify("Impor selesai."); } catch(e) { notify(e.message); }
};
const heights=[18,30,46,25,62,88,48,112,76,124,90,57,104,68,42,80,52,27,40,19];
$("stop").onclick=async()=>{
  if(activeJobs) return notify("Tunggu pekerjaan selesai.");
  if(!await approve("Tutup server ZYRON?")) return;
  try { await api("/api/stop",{}); notify("Server ditutup. Buka ZYRON Web.exe untuk memulai lagi."); }
  catch(e) { notify(e.message); }
};
heights.forEach(h=>{const b=el("i");b.style.height=h+"px";$("wave").append(b);});
renderQueue(); refresh().catch(e=>notify(e.message+" · Buka melalui ZYRON Web."));

