import test from 'node:test';
import assert from 'node:assert/strict';
import { parseIds, identify, makeZip, fetchAsset, publishAsset, getOperation } from './services.js';

test('parses IDs, URLs and removes duplicates',()=>{
  assert.deepEqual(parseIds('123, rbxassetid://456\nhttps://www.roblox.com/library/123/Name'),['123','456']);
  assert.throws(()=>parseIds('abc'));
  assert.throws(()=>parseIds('0'));
});
test('recognizes common formats',()=>{
  assert.equal(identify(Buffer.from('<roblox!binary'))[0],'rbxm');
  assert.equal(identify(Buffer.from('OggS123'))[0],'ogg');
  assert.equal(identify(Buffer.from('unknown'))[0],'bin');
});
test('creates valid ZIP headers and sanitizes names',()=>{
  const b=makeZip([{name:'../test.txt',bytes:Buffer.from('abc')}]);
  assert.equal(b.readUInt32LE(0),0x04034b50);
  assert.equal(b.readUInt32LE(b.length-22),0x06054b50);
  assert.equal(b.readUInt16LE(b.length-12),1);
  assert.ok(!b.toString().includes('../'));
});
test('downloads signed Roblox URL without forwarding API key',async()=>{
  const original=globalThis.fetch; const calls=[];
  globalThis.fetch=async(url,opts)=>{
    calls.push({url:String(url),opts});
    return calls.length===1 ? Response.json({location:'https://example.rbxcdn.com/file'})
      : new Response(Buffer.from('OggSdata'),{headers:{'content-type':'application/octet-stream'}});
  };
  try {
    const a=await fetchAsset('123','secret');
    assert.equal(a.filename,'123.ogg');
    assert.equal(calls[0].opts.headers['x-api-key'],'secret');
    assert.deepEqual(calls[1].opts.headers,{});
  }finally{globalThis.fetch=original}
});
test('rejects untrusted download locations',async()=>{
  const original=globalThis.fetch;
  globalThis.fetch=async()=>Response.json({location:'http://127.0.0.1/private'});
  try{await assert.rejects(fetchAsset('123'),/tidak diizinkan/)}finally{globalThis.fetch=original}
});
test('publishes multipart and validates operation paths',async()=>{
  const original=globalThis.fetch;
  globalThis.fetch=async(url,opts)=>{
    assert.equal(url,'https://apis.roblox.com/assets/v1/assets');
    assert.equal(opts.headers['x-api-key'],'secret');
    assert.equal(JSON.parse(opts.body.get('request')).creationContext.creator.userId,'123');
    assert.ok(opts.body.get('fileContent'));
    return Response.json({path:'operations/abc'});
  };
  try{
    const r=await publishAsset({key:'secret',creatorId:'123',creatorType:'User',assetType:'Audio',name:'Test',filename:'a.ogg',data:Buffer.from('OggS').toString('base64')});
    assert.equal(r.path,'operations/abc');
    await assert.rejects(getOperation('../bad','secret'));
  }finally{globalThis.fetch=original}
});
