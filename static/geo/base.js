window.GeoNV=(()=>{
 function metros(a,b){
   for(const p of [a,b])if(!p||!Number.isFinite(p.lat)||!Number.isFinite(p.lng)||Math.abs(p.lat)>90||Math.abs(p.lng)>180)throw RangeError()
   const r=Math.PI/180,h=Math.sin((b.lat-a.lat)*r/2)**2+Math.cos(a.lat*r)*Math.cos(b.lat*r)*Math.sin((b.lng-a.lng)*r/2)**2
   return 12742000*Math.asin(Math.sqrt(Math.max(0,Math.min(1,h))))
 }
 function criar(el,c,erro){
   const map=L.map(el,{minZoom:c.min,maxZoom:c.max,zoomAnimation:false,fadeAnimation:false,markerZoomAnimation:false,scrollWheelZoom:false,worldCopyJump:false,maxBounds:[[-85,-180],[85,180]]}).setView(c.centro,c.zoom)
   map.attributionControl.setPrefix('<a href="https://leafletjs.com/" rel="noreferrer">Leaflet</a>')
   map.attributionControl.addAttribution('© <a href="https://www.openstreetmap.org/copyright" rel="noreferrer">OpenStreetMap contributors</a>')
   if(c.ativa){
    let erros=0
    const layer=L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png',{maxZoom:c.max,minZoom:c.min,referrerPolicy:'origin',keepBuffer:1,noWrap:true,updateWhenIdle:true})
    layer.on('tileerror',()=>{if(++erros===3){layer.remove();erro('Base indisponível. Use a lista ou tente novamente mais tarde.')}})
    layer.addTo(map)
   }
   const resize=new ResizeObserver(()=>{if(el.offsetWidth)map.invalidateSize({pan:true,animate:false,debounceMoveend:true})})
   resize.observe(el)
   map.on('unload',()=>resize.disconnect())
   return map
 }
 return {metros,criar}
})()

