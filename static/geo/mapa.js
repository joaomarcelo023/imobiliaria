const $=s=>document.querySelector(s),root=$('#geografia'),mini=root.classList.contains('mini')
const cfg=JSON.parse($('#geo-config').textContent),form=$('#filter'),box=$('.visual .cartografia'),list=$('.geo-scroll .geo-cards'),popup=$('#geo-previa')
const el=(tag,text,cls='')=>{const n=document.createElement(tag);n.className=cls;n.textContent=text;return n}
const aviso=s=>$('#aviso-mapa').textContent=s
const cleanParams=()=>{
 const p=new URLSearchParams(location.search)
 for(const k of ['area','zoom','referencia','raio','page','cursor'])p.delete(k)
 return mini?new URLSearchParams():p
}
const state={params:cleanParams(),mode:'explorar',center:null,accuracy:0,radius:cfg.raioInicial||cfg.raio,area:null,
 all:[],items:[],selection:[],generation:0,gps:0,ready:false,started:false,private:false,loading:false}
let map,clusters,overlay,resizeTimer,request,queue,markerById=new Map(),focus='',fav=[],seen=[],errorBase='',pending=false
const action=(s,f)=>{if($(s))$(s).onclick=f}
const isPersonal=()=>['gps','manual'].includes(state.mode)
const km=m=>m>=1000?(m/1000).toLocaleString('pt-BR',{maximumFractionDigits:1})+' km':m+' m'
const price=n=>(n/100).toLocaleString('pt-BR',{style:'currency',currency:'BRL'})
function priceLabel(o){
 const {venda:v,aluguel:a}=o.ofertas
 const value=v||a
 const short=(n,d)=> (n/d).toLocaleString('pt-BR',{maximumFractionDigits:2})
 return 'R$ '+(v>=1e8?short(v,1e8)+' mi':v>=1e5?short(v,1e5)+' mil':short(value,100))+(v?(a?' + aluguel':''):'/mês')
}
const total=n=>n+(n===1?' imóvel':' imóveis')
function icon(text,cls){
 const badge=el('span',text,'capsula '+cls)
 return L.divIcon({html:badge,className:'geo-pino',iconSize:[44,44],iconAnchor:[22,22]})
}
function markers(){
 if(!clusters)return
 clusters.clearLayers();markerById.clear()
 const byPosition=new Map()
 for(const o of state.items){
  const key=o.lat+','+o.lng
  if(!byPosition.has(key))byPosition.set(key,[])
  byPosition.get(key).push(o)
 }
 const layers=Array.from(byPosition.values(),units=>{
  const o=units[0],multiple=units.length>1
  const reg=o.precisao==='regional'
  const title=multiple?total(units.length)+' nesta localização':(reg?'Bairro '+o.bairro+' · ':'')+Object.entries(o.ofertas).map(([m,n])=>m+' '+price(n)).join(' · ')+' · '+o.precisao
  const m=L.marker([o.lat,o.lng],{title,alt:title,riseOnHover:true,autoPanOnFocus:false,
   icon:multiple?icon((reg&&units.every(x=>x.precisao==='regional')?o.bairro+' · ':'')+total(units.length),'grupo'):icon(reg?'Bairro · '+o.bairro:priceLabel(o),reg?'regional':o.ofertas.venda?'venda':'aluguel')})
  m.data=o;m.units=units
  m.on('click',()=>preview(units))
  m.on('add',()=>{m.getElement().setAttribute('aria-label',title);decorate(m)})
  units.forEach(item=>markerById.set(item.id,m))
  return m
 })
 clusters.addLayers(layers)
 highlight(focus)
}
function decorate(m){
 const node=m.getElement()
 if(!node)return
 node.classList.toggle('salvo',m.units.some(o=>fav.some(x=>x[0]===o.id)))
 node.classList.toggle('visto',m.units.some(o=>seen.some(x=>x[0]===o.id)))
}
document.addEventListener('carteira',e=>{({fav,seen}=e.detail);markerById.forEach(decorate)})
function highlight(id){
 focus=id
 root.querySelectorAll('.geo-pino.ativo').forEach(n=>n.classList.remove('ativo'))
 const m=markerById.get(id)
 if(m)clusters.getVisibleParent(m)?.getElement()?.classList.add('ativo')
 list.querySelectorAll('article').forEach(a=>a.classList.toggle('ativo',a.dataset.code===id))
}
function label(o){
 if(o.precisao==='regional')return 'Referência do bairro · sem distância individual'
 const approx=o.precisao==='aproximada'
 if(o.d==null)return approx?'Localização aproximada':'Localização exata'
 if(state.accuracy>state.radius/2)return 'Posição imprecisa · distância incerta'
 const d=approx?Math.floor(o.d/250)*250:Math.round(o.d/10)*10
 return (approx?'Localização aproximada · '+km(d)+' a '+km(d+250):'Cerca de '+km(d))+' em linha reta'
}
const announced=()=>document.dispatchEvent(new Event('novos-cards'))
const requests=new Map()
async function batch(target,items,more,limit=24){
 const start=(target===list?state.offset||0:0)+target.childElementCount,chunk=items.slice(start,start+limit)
 more.hidden=true
 if(!chunk.length)return
 const rev=state.generation
 requests.get(target)?.abort()
 const task=new AbortController()
 requests.set(target,task)
 try{
  const response=await fetch('/api/mapa/cards/?'+state.params,{method:'POST',signal:task.signal,headers:{'Content-Type':'application/json','X-CSRFToken':document.body.dataset.csrf},body:JSON.stringify(chunk.map(o=>o.id))})
  if(!response.ok)throw Error()
  const data=await response.json()
  if(task.signal.aborted||rev!==state.generation)return
  if(chunk.length!==data.pontos.length||chunk.some((o,i)=>JSON.stringify({...o,d:undefined})!==JSON.stringify(data.pontos[i]))){
   aviso('A disponibilidade mudou. Atualizando…');popup.close();load();return
  }
  const fragment=document.createElement('template')
  fragment.innerHTML=data.html
  fragment.content.querySelectorAll('article').forEach((a,i)=>{
   const o=chunk[i]
   a.querySelector('.distancia').textContent=label(o)
   a.onfocusin=a.onmouseenter=()=>highlight(o.id)
   a.onmouseleave=()=>highlight('')
   const button=a.querySelector('.localizar')
   button.hidden=!map||target!==list||!!errorBase
   button.onclick=()=>{
    if(root.classList.contains('lista-unica'))toggleList()
    sheet(0)
    map.invalidateSize()
    suppressMove=true
    map.setView([o.lat,o.lng],cfg.max,{animate:false})
    suppressMove=false
    clearTimeout(resizeTimer)
    if(!state.center)$('#aplicar-area').hidden=false
    highlight(o.id);box.focus({preventScroll:true});box.scrollIntoView({block:'nearest'})
    if(mini)preview([o])
   }
  })
  target.append(fragment.content)
  announced()
  more.hidden=start+chunk.length>=items.length||limit===4
 }catch(e){
  if(task.signal.aborted||rev!==state.generation)return
  aviso('Não foi possível carregar os cartões. Tente novamente.')
  more.hidden=false
 }
}
async function preview(items){
 state.selection=items
 const first=items[0],single=items.length===1
 const same=first.grupo&&items.every(o=>o.grupo===first.grupo)
 popup.querySelector('h2').textContent=single?first.bairro:(same?first.condominio_publico:items.every(o=>o.precisao==='regional')?'No bairro · '+first.bairro:'Imóveis nesta localização')+' · '+total(items.length)
 const target=popup.querySelector('.geo-cards')
 target.replaceChildren()
 popup.classList.toggle('individual',single)
 popup.showModal()
 await batch(target,items,$('#mais-previa'))
 if(single&&popup.open){
  const index=state.items.findIndex(o=>o.id===first.id)
  if(!mini&&index>=list.childElementCount){
   list.replaceChildren()
   state.offset=index-index%24
   await batch(list,state.items,$('#mais-geo'))
   const earlier=el('button','Voltar aos primeiros resultados');earlier.onclick=()=>{earlier.remove();render()};list.before(earlier)
  }
  highlight(first.id)
  const card=Array.from(list.children).find(a=>a.dataset.code===first.id)
  if(card&&!mini)card.closest('.geo-scroll').scrollTop=card.offsetTop-list.offsetTop
 }
}
popup.addEventListener('close',()=>{requests.get(popup.querySelector('.geo-cards'))?.abort();state.selection=[]})
action('#mais-previa',()=>batch(popup.querySelector('.geo-cards'),state.selection,$('#mais-previa')))
action('#mais-geo',()=>batch(list,state.items,$('#mais-geo')))
function shareParams(includeArea){
 const q=new URLSearchParams(state.params)
 if(state.mode==='referencia'&&state.center){q.set('referencia',state.center.slug);q.set('raio',state.radius)}
 else if(includeArea&&state.area&&!state.private&&!state.center&&map){
  const b=state.area
  const a=[b.getSouth(),b.getWest(),b.getNorth(),b.getEast()]
  if(a[0]>=-85&&a[2]<=85&&a[1]>=-180&&a[3]<=180&&a[2]-a[0]<=15&&a[3]-a[1]<=25){
   q.set('area',a.map(x=>x.toFixed(5)).join(','))
   q.set('zoom',state.appliedZoom||map.getZoom())
  }
 }
 return '/mapa/'+(q.size?'?'+q:'')
}
function links(){
 const p=new URLSearchParams(state.params),c=p.get('colecao')
 p.delete('colecao')
 const url=(c?'/selecao/'+encodeURIComponent(c)+'/':'/imoveis/')+(p.size?'?'+p:'')
 $('.catalogo-geo').href=url
 if(mini){$('.ampliar').href=shareParams(false);return}
 $('.voltar').href=url
 history.replaceState(null,'',shareParams(true))
}
action('#partilhar',async()=>{
 const url=location.origin+shareParams(true)
 if(isPersonal())aviso('O link inclui só os filtros. Sua posição e o raio pessoal ficam de fora.')
 try{if(navigator.share)await navigator.share({url});else{await navigator.clipboard.writeText(url);aviso(isPersonal()?'Link copiado sem sua posição.':'Link do mapa copiado.')}}
 catch(e){if(e.name!=='AbortError')aviso('Copie o endereço da barra do navegador.')}
})
function render(){
 if(!state.ready)return
 requests.get(list)?.abort()
 $('#mais-geo').hidden=true
 const c=state.center,b=state.area
 const items=[]
 for(const point of state.all){
  if(c){
   if(point.precisao==='regional')continue
   const d=GeoNV.metros(c,point)
   if(d<=state.radius)items.push({...point,d})
  }else if(!b||b.contains(point))items.push(point)
 }
 if(c)items.sort((a,b)=>a.d-b.d)
 state.offset=0;state.items=items
 links();markers()
 $('#geo-total').textContent=total(items.length)+(c?' em '+km(state.radius):b?' nesta área':' com localização')
 $('#geo-global').textContent=state.all.length+' no mapa · '+state.catalog+' no catálogo'
 const empty=$('#sem-pontos')
 empty.hidden=!!items.length
 empty.textContent=c?'Nenhum imóvel em '+km(state.radius)+'. Escolha outra distância ou volte à cidade.':'Não há imóveis mapeados nesta área. Mova o mapa ou veja o catálogo completo.'
 $('#mais-raio').hidden=!c||state.radius>=cfg.raios.at(-1)||!!items.length&&state.accuracy<=state.radius/2
 list.replaceChildren()
 list.parentElement.querySelector(':scope > button:not(#mais-geo)')?.remove()
 if(!mini||c)batch(list,items,$('#mais-geo'),mini?4:24)
 else $('#mais-geo').hidden=true
}
async function load(){
 request?.abort();requests.forEach(r=>r.abort())
 request=new AbortController()
 const generation=++state.generation
 state.ready=false
 list.replaceChildren();clusters?.clearLayers();markerById.clear()
 $('#geo-total').textContent='Consultando imóveis…'
 $('#geo-global').textContent='';$('#sem-pontos').hidden=$('#mais-geo').hidden=true
 const values=new Map()
 let cursor=0
 try{
  do{
   const q=new URLSearchParams(state.params)
   q.set('cursor',cursor)
   const response=await fetch('/api/mapa/pontos/?'+q,{signal:request.signal})
   if(!response.ok)throw Error()
   const data=await response.json()
   if(generation!==state.generation)return
   for(const o of data.pontos)values.set(o.id,o)
   cursor=data.proximo_cursor
   state.catalog=data.total_catalogo
   if(cursor)$('#geo-total').textContent='Carregando… '+values.size+' de '+data.total_mapeavel
   else if(values.size!==data.total_mapeavel)throw Error()
  }while(cursor)
  state.all=Array.from(values.values());state.ready=true
  render()
 }catch(e){
  if(generation!==state.generation)return
  $('#geo-total').textContent=values.size?'Consulta parcial. Tente novamente.':'Não foi possível consultar o mapa.'
  const b=el('button','Tentar novamente')
  b.onclick=load;$('#geo-total').append(b)
 }
}
function applyArea(){
 if(!map||state.center)return
 state.area=map.getBounds();state.appliedZoom=map.getZoom()
 $('#aplicar-area').hidden=true
 render()
}
let suppressMove=false
function move(){
 if(suppressMove)return
 if(!map||errorBase||state.center||!box.offsetWidth||root.classList.contains('lista-unica'))return
 clearTimeout(resizeTimer)
 resizeTimer=setTimeout(()=>{
  if(state.center||!map||!box.offsetWidth||root.classList.contains('lista-unica'))return
  if(mini||$('#auto-area').checked)applyArea()
  else $('#aplicar-area').hidden=false
 },250)
}
action('#aplicar-area',applyArea)
if(!mini){
 $('#auto-area').onchange=e=>{if(e.target.checked)applyArea()}
 form.addEventListener('submit',e=>{
  e.preventDefault()
  const q=new URLSearchParams(new FormData(form))
  if(form.dataset.colecao)q.set('colecao',form.dataset.colecao)
  if(state.params.has('ordem'))q.set('ordem',state.params.get('ordem'))
  state.params=q
  for(const i of form.elements){
   if(i.type==='checkbox')i.defaultChecked=i.checked
   else if(i.tagName==='SELECT')Array.from(i.options).forEach(o=>o.defaultSelected=o.selected)
   else if(i.name&&'defaultValue' in i)i.defaultValue=i.value
  }
  $('#filtros').close();links();load()
 })
}
function toggleList(){
 const on=root.classList.toggle('lista-unica')
 $('#so-lista').textContent=on?'Ver mapa':'Só a lista'
 if(!on)map?.invalidateSize()
}
action('#so-lista',toggleList)
function sheet(n){
 root.dataset.sheet=String(n)
 $('#expandir').textContent=n===2?'Ver mapa':'Ver lista'
}
if(!mini){
 sheet(0)
 action('#expandir',()=>sheet(root.dataset.sheet==='2'?0:2))
 action('#alca',()=>sheet((Number(root.dataset.sheet)+1)%3))
 const handle=$('#alca')
 let y
 handle.onpointerdown=e=>{y=e.clientY;handle.setPointerCapture(e.pointerId)}
 handle.onpointerup=e=>{
  if(Math.abs(e.clientY-y)<15)return
  sheet(Math.max(0,Math.min(2,Number(root.dataset.sheet)+Math.sign(y-e.clientY))))
  handle.addEventListener('click',e=>e.stopImmediatePropagation(),{capture:true,once:true})
 }
}
function controls(){
 const c=state.center
 $('#limpar-geo').hidden=!c&&!pending
 $('#limpar-geo').textContent=pending?'Cancelar':'Limpar localização'
 $('.gps span').textContent=pending?'Buscando sua localização…':state.mode==='gps'?'Atualizar minha posição':mini?'Perto de mim':'Usar minha localização'
 $('.gps').disabled=pending
 if(mini)$('.geo-acoes').hidden=!c&&!state.open
 else $('#auto-area').closest('label').hidden=!!c
 $('#explica').textContent=c?(c.nome||'Ponto escolhido')+' · '+km(state.radius)+' em linha reta pela posição divulgada.':'Usamos sua posição para ordenar por distância. Você também pode escolher um lugar.'
 if(c&&isPersonal())$('#explica').textContent+=' Ao abrir outra página, escolha de novo.'
 if(state.accuracy>state.radius/2)$('#explica').textContent+=' Precisão baixa. Amplie o raio ou escolha outro lugar.'
 const r=$('#raios');r.replaceChildren()
 const select=el('select','')
 select.ariaLabel='Mais distâncias'
 select.add(new Option('Mais distâncias',''))
 for(const v of cfg.raios){
  if([500,1000,2000].includes(v)){
   const b=el('button',km(v));b.setAttribute('aria-pressed',v===state.radius)
   b.onclick=()=>radius(v);r.append(b)
  }else select.add(new Option(km(v),v,false,v===state.radius))
 }
 if(select.length>1){select.onchange=()=>{if(select.value)radius(Number(select.value))};r.append(select)}
}
function radius(n){
 state.radius=n
 if(state.center)center(state.mode,state.center,state.accuracy)
 else{controls();aviso('Escolha um lugar ou use sua localização para aplicar o raio.')}
}
action('#mais-raio',()=>radius(cfg.raios.find(n=>n>state.radius)))
function cancelGPS(){state.gps++;pending=false;clearTimeout(state.timeout)}
function center(mode,c,accuracy=0){
 cancelGPS()
 state.mode=mode;state.center=c;state.accuracy=accuracy;state.picking=false
 if(isPersonal())state.private=true
 state.area=null;state.appliedZoom=null;clearTimeout(resizeTimer);overlay?.clearLayers()
 $('#aplicar-area').hidden=true
 $('#lugar').value=mode==='referencia'?c.nome:''
 $('#lugar-lista').hidden=true
 aviso(errorBase)
 controls()
 if(map){
  if(c){
   const ring=L.circle(c,{radius:state.radius,color:'#007648',weight:2,fillOpacity:.09,interactive:false}).addTo(overlay)
   if(accuracy)L.circle(c,{radius:Math.min(accuracy,100000),color:'#176cc4',weight:1,fillOpacity:.16,interactive:false}).addTo(overlay)
   L.circleMarker(c,{pane:'centro',radius:9,color:'#fff',weight:3,fillColor:mode==='gps'?'#1666d5':'#773fb6',fillOpacity:1}).addTo(overlay).bindTooltip(el('span',c.nome||'Ponto escolhido'))
   if(accuracy>100000)aviso('Precisão muito baixa. Escolha um lugar manualmente.')
   map.fitBounds(ring.getBounds(),{padding:[16,16],animate:false,maxZoom:accuracy>state.radius/2?cfg.zoom:cfg.max})
  }else{
   map.setView(cfg.centro,cfg.zoom,{animate:false})
   state.area=map.getBounds()
  }
 }
 render()
}
function gps(){
 start()
 if(pending)return
 if(!isSecureContext||!navigator.geolocation)return aviso('Localização indisponível. Use HTTPS ou escolha um lugar.')
 const ticket=++state.gps
 pending=true;controls()
 function fail(e){
  if(ticket!==state.gps)return
  cancelGPS();state.open=true;controls()
  aviso(({1:'Permissão negada. Confira a permissão do site no navegador.',2:'Posição indisponível.',3:'Tempo de localização esgotado.'})[e.code]+' Escolha um lugar.')
 }
 state.timeout=setTimeout(()=>fail({code:3}),11000)
 try{
  navigator.geolocation.getCurrentPosition(({coords})=>{
   if(ticket!==state.gps)return
   const {latitude:lat,longitude:lng,accuracy}=coords
   if(![lat,lng,accuracy].every(Number.isFinite)||Math.abs(lat)>85||Math.abs(lng)>180||accuracy<0)return fail({code:2})
   center('gps',{lat,lng,nome:'Minha posição'},accuracy)
  },fail,{enableHighAccuracy:true,timeout:10000,maximumAge:60000})
 }catch{fail({code:2})}
}
action('.gps',gps)
action('#limpar-geo',()=>{if(pending){cancelGPS();controls()}else center('explorar',null)})
action('#escolher',()=>{start();state.open=true;controls();$('#lugar').focus()})
action('#manual',()=>{
 if(!map||errorBase)return aviso('Escolha uma referência da lista.')
 cancelGPS();controls()
 if(root.classList.contains('lista-unica'))toggleList()
 if(!mini)sheet(0)
 if(mini)touch(true)
 state.picking=!state.picking
 aviso(state.picking?'Clique no mapa ou pressione Enter no centro para escolher o ponto.':'')
 box.focus()
})
const place=$('#lugar'),options=$('#lugar-lista')
let placeRev=0
function search(){
 const rev=++placeRev
 clearTimeout(queue);options.hidden=true
 queue=setTimeout(async()=>{
  try{
   const r=await fetch('/api/mapa/referencias/?q='+encodeURIComponent(place.value))
   if(!r.ok)throw Error()
   const data=await r.json()
   if(rev!==placeRev||document.activeElement!==place)return
   options.replaceChildren()
   for(const o of data){
    const b=el('button',o.nome+' · '+o.categoria+' · '+o.bairro+', '+o.cidade)
    b.onclick=()=>center('referencia',o);options.append(b)
   }
   if(!data.length)options.textContent='Lugar não encontrado. Use o botão de mapa para marcar um ponto.'
   options.hidden=false
  }catch{if(rev===placeRev)aviso('Referências indisponíveis. Escolha um ponto no mapa.')}
 },220)
}
place.oninput=place.onfocus=search
$('.lugares').onfocusout=e=>{if(!$('.lugares').contains(e.relatedTarget))options.hidden=true}
$('.lugares').onkeydown=e=>{
 if(e.key==='Escape'){place.focus();options.hidden=true;clearTimeout(queue)}
 if(e.key==='ArrowDown'){e.preventDefault();(e.target.nextElementSibling?.closest('button')||options.querySelector('button'))?.focus()}
 if(e.key==='ArrowUp'){e.preventDefault();(e.target.previousElementSibling||place).focus()}
}
function touch(on){
 if(!map)return
 for(const k of ['dragging','touchZoom','doubleClickZoom','keyboard'])map[k]?.[on?'enable':'disable']()
 $('#explorar').textContent=on?'Encerrar exploração':'Toque para explorar'
 root.classList.toggle('explorando',on)
}
action('#explorar',()=>{start();touch(!root.classList.contains('explorando'))})
if(!mini){
 const header=$('body>header')
 new ResizeObserver(()=>root.style.setProperty('--altura-topo',header.offsetHeight+'px')).observe(header)
}
function start(){
 if(state.started)return
 state.started=true
 if(!cfg.ativa||!window.L||!L.MarkerClusterGroup){
  aviso('Mapa indisponível. Consulte o catálogo ou use a lista de imóveis com localização.')
  root.classList.add('sem-base')
  if(!mini)$('#so-lista').hidden=true
 }else{
  map=GeoNV.criar(box,cfg,msg=>{errorBase=msg;aviso(msg);root.classList.add('sem-base');if(!mini)$('#so-lista').hidden=true})
  root.classList.add('iniciado')
  map.createPane('centro').style.zIndex='610'
  overlay=L.layerGroup().addTo(map)
  clusters=new L.MarkerClusterGroup({animate:false,maxClusterRadius:90,showCoverageOnHover:false,spiderfyOnMaxZoom:false,zoomToBoundsOnClick:false,
   iconCreateFunction:g=>{
    const arr=g.getAllChildMarkers().flatMap(m=>m.units)
    const bairro=arr.every(m=>m.precisao==='regional'&&m.bairro===arr[0].bairro)
    return icon((bairro?arr[0].bairro+' · ':'')+total(arr.length),'grupo')
   }}).addTo(map)
  clusters.on('clusterclick',e=>{
   const group=e.layer,items=group.getAllChildMarkers().flatMap(m=>m.units)
   if(map.getZoom()===cfg.max||items.every(o=>o.lat===items[0].lat&&o.lng===items[0].lng))return preview(items)
   group.zoomToBounds({animate:false})
  })
  map.on('click',e=>{if(state.picking)center('manual',{lat:e.latlng.lat,lng:e.latlng.lng})})
  box.addEventListener('keydown',e=>{if(state.picking&&e.key==='Enter')center('manual',map.getCenter())})
  if(mini)touch(false)
  if(cfg.area){
   const b=cfg.area
   state.area=L.latLngBounds([[b[0],b[1]],[b[2],b[3]]])
   map.setView(state.area.getCenter(),cfg.inicial,{animate:false})
  }else state.area=map.getBounds()
  map.on('moveend zoomend',move)
 }
 if(cfg.referencia)center('referencia',cfg.referencia)
 controls();load()
}
if(mini&&window.IntersectionObserver){
 const observer=new IntersectionObserver(entries=>{if(entries[0].isIntersecting){observer.disconnect();start()}})
 observer.observe(root)
}else start()
window.addEventListener('pagehide',()=>{
 cancelGPS()
 if(isPersonal()){
  popup.querySelector('.geo-cards').replaceChildren()
  state.center=null;state.mode='explorar';state.accuracy=0;state.items=[];state.selection=[]
  overlay?.clearLayers();popup.close();list.replaceChildren()
  clusters?.clearLayers();markerById.clear();map?.setView(cfg.centro,cfg.zoom,{animate:false});controls()
 }
 clearTimeout(resizeTimer);clearTimeout(queue);requests.forEach(t=>t.abort());request?.abort()
})
window.addEventListener('pageshow',e=>{if(e.persisted&&state.started){if(state.private)center('explorar',null);load()}})

