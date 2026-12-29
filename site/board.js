const el=id=>document.getElementById(id);
let records=[], key='d', direction=1;
function link(cell,href,label){
  const a=document.createElement('a');
  a.href=href; a.textContent=label; cell.append(a);
  return a;
}
function render(){
  const text=el('search').value.trim().toLowerCase();
  const rows=records.filter(r=>
    (!el('dim').value||r.d===Number(el('dim').value)) &&
    (!el('vectors').value||r.n===Number(el('vectors').value)) &&
    (r.creator.toLowerCase().includes(text) || r.path.split('/').pop().toLowerCase().includes(text)) &&
    (!el('kind').value||(r.notes.match(/[○◇△]/)?.[0]??'none')===el('kind').value));
  rows.sort((a,b)=>direction*(key==='creator'?a.creator.localeCompare(b.creator):a[key]-b[key])||a.d-b.d||a.n-b.n);
  el('count').textContent=rows.length+' of '+records.length+' records';
  const body=document.querySelector('tbody');
  body.replaceChildren();
  for(const r of rows){
    const tr=body.insertRow();
    for(const v of [r.d,r.n,r.mu.toFixed(8),r.bound,r.creator])tr.insertCell().textContent=v;
    if(r.d===2 && r.n>=7 && r.n<=49 && r.n!==12){
      const cell=tr.cells[3];
      cell.replaceChildren();
      link(cell,'#tammes',r.bound).title='Sources for this lower bound';
    }
    const notes=tr.insertCell();
    const label=r.links.length?r.notes.replace(/Source paper|Paper|GitHub|minmaxarena\.com/g,'').trim():r.notes;
    for(const part of label.split(/(\[[A-Za-z0-9+.]+\])/)){
      if(part.startsWith('[')) link(notes,'#ref-'+part.slice(1,-1),part);
      else notes.append(part);
    }
    for(const url of r.links){
      notes.append(' ');
      const source = url.startsWith('https://minmaxarena.com/') ? 'minmaxarena.com' : 'GitHub';
      link(notes,url,url.startsWith('#') ? 'Paper' : source);
    }
    link(tr.insertCell(),r.path,r.path.split('/').pop()).download='';
  }
  for(const btn of document.querySelectorAll('[data-key]')){
    btn.parentNode.setAttribute('aria-sort',btn.dataset.key!==key?'none':direction===1?'ascending':'descending');
  }
  document.querySelector('.scroll').scrollTop=0;
}
for(const btn of document.querySelectorAll('[data-key]')) btn.onclick=()=>{
  direction=btn.dataset.key===key?-direction:1;key=btn.dataset.key;render();
};
const filters=['dim','vectors','kind','search'];
for(const id of filters)el(id).oninput=render;
el('clear').onclick=()=>{for(const id of filters)el(id).value='';key='d';direction=1;render();};
const ready=fetch('records.json').then(response=>response.json()).then(data=>{
  records=data;
  for(const d of [...new Set(data.map(r=>r.d))].sort((a,b)=>a-b))el('dim').add(new Option(d,d));
  render();
}).catch(()=>{el('count').textContent='Records unavailable. Reload this page.';});
let sequence=0;
async function check(file){
  if(!file)return;
  const id=++sequence;
  el('comparison').replaceChildren();
  el('status').textContent='Checking…';
  try{
    await ready;
    if(!records.length)throw Error('Unable to load the leaderboard.');
    if(file.size>2000000)throw Error('Files larger than 2 MB need manual review.');
    const text=await file.text();
    if(sequence!==id)return;
    const rows=comparePacking(file.name,text,records);
    const table=document.createElement('table');
    for(const label of ['Size','Candidate','Record','Result']){
      const head=document.createElement('th');head.textContent=label;
      if(!table.tHead)table.createTHead().insertRow();
      table.tHead.rows[0].append(head);
    }
    const body=table.createTBody();
    for(const values of rows){
      const tr=body.insertRow();for(const value of values)tr.insertCell().textContent=value;
    }
    el('comparison').append(table);
    el('status').textContent=file.name+' · '+rows[0][3]+'. Preliminary results only. No file uploaded.';
  }catch(e){if(sequence===id)el('status').textContent=e.message;}
}
el('file').onchange=e=>check(e.target.files[0]);
el('checker').ondragover=e=>e.preventDefault();
el('checker').ondrop=e=>{e.preventDefault();check(e.dataTransfer.files[0]);};
