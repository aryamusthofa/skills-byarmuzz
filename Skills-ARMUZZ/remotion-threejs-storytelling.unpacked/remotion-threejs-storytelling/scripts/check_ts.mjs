#!/usr/bin/env node
// Author: Arya Musthofa Roja (ARMUZZ), Indonesia
// Cek sintaks .ts/.tsx/.json tanpa npm install penuh. Pakai: node check_ts.mjs <folder src>
import fs from 'fs'; import path from 'path'; import {createRequire} from 'module';
const dir = process.argv[2] || 'src'; const req = createRequire(path.resolve(dir) + '/');
let ts; for (const p of [process.cwd() + '/node_modules', '/opt/npm-tools/node_modules', '/usr/lib/node_modules', '/usr/local/lib/node_modules']) { try { ts = createRequire(p + '/x.js')('typescript'); break; } catch {} }
if (!ts) { try { ts = req('typescript'); } catch {} }
if (!ts) { console.log('typescript tidak ditemukan: jalankan `npm i -D typescript` lalu ulangi.'); process.exit(2); }
let bad = 0; const walk = d => fs.readdirSync(d, {withFileTypes: true}).flatMap(e => e.isDirectory() ? (e.name === 'node_modules' ? [] : walk(path.join(d, e.name))) : [path.join(d, e.name)]);
for (const f of walk(dir)) {
  if (/\.(tsx?|json)$/.test(f)) {
    try {
      if (f.endsWith('.json')) JSON.parse(fs.readFileSync(f, 'utf8'));
      else { const r = ts.transpileModule(fs.readFileSync(f, 'utf8'), {reportDiagnostics: true, fileName: f, compilerOptions: {jsx: ts.JsxEmit.ReactJSX, module: ts.ModuleKind.ESNext, target: ts.ScriptTarget.ES2020}}); if (r.diagnostics.length) throw new Error(r.diagnostics.map(d => ts.flattenDiagnosticMessageText(d.messageText, '\n')).join('; ')); }
      console.log('ok   ', f);
    } catch (e) { bad++; console.log('ERROR', f, e.message); }
  }
}
process.exit(bad ? 1 : 0);
