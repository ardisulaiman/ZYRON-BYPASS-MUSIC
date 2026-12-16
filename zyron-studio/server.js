import http from 'node:http';
import { readFile } from 'node:fs/promises';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { fetchAsset, publishAsset, getOperation, makeZip, parseIds } from './services.js';

const root = path.dirname(fileURLToPath(import.meta.url));
const port = Number(process.env.PORT || 3766);
const files = new Map([['/', ['index.html','text/html; charset=utf-8']], ['/ui.js',['ui.js','text/javascript; charset=utf-8']], ['/input.js',['input.js','text/javascript; charset=utf-8']], ['/style.css',['style.css','text/css; charset=utf-8']]]);
const send = (res, code, data, type = 'application/json; charset=utf-8', extra = {}) => {
  res.writeHead(code, {'Content-Type': type, 'Cache-Control':'no-store', 'X-Content-Type-Options':'nosniff', ...extra});
  res.end(Buffer.isBuffer(data) ? data : type.startsWith('application/json') ? JSON.stringify(data) : data);
};
async function body(req, limit = 30 * 1024 * 1024) {
  let size = 0; const chunks = [];
  for await (const chunk of req) {
    size += chunk.length;
    if (size > limit) throw new Error('Permintaan terlalu besar.');
    chunks.push(chunk);
  }
  return JSON.parse(Buffer.concat(chunks).toString() || '{}');
}
const server = http.createServer(async (req,res) => {
  try {
    // Only accept the local UI. Never expose the API key proxy to other sites.
    const host = req.headers.host || '';
    if (!['127.0.0.1:'+port, 'localhost:'+port].includes(host)) return send(res,403,{error:'Host tidak diizinkan.'});
    const origin = req.headers.origin;
    if (origin && !['http://127.0.0.1:'+port,'http://localhost:'+port].includes(origin)) return send(res,403,{error:'Origin tidak diizinkan.'});
    const url = new URL(req.url, 'http://'+host);
    if (req.method === 'GET' && files.has(url.pathname)) {
      const [file,type] = files.get(url.pathname);
      return send(res,200,await readFile(path.join(root,file)),type,{'Content-Security-Policy':"default-src 'self'; script-src 'self'; style-src 'self'; connect-src 'self'; img-src 'self' data:; frame-ancestors 'none'"});
    }
    if (req.method !== 'POST' || !req.headers['content-type']?.startsWith('application/json')) return send(res,404,{error:'Tidak ditemukan.'});
    const data = await body(req, url.pathname === '/api/zip' ? 280 * 1024 * 1024 : 30 * 1024 * 1024);
    if (url.pathname === '/api/download') {
      const ids = parseIds(data.ids);
      const results = [];
      for (const id of ids) {
        try { const asset = await fetchAsset(id, data.key); results.push({id, ok:true, filename:asset.filename, data:asset.bytes.toString('base64')}); }
        catch (e) { results.push({id,ok:false,error:e.message}); }
      }
      return send(res,200,{results});
    }
    if (url.pathname === '/api/zip') {
      const entries = data.entries;
      if (!Array.isArray(entries) || entries.length > 50) throw new Error('Maksimal 50 file.');
      const zip = makeZip(entries.map(e => ({name:String(e.name), bytes:Buffer.from(String(e.data),'base64')})));
      return send(res,200,zip,'application/zip',{'Content-Disposition':'attachment; filename="assets.zip"'});
    }
    if (url.pathname === '/api/publish') {
      if (data.confirm !== true) throw new Error('Konfirmasi izin diperlukan.');
      const result = await publishAsset(data);
      return send(res,200,result);
    }
    if (url.pathname === '/api/operation') return send(res,200,await getOperation(data.path,data.key));
    return send(res,404,{error:'Tidak ditemukan.'});
  } catch (e) { send(res,400,{error:e.message || 'Terjadi kesalahan.'}); }
});
server.listen(port,'127.0.0.1',()=>console.log('ZYRON Studio: http://127.0.0.1:'+port));
