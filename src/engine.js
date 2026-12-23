// Pure scoring and ranking functions. Neither inference nor sorting reads the outcome.
const Engine = (() => {
  function band(p) { return p >= 0.5 ? 'High' : p >= 0.2 ? 'Medium' : 'Low'; }

  function predict(model, values) {
    if (values.length !== model.fields.length) throw Error('Expected nine columns');
    values.forEach((x,i) => {
      const [lo,hi] = model.bounds[i];
      if (!Number.isInteger(x) || x < lo || x > hi)
        throw Error(model.fields[i]+' must be a whole number between '+lo+' and '+hi);
    });
    let z = model.intercept;
    for (let t of model.trees) {
      while (Array.isArray(t)) t = values[t[0]] <= t[1] ? t[2] : t[3];
      z += t;
    }
    return 1 / (1 + Math.exp(-z));
  }

  function order(rows) {
    return [...rows].sort((a,b) => b[2]-a[2] || a[0].localeCompare(b[0]));
  }

  function summary(rows,n) {
    const found = rows.slice(0,n).reduce((v,r)=>v+r[3],0);
    const total = rows.reduce((v,r)=>v+r[3],0);
    return {found, total, precision:found/n, recall:found/total, lift:found*rows.length/(total*n)};
  }

  function batch(model,text) {
    const lines = text.replace(/^\uFEFF/,'').trim().split(/\r?\n/);
    if (lines[0] !== model.fields.join(',')) throw Error('Use the exact column names and order in the example CSV.');
    if (lines.length<2 || lines.length>10001) throw Error('Choose a file with 1 to 10,000 profiles.');
    return lines.slice(1).map((line,i)=>{
      try {
        const v = line.split(',').map(x=>/^\d+$/.test(x.trim())?Number(x):NaN);
        const p = predict(model,v);
        return [i+2,p,band(p)];
      } catch (err) { throw Error('Line '+(i+2)+' — '+err.message); }
    });
  }
  return {band,predict,order,summary,batch};
})();
if (typeof module !== 'undefined') module.exports = Engine;
