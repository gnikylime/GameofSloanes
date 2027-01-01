// The browser preview uses real and imaginary blocks in vector-major order.
function comparePacking(name, text, records) {
  const match = /^([1-9][0-9]*)x([1-9][0-9]*)_[A-Za-z]{3,5}\.txt$/.exec(name);
  if (!match) throw Error('Expected a filename such as 3x8_ABC.txt.');
  const d = Number(match[1]), n = Number(match[2]), block = d*n;
  if (d < 2 || n < d+2 || n > 512 || block > 50000)
    throw Error('This size needs manual review.');
  const lines = text.replace(/^\uFEFF/, '').split(/\r\n?|\n/);
  if (lines.at(-1) === '') lines.pop();
  if (lines.length !== 2*block) throw Error('Expected '+2*block+' lines. Found '+lines.length+'.');
  const a = lines.map((s,i) => {
    if (!/^[+-]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][+-]?[0-9]+)?$/.test(s.trim()) || !Number.isFinite(Number(s)))
      throw Error('Invalid number on line '+(i+1)+'.');
    return Number(s);
  });
  for (let i=0; i<block; i+=d) {
    let norm=0;
    for(let k=i;k<i+d;k++) norm+=a[k]**2+a[block+k]**2;
    norm=Math.sqrt(norm);
    if(Math.abs(norm-1)>1e-8) throw Error('Check the norm of vector '+(i/d+1)+'.');
    for(let k=i;k<i+d;k++){a[k]/=norm; a[block+k]/=norm;}
  }
  const g=new Float64Array(n*n);
  for(let i=0;i<n;i++) for(let j=i+1;j<n;j++){
    let re=0, im=0;
    for(let k=0;k<d;k++){
      const u=i*d+k,v=j*d+k;
      re+=a[u]*a[v]+a[block+u]*a[block+v];
      im+=a[u]*a[block+v]-a[block+u]*a[v];
    }
    g[n*i+j]=Math.hypot(re,im);
  }
  const ids=Array.from({length:n},(_,i)=>i), result=[];
  function maximum(skip=-1){
    let value=-1,p,q;
    for(const i of ids) if(i!==skip) for(const j of ids) if(j>i && j!==skip && g[n*i+j]>value){
      value=g[n*i+j]; p=i; q=j;
    }
    return {value,p,q};
  }
  while(ids.length>=d+2){
    const {value,p,q}=maximum();
    const old=records.find(r=>r.d===d && r.n===ids.length)?.mu;
    const gap=old-value-1e-8;
    const status=old===undefined?'Unlisted':Math.abs(gap)<1e-14?'Precision review':
      gap<0?'No improvement':ids.length===n?'Improved':'AUTO';
    result.push([d+' × '+ids.length,value.toFixed(12),old?.toFixed(12)??'—',status]);
    const target=ids.length-1;
    if(!['Improved','AUTO'].includes(status) || d>7 || target>49 || target<d+2) break;
    if(!records.some(r=>r.d===d && r.n===target)) break;
    let best=value, remove=ids.at(-1);
    for(const k of [p,q]){
      const test=maximum(k).value;
      if(test<best){best=test;remove=k;}
    }
    ids.splice(ids.indexOf(remove),1);
  }
  return result;
}
