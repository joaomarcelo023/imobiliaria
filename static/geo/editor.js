document.addEventListener('DOMContentLoaded',()=>{
 const $=s=>document.querySelector(s),btn=$('#abrir-geo')
 if(!btn)return
 const cfg=JSON.parse($('#geo-config').textContent),el=$('.cartografia'),carteira=$('#geo-carteira')
 const aviso=s=>($('#aviso-geo')||$('#editor-geo [role=status]')).textContent=s
 let map
 btn.onclick=()=>{
  if(!window.L||!cfg.ativa)return aviso('Base desativada ou indisponível. Use as coordenadas numéricas.')
  el.hidden=false
  if(!carteira)$('#posicionar').hidden=false
  btn.hidden=true
  if(map){map.invalidateSize();return}
  map=GeoNV.criar(el,cfg,aviso)
  if(carteira){
   for(const o of JSON.parse(carteira.textContent)){
    const text=document.createElement('span')
    text.textContent=o.codigo+' · '+o.situacao
    L.circleMarker(o,{radius:8,color:o.publico?'#006b40':'#555',fillOpacity:.9}).addTo(map).bindTooltip(text)
   }
   return
  }
  const ref=!$('#id_lat_real'),pares=ref?{publica:[$('#id_lat'),$('#id_lng')]}:{real:[$('#id_lat_real'),$('#id_lng_real')],publica:[$('#id_lat_publica'),$('#id_lng_publica')]}
  const campos=Object.values(pares).flat(),valores=()=>campos.map(i=>i.value),inicio=valores(),historico=[]
  let ativo='publica',preview=false
  const grupo=L.layerGroup().addTo(map)
  function ler(k){
   const v=pares[k].map(i=>i.value.trim().replace(',','.'))
   if(v.some(x=>!x))return
   const [lat,lng]=v.map(Number)
   if(Math.abs(lat)<=85&&Math.abs(lng)<=180)return L.latLng(lat,lng)
  }
  function desenhar(){
   grupo.clearLayers()
   const modo=$('#id_precisao')?.value
   aviso(modo==='exata'?'Atenção! O endereço e a posição serão públicos.':'')
   if(preview&&!ref){
    aviso(cfg.salvo?'Posição pública salva. Alterações pendentes não aparecem.':'Este cadastro ainda não aparece no mapa público.')
    if(cfg.salvo)L.marker(cfg.salvo,{icon:L.divIcon({className:'pino-publica',iconSize:[22,22]})}).addTo(grupo)
    $('#prever').textContent='Voltar à edição'
    return
   }
   for(const k of Object.keys(pares)){
    const p=ler(k)
    if(!p||preview&&k==='real')continue
    const m=L.marker(p,{draggable:!preview&&ativo===k,title:k==='real'?'Posição privada':'Posição pública',icon:L.divIcon({className:'pino-'+k,iconSize:[22,22]})}).addTo(grupo)
    m.on('dragend',()=>gravar(m.getLatLng()))
    if(!preview&&k==='real'&&modo==='aproximada')L.circle(p,{radius:Number($('#id_faixa_m').value)||200,interactive:false}).addTo(grupo)
   }
   document.querySelectorAll('[data-pino]').forEach(b=>b.setAttribute('aria-pressed',!preview&&b.dataset.pino===ativo))
   $('#prever').textContent=preview?'Voltar à edição':'Ver como visitante'
  }
  function restaurar(v){if(v)campos.forEach((i,j)=>i.value=v[j]);preview=false;desenhar()}
  function gravar(p){
   if(preview)return
   historico.push(valores())
   pares[ativo].forEach((i,j)=>i.value=[p.lat,p.lng][j].toFixed(7).replace('.',','))
   desenhar()
  }
  for(const b of document.querySelectorAll('[data-pino]')){
   b.hidden=ref&&b.dataset.pino==='real'
   b.onclick=()=>{ativo=b.dataset.pino;preview=false;desenhar()}
  }
  for(const i of campos){i.onfocus=()=>historico.push(valores());i.oninput=desenhar}
  for(const i of document.querySelectorAll('#id_precisao,#id_origem,#id_faixa_m,#id_exibir_no_mapa'))i.addEventListener('change',desenhar)
  $('#prever').onclick=()=>{preview=!preview;desenhar()}
  $('#desfazer').onclick=()=>restaurar(historico.pop())
  $('#cancelar-geo').onclick=()=>{restaurar(inicio);historico.length=0;$('#posicionar').hidden=true;btn.hidden=false}
  el.addEventListener('keydown',e=>{
   if(!e.altKey||!e.key.startsWith('Arrow'))return
   e.preventDefault();e.stopImmediatePropagation()
   const p=ler(ativo)||map.getCenter(),d=.00001
   gravar(L.latLng(p.lat+d*((e.key==='ArrowUp')-(e.key==='ArrowDown')),p.lng+d*((e.key==='ArrowRight')-(e.key==='ArrowLeft'))))
  },true)
  map.on('click',e=>gravar(e.latlng));desenhar()
 }
})
