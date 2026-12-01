const input=document.querySelector('#search'), results=document.querySelector('#results');
function search(){
  const words=input.value.trim().toLowerCase().split(/\s+/);
  results.replaceChildren();
  results.hidden=!words[0];
  if(results.hidden)return;
  const hits=records.filter(([name])=>words.every(w=>name.toLowerCase().includes(w))).sort((a,b)=>a[0].length-b[0].length).slice(0,35);
  for(const [name,path,section] of hits){
    const a=document.createElement('a'),tag=document.createElement('small');
    a.href=document.body.dataset.root+path;a.textContent=name;tag.textContent=section;a.append(tag);results.append(a);
  }
  if(!hits.length)results.textContent='No matching records.';
}
input.addEventListener('input',search);
input.addEventListener('focus',search);
input.addEventListener('keydown',e=>{if(e.key==='Enter')results.querySelector('a')?.click();});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){results.hidden=true;document.body.classList.remove('open');}});
document.addEventListener('click',e=>{if(!e.target.closest('.bar')||e.target.closest('#results a'))results.hidden=true;});
document.querySelector('#menu').onclick=()=>document.body.classList.toggle('open');
