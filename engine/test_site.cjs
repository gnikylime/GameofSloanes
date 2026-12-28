const fs = require('node:fs');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const path = require('node:path');
const root = process.argv[2];
const records = JSON.parse(fs.readFileSync(path.join(root,'records.json'),'utf8'));
const check = vm.runInNewContext(fs.readFileSync(path.join(root,'checker.js'),'utf8')+'\ncomparePacking');
for (const r of records) {
  const text = fs.readFileSync(path.join(root,r.path),'utf8');
  const result = check(r.d+'x'+r.n+'_TST.txt',text,records);
  assert.equal(result[0][3],'No improvement',r.path);
  assert.ok(Math.abs(Number(result[0][1])-r.mu)<1e-12,r.path);
}
console.log(records.length,'incumbent comparisons passed');
const xy = [0,45,90,135,2,3].map(a=>a*Math.PI/180).flatMap(t=>[Math.cos(t),Math.sin(t)]);
const input = xy.concat(Array(12).fill(0)).join('\n');
const board = [1,.9999,.8].map((mu,i)=>({d:2,n:6-i,mu}));
assert.equal(check('2x6_AbcdE.txt',input,board).map(r=>r[3]).join(','),'Improved,AUTO,AUTO');
assert.throws(()=>check('2x6_XX.txt',input,board));
assert.throws(()=>check('2x6_ABC.txt',input+'\n2',board));
