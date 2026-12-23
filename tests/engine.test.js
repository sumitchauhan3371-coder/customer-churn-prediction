// Run with node tests/engine.test.js. No packages or browser required.
const fs=require('node:fs'), path=require('node:path'), assert=require('node:assert/strict');
const engine=require('../src/engine.js');
const read=name=>fs.readFileSync(path.join(__dirname,'..',name),'utf8');
const html=read('index.html');
assert.ok(html.includes(read('src/engine.js')));
assert.ok(html.includes(read('src/app.js')));
const {model,rows,metrics}=JSON.parse(html.match(/id="dataset" type="application\/json">(.*?)<\/script>/)[1]);
const all=engine.order(rows);
assert.equal(all.length,metrics.test);
for(const [,x,p] of all)assert.ok(Math.abs(engine.predict(model,x)-p)<1e-12);
const reversedLabels=engine.order(all.map(([id,x,p,y])=>[id,x,p,1-y]).reverse());
assert.deepEqual(all.map(r=>r[0]),reversedLabels.map(r=>r[0]));
let found=0;
for(let k=1;k<=all.length;k++){
  found+=all[k-1][3];
  const s=engine.summary(all,k);
  assert.equal(s.found,found);
  assert.equal(s.recall,found/metrics.positives);
  assert.equal(s.precision,found/k);
}
assert.equal(engine.summary(all,100).found,metrics.top_100_captured);
assert.equal(engine.summary(all,all.length).lift,1);
assert.deepEqual([0,.199,.2,.499,.5,1].map(engine.band),['Low','Low','Medium','Medium','High','High']);
const example=read('data/example.csv');
assert.deepEqual(engine.batch(model,example).map(r=>r[2]),['High','Medium','Low']);
for(const input of ['bad',example.replace('7,1,7,','37,1,7,'),example.replace('7,1,7,','7,,7,')]){
  assert.throws(()=>engine.batch(model,input));
}
console.log(all.length+' scores, every contact limit, label independence, boundaries and CSV validation passed.');
