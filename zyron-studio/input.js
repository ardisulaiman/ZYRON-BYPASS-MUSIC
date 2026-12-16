// Parse data only. Luau is never evaluated.
export function parseAssetInput(source) {
  const text=String(source || '').trim();
  if(!text) throw new Error('Masukkan ID atau daftar Luau.');
  const ids=[];
  const add=id=>{if(/^[1-9]\d{0,18}$/.test(id) && !ids.includes(id)) ids.push(id)};
  const luau=/\breturn\s*\{|\b(?:local|function)\s|\{\s*["']/.test(text);
  if(luau) {
    // Skip comments while preserving quoted strings.
    const clean=text.replace(/--\[(=*)\[[\s\S]*?\]\1\]|--[^\r\n]*|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'/g,
      token=>token.startsWith('--')?' ':token);
    const pattern=/\{\s*(?:"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*')\s*,\s*(\d+)\s*(?=,|\})|rbxassetid:\/\/(\d+)/gi;
    for(const match of clean.matchAll(pattern)) add(match[1] || match[2]);
  } else {
    for(const token of text.split(/[\s,;]+/).filter(Boolean)) {
      const match=token.match(/^(?:rbxassetid:\/\/|https?:\/\/(?:www\.)?roblox\.com\/(?:library|catalog|asset)\/)?(\d+)(?:\/[^\s?#]*)?(?:[?#].*)?$/i)
        || token.match(/^https?:\/\/(?:www\.)?roblox\.com\/asset\/\?id=(\d+)$/i);
      if(!match || !/^[1-9]\d{0,18}$/.test(match[1])) throw new Error('ID tidak valid: '+token.slice(0,45));
      add(match[1]);
    }
  }
  if(!ids.length) throw new Error('Tidak ditemukan ID pada pasangan {"Nama", ID, ...} atau rbxassetid://ID.');
  if(ids.length>1000) throw new Error('Maksimal 1.000 ID unik per proses.');
  return ids;
}
