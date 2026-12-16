import test from 'node:test';
import assert from 'node:assert/strict';
import {parseAssetInput} from './input.js';
test('extracts Luau tuples and asset references without execution',()=>{
  assert.deepEqual(parseAssetInput(`return {Dances = {
    {"2 ON DANCE", 115915405653859, "Dance"},
    -- {"Ignored", 999, "Dance"}
    {"GODLY", 131810152227627, "Dance"},
    {"Duplicate", 115915405653859, "Dance"},
  }, Animation = "rbxassetid://12345"}`),['115915405653859','131810152227627','12345']);
});
test('accepts plain IDs and URLs',()=>{
  assert.deepEqual(parseAssetInput('123, rbxassetid://456\nhttps://www.roblox.com/library/789/Name'),['123','456','789']);
  assert.throws(()=>parseAssetInput('invalid'));
});
