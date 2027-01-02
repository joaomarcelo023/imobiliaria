const get = (s, base=document) => base.querySelector(s)
const all = (s, base=document) => Array.from(base.querySelectorAll(s))
const nav=get('#nav')
if(nav){
 function toggle(open){
  nav.classList.toggle('open',open)
  get('#shade').hidden=!open
  get('main').inert=get('header').inert=open
  get(open?'#fechar':'#abrir').focus()
 }
 get('#abrir').onclick=()=>toggle(true)
 get('#fechar').onclick=get('#shade').onclick=()=>toggle(false)
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&nav.classList.contains('open'))toggle(false)})
 matchMedia('(min-width:1021px)').addEventListener('change',()=>{if(nav.classList.contains('open'))toggle(false)})
}
all('[data-dismiss]').forEach(b=>b.onclick=()=>b.parentNode.remove())
const editor=get('#editor')
if(editor){
 let dirty=false
 const demoForm=get('#alternar-demo')
 if(demoForm)demoForm.onsubmit=e=>{
  if(dirty){
   e.preventDefault()
   alert('Salve as alterações de aparência antes de mudar a demonstração.')
   return
  }
  const button=e.submitter
  if(button.value==='ativar'&&!confirm('Exibir anúncios fictícios para todos os visitantes do site? Os anúncios reais serão mantidos.')){
   e.preventDefault()
   return
  }
  if(button.getAttribute('aria-busy')){e.preventDefault();return}
  button.setAttribute('aria-busy','true')
  button.textContent=button.value==='ativar'?'Preparando exemplos…':'Ocultando…'
 }
 editor.addEventListener('input',()=>dirty=true)
 window.addEventListener('beforeunload',e=>{if(dirty){e.preventDefault();e.returnValue=true}})
 editor.addEventListener('submit',event=>{
  if(!all('input[type=file]',editor).some(i=>i.files.length)){
   dirty=false
   return
  }
  event.preventDefault()
  if(editor.inert)return
  const body=new FormData(editor,event.submitter)
  const status=get('#progresso'),progress=get('progress',status)
  status.hidden=false;progress.value=0
  editor.inert=true
  all('.alert,.errorlist',editor).forEach(n=>n.remove())
  all('.invalid',editor).forEach(el=>el.classList.remove('invalid'))
  const xhr=new XMLHttpRequest()
  xhr.open('POST',location.pathname)
  xhr.setRequestHeader('X-Painel','arquivos')
  xhr.responseType='json'
  xhr.upload.onprogress=e=>{if(e.lengthComputable)progress.value=e.loaded*100/e.total}
  xhr.onloadend=()=>{
   if(xhr.response?.destino){
    dirty=false
    location.assign(xhr.response.destino)
    return
   }
   editor.inert=false;status.hidden=true;dirty=true
   const box=document.createElement('div')
   box.className='alert';box.role='alert'
   box.textContent='Revise os dados antes de salvar.'
   get('.heading').after(box)
   let first
   for(const [key,msg] of xhr.response?.erros||[['','Confira sua conexão, o tamanho dos arquivos e se a sessão continua ativa.']]){
    const line=document.createElement('div');line.textContent=msg;box.append(line)
    const field=editor.elements.namedItem(key)
    const group=field?.closest?.('.group')
    if(group){
     const link=get('.tabs a[href="#'+group.id+'"]')
     if(link){link.classList.add('invalid');first??=link}
     const details=field.closest('details')
     if(details)details.open=true
     const error=line.cloneNode(true);error.className='errorlist'
     field.closest('.field')?.append(error)
    }
   }
   first?.click()
   box.scrollIntoView({block:'center'})
  }
  xhr.send(body)
 })
 const tabs=all('.tabs a')
 if(tabs.length){
  function openTab(a){
   tabs.forEach(t=>{
    const active=a===t
    t.classList.toggle('active',active)
    t.setAttribute('aria-current',active?'step':'false')
    get(t.hash).hidden=!active
   })
   a.parentNode.scrollLeft=a.offsetLeft-a.parentNode.offsetLeft-24
  }
  tabs.forEach(a=>{
   if(get('.errorlist',get(a.hash)))a.classList.add('invalid')
   a.onclick=e=>{e.preventDefault();openTab(a);history.replaceState(null,'',a.hash)}
  })
  openTab(get('.tabs .invalid')||(get('.alert')&&get('.offer')?tabs.find(t=>t.textContent==='Valores'):null)||tabs.find(t=>t.hash===location.hash)||tabs[0])
 }
 const sample=get('#sample')
 if(sample){
  function paint(){
   sample.className='tema '+get('[name=paleta]:checked').value+' '+get('#id_cantos').value
   all('[data-copy]',sample).forEach(el=>el.textContent=get('#id_'+el.dataset.copy).value.replaceAll('{cidade}',get('#id_cidade').value))
  }
  editor.addEventListener('input',paint);paint()
 }
 function showFile(input){
  const file=input.files[0]
  if(!file)return
  const label=input.closest('.upload'),pic=get('img',label)
  if(pic.src.startsWith('blob:'))URL.revokeObjectURL(pic.src)
  pic.src=URL.createObjectURL(file);pic.hidden=false
  get('small',label).textContent=file.size>12582912?'Arquivo maior que 12 MB':file.name
  const copy=get('[data-picture="'+input.name+'"]')
  if(copy){copy.src=pic.src;copy.hidden=false}
 }
 editor.addEventListener('change',e=>{if(e.target.matches('.upload input'))showFile(e.target)})
 for(const input of all('.offer>.toggle input')){
  input.addEventListener('change',()=>{
   const state=get('select[name$="-situacao"]',input.closest('.offer'))
   if(input.checked&&state.value==='retirado')state.value='disponível'
  })
 }
 const refresh=get('#refresh')
 if(refresh)refresh.onclick=async()=>{
  refresh.disabled=true
  try{
   const r=await fetch(location.pathname)
   if(!r.ok)throw Error()
   const doc=new DOMParser().parseFromString(await r.text(),'text/html')
   for(const sel of ['#id_bairro','#id_condominio']){
    const field=get(sel)
    if(!field)continue
    const value=field.value
    field.innerHTML=get(sel,doc).innerHTML;field.value=value
   }
   refresh.textContent='Opções atualizadas'
  }catch{refresh.textContent='Tentar novamente'}
  refresh.disabled=false
 }
 const photos=get('#photos')
 if(photos){
  const total=get('#id_fotos-TOTAL_FORMS')
  function sort(){
   all('.foto',photos).forEach((row,i)=>{get('[name$="-ordem"]',row).value=i+1})
   dirty=true
  }
  get('#batch').onchange=e=>{
   for(const file of e.target.files){
    photos.insertAdjacentHTML('beforeend',get('#modelo').innerHTML.replaceAll('__prefix__',String(total.value)))
    total.value=Number(total.value)+1
    const input=get('[name$="-arquivo"]',photos.lastElementChild),files=new DataTransfer()
    files.items.add(file);input.files=files.files;showFile(input)
   }
   sort();e.target.value=''
  }
  let source
  photos.ondragstart=e=>{source=e.target.closest('.foto')}
  photos.ondragend=()=>source=null
  photos.ondragover=e=>{if(source)e.preventDefault()}
  photos.ondrop=e=>{
   const target=e.target.closest('.foto')
   if(!source||!target||target===source)return
   e.preventDefault()
   if(source.compareDocumentPosition(target)&Node.DOCUMENT_POSITION_FOLLOWING)target.after(source)
   else target.before(source)
   sort()
  }
  photos.onclick=e=>{
   const b=e.target.closest('[data-up],[data-down]')
   if(!b)return
   const row=b.closest('.foto')
   if(b.hasAttribute('data-up'))row.previousElementSibling?.before(row)
   else row.nextElementSibling?.after(row)
   sort();b.focus()
  }
 }
}


