const $=(s,r=document)=>r.querySelector(s), all=(s,r=document)=>[...r.querySelectorAll(s)], on=(s,fn)=>all(s).forEach(e=>e.onclick=fn)
const post=(url,body)=>fetch('/api/'+url+'/',{method:'POST',headers:{'X-CSRFToken':document.body.dataset.csrf},body})
const notify=t=>{$('#status').textContent=t;setTimeout(()=>$('#status').textContent='',3500)}
function fallback(img){if(!img.closest?.('.leaflet-container')&&img.tagName==='IMG'&&document.body.dataset.reserva&&!img.dataset.failed){img.dataset.failed=1;img.srcset='';img.src=document.body.dataset.reserva}}
document.addEventListener('error',e=>fallback(e.target),true)
all('img').filter(i=>i.complete&&!i.naturalWidth).forEach(fallback)
on('[data-open]',e=>{e.preventDefault();let d=$('#'+e.currentTarget.dataset.open);d.showModal();if(d.id==='filtros')update()})
on('.close,#menu a',e=>e.currentTarget.closest('dialog').close())
all('dialog').forEach(d=>d.onclick=e=>{let rect=d.getBoundingClientRect();if(e.target===d&&(e.clientX<rect.left||e.clientX>rect.right||e.clientY<rect.top||e.clientY>rect.bottom))d.close()})
const form=$('#filter'),submit=$('[type=submit]',form),msg=$('.bar span'),fold=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase()
let seq=0,timer,restore=false
function update(){
 const id=++seq
 clearTimeout(timer)
 submit.textContent='Ver imóveis';msg.textContent='Atualizando…'
 timer=setTimeout(async()=>{
 let q=new URLSearchParams(new FormData(form))
 if(form.dataset.colecao)q.set('colecao',form.dataset.colecao)
 try{
 let r=await (await fetch('/api/imoveis/contagem/?'+q)).json()
 if(id!==seq)return
 let lote=r.area==='Área do terreno',limpo=false
 all('[data-group=quartos],[data-group=suites],[data-group=vagas],#ban').forEach(el=>{el.hidden=lote;if(lote)all('input',el).forEach(i=>{if(i.checked||i.type==='number'&&i.value)limpo=true;if(i.type==='number')i.value='';else i.checked=false})})
 $('#area').textContent=r.area+' (m²)'
 msg.textContent=r.erros.join(' ')||(limpo?'Critérios incompatíveis com terreno removidos.':Array.from(q).filter(([k,v])=>v&&k!=='colecao').map(([k,v])=>v==='on'?k:v).join(' · ').slice(0,75))
 submit.textContent='Ver '+r.total+(r.total===1?' imóvel':' imóveis')
 all('[data-n]').forEach(n=>n.textContent='('+(r.contagens[n.dataset.n]||0)+')')
 for(let k of ['predios','ruas'])$('#'+k).replaceChildren(...r[k].map(v=>new Option(v,v)))
 }catch{msg.textContent='Contagem indisponível. ';let b=document.createElement('button');b.type='button';b.textContent='Tentar novamente';b.onclick=update;msg.append(b)}
 },250)
}
form.oninput=e=>{if(e.target.id==='find'){all('[data-group=bairro] label').forEach(l=>l.hidden=!fold(l.textContent).includes(fold(e.target.value)))}else update()}
form.onreset=e=>{if(!restore){e.preventDefault();all('input,select',form).forEach(i=>i.type==='checkbox'?i.checked=false:i.value='');update()}}
$('#filtros').onclose=()=>{restore=true;form.reset();restore=false;all('[data-group=bairro] label').forEach(l=>l.hidden=false);seq++}
form.onformdata=e=>{for(let k of [...e.formData.keys()])if(!e.formData.get(k))e.formData.delete(k)}
on('[data-tab]',e=>{let b=e.currentTarget,t=b.closest('.tabs');all('[data-tab]',t).forEach(x=>x.setAttribute('aria-pressed',x===b));all('.panel',t).forEach(x=>x.hidden=x.id!==b.dataset.tab)})
function button(label,cls,s,fn){let b=document.createElement('button');b.ariaLabel=label;b.className=cls;b.textContent=s;b.onclick=fn;return b}
all('.slider').forEach(box=>{
 const rail=$('.rail',box),dots=document.createElement('div')
 dots.className='dots'
 const gap=()=>rail.children[1]?.offsetLeft-rail.children[0]?.offsetLeft||rail.clientWidth
 const step=()=>Math.max(1,Math.floor((rail.clientWidth+14)/gap()))
 const go=d=>rail.scrollBy({left:d*step()*gap(),behavior:matchMedia('(prefers-reduced-motion: reduce)').matches?'instant':'smooth'})
 let prev=button('Voltar','prev','‹',()=>go(-1)),next=button('Avançar','next','›',()=>go(1))
 box.append(prev,next,dots)
 function sync(){
 if(!rail.clientWidth)return
 let pages=Math.ceil(rail.children.length/step())
 prev.hidden=next.hidden=dots.hidden=pages<=1
 prev.disabled=rail.scrollLeft<2;next.disabled=rail.scrollWidth-rail.clientWidth-rail.scrollLeft<2
 if(dots.childElementCount!==pages)dots.replaceChildren(...Array.from({length:pages},(_,i)=>button('Página '+(i+1),'','',()=>rail.scrollLeft=i*step()*gap())))
 Array.from(dots.children).forEach((b,i)=>b.setAttribute('aria-pressed',i===(next.disabled?pages-1:Math.round(rail.scrollLeft/(step()*gap())))))
 }
 new ResizeObserver(sync).observe(rail);rail.onscroll=sync
 if(!box.closest('.stories'))return
 let start,left,moved
 rail.onpointerdown=e=>{moved=false;if(e.pointerType==='mouse'){start=e.clientX;left=rail.scrollLeft}}
 rail.onpointermove=e=>{if(start!=null&&e.buttons&&Math.abs(start-e.clientX)>6){moved=true;rail.setPointerCapture(e.pointerId);rail.classList.add('drag');rail.scrollLeft=left+start-e.clientX}}
 rail.onpointerup=rail.onpointercancel=()=>{start=null;rail.classList.remove('drag')}
 rail.onclick=e=>{if(moved)e.preventDefault()}
 rail.onkeydown=e=>{if(e.key.startsWith('Arrow')){e.preventDefault();go(e.key==='ArrowRight'?1:-1)}}
})
function swipe(el,fn){let x,y;el.addEventListener('touchstart',e=>{x=e.touches[0].clientX;y=e.touches[0].clientY},{passive:true});el.addEventListener('touchend',e=>{let d=x-e.changedTouches[0].clientX;if(Math.abs(d)>45&&Math.abs(d)>Math.abs(y-e.changedTouches[0].clientY)){if(e.cancelable)e.preventDefault();fn(Math.sign(d))}},{passive:false})}
function photos(){all('.photo:not([data-ready])').forEach(el=>{
 el.dataset.ready=1;if(!$('template',el))return
 let items=all('span',$('template',el).content),pos=0,img=$('img',el)
 const go=d=>{pos=(pos+items.length+d)%items.length;img.srcset='';img.src=items[pos].dataset.src;img.alt=items[pos].dataset.alt;$('small',el).textContent=(pos+1)+' / '+items.length}
 $('.next',el).onclick=()=>go(1);$('.prev',el).onclick=()=>go(-1);swipe(el,go)
 el.onkeydown=e=>{if(e.key.startsWith('Arrow'))go(e.key==='ArrowRight'?1:-1)}
})}
photos()
const viewer=$('#viewer')
if(viewer){
 let items,pos
 const [pic,pair]=all('img',viewer),range=$('input',viewer)
 function go(d){
 pos=(pos+items.length+d)%items.length
 let a=items[pos]
 pic.src=a.href;pic.alt=$('img',a).alt
 $('p',viewer).textContent=(pos+1)+' / '+items.length+' · '+a.dataset.legenda
 pair.hidden=$('label',viewer).hidden=!a.dataset.par
 if(a.dataset.par){pair.src=a.dataset.par;range.oninput()}
 viewer.classList.remove('zoom')
 }
 range.oninput=()=>pair.style.clipPath='inset(0 0 0 '+range.value+'%)'
 $('#grade').onclick=e=>e.target.setAttribute('aria-pressed',$('.gallery').classList.toggle('expanded'))
 on('.gallery a',e=>{e.preventDefault();items=all('a',e.currentTarget.parentNode);pos=items.indexOf(e.currentTarget);go(0);viewer.showModal()})
 $('.prev',viewer).onclick=()=>go(-1);$('.next',viewer).onclick=()=>go(1)
 viewer.onkeydown=e=>{if(e.target!==range&&e.key.startsWith('Arrow'))go(e.key==='ArrowRight'?1:-1)}
 viewer.onclose=()=>items[pos].focus({preventScroll:true})
 $('#zoom').onclick=()=>viewer.classList.toggle('zoom')
 swipe($('div',viewer),d=>{if(!viewer.classList.contains('zoom'))go(d)})
 if(document.referrer.startsWith(location.origin+'/')&&/\/(imoveis|mapa|selecao|venda|aluguel)\//.test(new URL(document.referrer).pathname))$('#back').onclick=e=>{e.preventDefault();history.back()}
}
let memory={},tab=location.hash==='#favoritos'?'favoritos':'recentes',revision=0
let blocked=false
function read(k){
 if(blocked)return memory[k]||[]
 try{let a=JSON.parse(localStorage.getItem('serra.v1.'+k)||'[]')
 return Array.isArray(a)?a.filter(v=>Array.isArray(v)&&typeof v[0]==='string'&&typeof v[1]==='string'):[]}catch{return memory[k]||[]}
}
function save(k,v){memory[k]=v;try{localStorage.setItem('serra.v1.'+k,JSON.stringify(v))}catch{blocked=true;notify('Lista temporária. Armazenamento bloqueado.')}}
function add(k,id,m){let v=read(k).filter(x=>x[0]!==id);v.unshift([id,m,Date.now()]);save(k,k==='recentes'?v.slice(0,30):v)}
function sync(){
 let fav=read('favoritos')
 $('#count').textContent=fav.length
 document.dispatchEvent(new CustomEvent('carteira',{detail:{fav,seen:read('recentes')}}))
 all('[data-fav]').forEach(b=>b.setAttribute('aria-pressed',fav.some(x=>x[0]===b.dataset.fav)))
}
document.addEventListener('novos-cards',()=>{photos();sync()})
async function refresh(){
 sync()
 let n=++revision
 for(let k of ['recentes','favoritos']){
 let v=read(k),html='',ids=[]
 try{for(let i=0;i<v.length;i+=60){
 let data=await (await post('lista',JSON.stringify(v.slice(i,i+60).map(x=>x.slice(0,2))))).json()
 if(n!==revision)return
 html+=data.html;ids.push(...data.ids)
 }}catch{notify('Não foi possível atualizar a lista.');return}
 if(ids.length!==v.length)save(k,v.filter(x=>ids.includes(x[0])))
 if(!$('#lista'))continue
 let btn=$('[data-list='+k+']')
 btn.textContent=(k==='recentes'?'Vistos recentemente':'Favoritos')+' ('+ids.length+')'
 btn.setAttribute('aria-pressed',k===tab)
 if(k!==tab)continue
 $('#saved').innerHTML=html||'Sua lista está vazia.'
 $('#clear').hidden=k!=='recentes'||!ids.length
 if(k==='recentes')all('#saved article').forEach(a=>a.append(button('Remover do histórico','','Remover do histórico',()=>{save(k,read(k).filter(x=>x[0]!==a.dataset.code));refresh()})))
 photos()
 }
 sync()
}
on('[data-list]',e=>{tab=e.currentTarget.dataset.list;refresh()})
on('#clear',()=>{if(confirm('Limpar somente o histórico?')){save('recentes',[]);refresh()}})
document.addEventListener('click',async e=>{
 let b=e.target.closest('[data-share],[data-fav]')
 if(!b)return
 let {share,fav,mod}=b.dataset
 if(share){try{if(navigator.share)await navigator.share({url:share});else{await navigator.clipboard.writeText(share);notify('Link copiado')}}catch(err){if(err.name!=='AbortError')notify('Não foi possível compartilhar.')}return}
 let old=read('favoritos')
 if(old.some(x=>x[0]===fav)){
 save('favoritos',old.filter(x=>x[0]!==fav))
 notify('Removido dos favoritos. ')
 $('#status').append(button('Desfazer','orange','Desfazer',()=>{add('favoritos',fav,mod);refresh();$('#status').textContent=''}))
 }else add('favoritos',fav,mod)
 refresh()
})
if(!read('recentes').length&&read('favoritos').length)tab='favoritos'
window.addEventListener('storage',refresh)
window.addEventListener('pageshow',refresh)
const visit=$('#visit')
function visible(){if(visit&&!document.hidden){let {k,m,id}=visit.dataset;add('recentes',k,m);post('visita',new URLSearchParams({id}));document.removeEventListener('visibilitychange',visible)}}
document.addEventListener('visibilitychange',visible);visible()

