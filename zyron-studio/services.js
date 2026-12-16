const MAX = 20 * 1024 * 1024;
export function parseIds(input) {
  const raw = Array.isArray(input) ? input.map(String).join('\n') : String(input || '');
  const tokens = raw.split(/[\s,;]+/).filter(Boolean);
  const ids = [];
  for (const token of tokens) {
    const match = token.match(/^(?:rbxassetid:\/\/|https?:\/\/(?:www\.)?roblox\.com\/(?:library|catalog|asset)\/)?(\d+)(?:\/[\w%-]*)?$/i)
      || token.match(/^https?:\/\/www\.roblox\.com\/asset\/\?id=(\d+)$/i);
    if (!match || !/^[1-9]\d{0,18}$/.test(match[1])) throw new Error('ID tidak valid: '+token.slice(0,50));
    if (!ids.includes(match[1])) ids.push(match[1]);
  }
  if (!ids.length || ids.length > 50) throw new Error('Masukkan 1–50 ID unik.');
  return ids;
}
function allowedUrl(value) {
  const u = new URL(value);
  const h = u.hostname.toLowerCase();
  if (u.protocol !== 'https:' || u.username || u.password || (u.port && u.port !== '443') ||
      !(['roblox.com','rbxcdn.com'].some(d => h === d || h.endsWith('.'+d)))) throw new Error('Lokasi unduhan tidak diizinkan.');
  return u;
}
async function limitedBytes(r) {
  if (Number(r.headers.get('content-length')) > MAX) throw new Error('File melebihi 20 MB.');
  const reader = r.body.getReader(); const chunks = []; let size = 0;
  try {
    while (true) {
      const {done,value} = await reader.read(); if (done) break;
      size += value.length; if (size > MAX) throw new Error('File melebihi 20 MB.');
      chunks.push(Buffer.from(value));
    }
  } finally { await reader.cancel().catch(()=>{}); }
  return Buffer.concat(chunks);
}
async function safeFetch(url, headers = {}) {
  let u = allowedUrl(url);
  for (let i=0; i<5; i++) {
    let r;
    try { r = await fetch(u, {headers: u.hostname === 'apis.roblox.com' ? headers : {}, redirect:'manual', signal:AbortSignal.timeout(30000)}); }
    catch (e) {
      if (['EACCES','EPERM'].includes(e.cause?.code)) throw new Error('Koneksi server lokal diblokir. Jalankan start.cmd di terminal Windows.');
      throw new Error('Koneksi ke Roblox gagal. Periksa internet atau proxy. '+(e.cause?.code || e.name));
    }
    if ([301,302,303,307,308].includes(r.status)) {
      const loc = r.headers.get('location'); await r.body?.cancel();
      if (!loc) throw new Error('Redirect tanpa lokasi.');
      u = allowedUrl(new URL(loc,u).href); continue;
    }
    if (!r.ok) { await r.body?.cancel(); throw new Error('Roblox HTTP '+r.status+' (cek izin atau batas akses).'); }
    return r;
  }
  throw new Error('Terlalu banyak redirect.');
}
export function identify(b, contentType='') {
  const s = b.subarray(0,100).toString('utf8').trimStart();
  if (s.startsWith('<roblox!')) return ['rbxm','model/x-rbxm'];
  if (s.startsWith('<roblox') || (s.startsWith('<?xml') && s.includes('roblox'))) return ['rbxmx','model/x-rbxm'];
  if (b.subarray(0,8).equals(Buffer.from([137,80,78,71,13,10,26,10]))) return ['png','image/png'];
  if (b[0] === 255 && b[1] === 216) return ['jpeg','image/jpeg'];
  if (s.startsWith('OggS')) return ['ogg','audio/ogg'];
  if (s.startsWith('RIFF') && b.subarray(8,12).toString() === 'WAVE') return ['wav','audio/wav'];
  if (s.startsWith('fLaC')) return ['flac','audio/flac'];
  if (s.startsWith('ID3') || (b[0] === 255 && (b[1] & 224) === 224)) return ['mp3','audio/mpeg'];
  if (s.startsWith('version https://')) return ['mesh','model/x-file-mesh-data'];
  if (contentType.includes('image/png')) return ['png','image/png'];
  if (contentType.includes('audio/mpeg')) return ['mp3','audio/mpeg'];
  return ['bin','application/octet-stream'];
}
export async function fetchAsset(id, key='') {
  if (parseIds(id).length !== 1) throw new Error('ID tidak valid.');
  const endpoint = key ? 'https://apis.roblox.com/asset-delivery-api/v1/assetId/'+id
    : 'https://assetdelivery.roblox.com/v2/assetId/'+id;
  const r = await safeFetch(endpoint, key ? {'x-api-key':String(key)} : {});
  const ct = r.headers.get('content-type') || '';
  let bytes, type = ct;
  if (ct.includes('json')) {
    const raw = await limitedBytes(r); let j;
    try { j = JSON.parse(raw.toString()); } catch { throw new Error('Respons Roblox tidak valid.'); }
    if (j.errors?.length) throw new Error('Roblox: '+(j.errors[0].message || 'Akses ditolak')+' (kode '+j.errors[0].code+').');
    const loc = j.locations?.[0]?.location || j.location || j.assetLocation;
    if (!loc) throw new Error('Roblox tidak menyediakan lokasi file untuk ID ini.');
    const file = await safeFetch(loc);
    type = file.headers.get('content-type') || '';
    bytes = await limitedBytes(file);
  } else bytes = await limitedBytes(r);
  if (!bytes.length || type.includes('text/html')) throw new Error('Respons bukan file aset.');
  const [ext,mime] = identify(bytes,type);
  return {bytes, filename:id+'.'+ext, mime};
}
async function robloxJson(r) {
  const t = await r.text(); let j;
  try { j=JSON.parse(t); } catch { throw new Error('Roblox mengembalikan respons non-JSON ('+r.status+').'); }
  if (!r.ok) throw new Error(j.message || j.error?.message || 'Roblox HTTP '+r.status);
  return j;
}
export async function publishAsset(d) {
  const key = String(d.key || '').trim(), creatorId = String(d.creatorId || '').trim();
  if (!key || !/^[1-9]\d{0,18}$/.test(creatorId)) throw new Error('API key dan Creator ID wajib diisi.');
  if (!['User','Group'].includes(d.creatorType)) throw new Error('Tipe creator tidak valid.');
  const formats = {
    Audio:{mp3:'audio/mpeg',ogg:'audio/ogg',wav:'audio/wav',flac:'audio/flac'},
    Image:{png:'image/png',jpeg:'image/jpeg',jpg:'image/jpeg',bmp:'image/bmp',tga:'image/tga'},
    Decal:{png:'image/png',jpeg:'image/jpeg',jpg:'image/jpeg',bmp:'image/bmp',tga:'image/tga'},
    Animation:{rbxm:'model/x-rbxm',rbxmx:'model/x-rbxm'},
    Model:{rbxm:'model/x-rbxm',rbxmx:'model/x-rbxm',fbx:'model/fbx',glb:'model/gltf-binary',gltf:'model/gltf+json'}
  };
  const filename = String(d.filename || '').split(/[\\/]/).pop();
  const ext = filename.split('.').pop().toLowerCase();
  const mime = formats[d.assetType]?.[ext];
  if (!mime) throw new Error('Format file tidak cocok dengan tipe aset. File .bin perlu dikenali dan diberi ekstensi yang benar.');
  const bytes = Buffer.from(String(d.data || ''),'base64');
  if (!bytes.length || bytes.length > MAX) throw new Error('File harus berukuran 1 byte–20 MB.');
  const name = String(d.name || '').trim();
  if (!name || name.length > 50) throw new Error('Nama harus 1–50 karakter.');
  const request = {assetType:d.assetType,displayName:name,description:String(d.description || '').slice(0,1000),
    creationContext:{creator:{[d.creatorType === 'User' ? 'userId' : 'groupId']:creatorId}}};
  const form = new FormData();
  form.append('request',JSON.stringify(request));
  form.append('fileContent',new Blob([bytes],{type:mime}),filename);
  const r = await fetch('https://apis.roblox.com/assets/v1/assets',{method:'POST',headers:{'x-api-key':key},body:form,redirect:'error',signal:AbortSignal.timeout(90000)});
  return robloxJson(r);
}
export async function getOperation(op,key) {
  if (!key || !/^operations\/[a-zA-Z0-9_-]+$/.test(String(op))) throw new Error('Operation path atau API key tidak valid.');
  return robloxJson(await fetch('https://apis.roblox.com/assets/v1/'+op,{headers:{'x-api-key':String(key)},redirect:'error',signal:AbortSignal.timeout(30000)}));
}
const table = Uint32Array.from({length:256},(_,n)=>{let c=n;for(let k=0;k<8;k++)c=(c&1)?0xedb88320^(c>>>1):c>>>1;return c>>>0;});
function crc(b) {let c=0xffffffff;for(const v of b)c=table[(c^v)&255]^(c>>>8);return (c^0xffffffff)>>>0;}
export function makeZip(entries) {
  const local=[], central=[]; let offset=0, total=0;
  for (const entry of entries) {
    const name=Buffer.from(String(entry.name).replace(/[^a-zA-Z0-9._-]/g,'_').slice(0,150) || 'asset.bin');
    const b=entry.bytes; total+=b.length;
    if(total>200*1024*1024) throw new Error('ZIP terlalu besar (maksimum 200 MB).');
    const checksum=crc(b), h=Buffer.alloc(30), c=Buffer.alloc(46);
    h.writeUInt32LE(0x04034b50,0);h.writeUInt16LE(20,4);h.writeUInt16LE(0x21,12);
    h.writeUInt32LE(checksum,14);h.writeUInt32LE(b.length,18);h.writeUInt32LE(b.length,22);h.writeUInt16LE(name.length,26);
    c.writeUInt32LE(0x02014b50,0);c.writeUInt16LE(20,4);c.writeUInt16LE(20,6);c.writeUInt16LE(0x21,14);
    c.writeUInt32LE(checksum,16);c.writeUInt32LE(b.length,20);c.writeUInt32LE(b.length,24);c.writeUInt16LE(name.length,28);c.writeUInt32LE(offset,42);
    local.push(h,name,b);central.push(c,name);offset+=h.length+name.length+b.length;
  }
  const dir=Buffer.concat(central), end=Buffer.alloc(22);
  end.writeUInt32LE(0x06054b50,0);end.writeUInt16LE(entries.length,8);end.writeUInt16LE(entries.length,10);
  end.writeUInt32LE(dir.length,12);end.writeUInt32LE(offset,16);
  return Buffer.concat([...local,dir,end]);
}
