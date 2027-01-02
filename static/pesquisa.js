const dialog = document.querySelector('#voz')
for (const form of document.querySelectorAll('.pedido-form')) {
  const input = form.elements.texto, box = form.querySelector('.sugestoes')
  let seq=0, pending, timer, active=-1
  function clear() {
    seq++
    pending?.abort()
    clearTimeout(timer)
    box.hidden=true
    active=-1
    input.setAttribute('aria-expanded','false')
    input.removeAttribute('aria-activedescendant')
  }
  input.addEventListener('blur',clear)
  form.addEventListener('submit',clear)
  input.addEventListener('keydown',e=>{
    if(e.key==='Escape'){e.preventDefault();clear();return}
    if(box.hidden || e.isComposing)return
    if(e.key==='Enter' && active>=0){e.preventDefault();box.children[active].click();return}
    if(!['ArrowDown','ArrowUp'].includes(e.key))return
    e.preventDefault()
    let n=box.children.length
    active=(active<0 && e.key==='ArrowUp')?n-1:(active+n+(e.key==='ArrowDown'?1:-1))%n
    Array.from(box.children).forEach((item,i)=>item.setAttribute('aria-selected',String(i===active)))
    let item=box.children[active]
    input.setAttribute('aria-activedescendant',item.id)
    item.scrollIntoView({block:'nearest'})
  })
  input.addEventListener('input',e=>{
    clear()
    form.elements.canal.value='texto'
    const value=input.value, pos=input.selectionStart
    const q=value.slice(0,pos).match(/#?[\p{L}\p{M}\d_-]{2,}$/u)?.[0]
    if(!q || q.length>80 || e.isComposing)return
    const ticket=seq, start=pos-q.length, end=pos+value.slice(pos).match(/^[\p{L}\p{M}\d_-]*/u)[0].length
    timer=setTimeout(async()=>{
      try{
        pending=new AbortController()
        const response=await fetch('/pesquisa/sugestoes/',{method:'POST',signal:pending.signal,
          body:new URLSearchParams({q,csrfmiddlewaretoken:form.elements.csrfmiddlewaretoken.value})})
        if(!response.ok)return
        const list=await response.json()
        if(ticket!==seq || !list.length || input.value!==value || input.selectionStart!==pos)return
        box.replaceChildren()
        list.forEach(({nome,grupo,url},i)=>{
          const item=document.createElement('div'), label=document.createElement('em')
          item.id=box.id+'-'+i
          item.setAttribute('role','option')
          item.textContent=nome
          label.textContent=grupo
          item.append(label)
          item.onpointerdown=e=>e.preventDefault()
          item.onclick=()=>{
            clear()
            if(url && start===0 && end===value.length){location.assign(url);return}
            if(value.length+nome.length-(end-start)<=500)input.setRangeText(nome,start,end,'end')
            input.focus()
          }
          box.append(item)
        })
        box.hidden=false
        input.setAttribute('aria-expanded','true')
      }catch{if(ticket===seq)clear()}
    },250)
  })
  const mic=form.querySelector('.ditar')
  if(mic && dialog?.showModal){
    mic.hidden=false
    mic.onclick=()=>{clear();openVoice(input)}
  }
}

let session=null, generation=0, recognition, clock
const fallback='Você pode usar o ditado do teclado do celular.'
const errors={
  'not-allowed':'Microfone bloqueado. Confira as permissões do site no navegador.',
  'service-not-allowed':'Serviço de voz bloqueado. Confira as permissões do navegador.',
  'audio-capture':'Microfone indisponível ou ocupado.',
  'no-speech':'Não ouvi sua fala. Quer tentar novamente?',
  'network':'Falha de conexão com o serviço de voz.',
  'language-not-supported':'Português indisponível neste modo.',
  'InvalidStateError':'O serviço de voz está ocupado.'
}
function reset(){
  generation++
  clearTimeout(clock)
  const old=recognition
  recognition=null
  try{old?.abort()}catch{}
}
function closeVoice(){
  if(!session)return
  const {input,start,end}=session
  session=null
  reset()
  dialog.close()
  dialog.querySelector('textarea').value=''
  input.focus({preventScroll:true})
  input.setSelectionRange(start,end)
}
if(dialog){
  dialog.querySelector('#cancelar').onclick=closeVoice
  dialog.addEventListener('close',()=>{if(!dialog.open)closeVoice()})
  dialog.oncancel=e=>{e.preventDefault();closeVoice()}
  window.addEventListener('pagehide',closeVoice)
  document.addEventListener('visibilitychange',()=>{if(document.hidden)closeVoice()})
}
function openVoice(input){
  if(session?.input===input)return
  closeVoice()
  session={input,start:input.selectionStart,end:input.selectionEnd,value:input.value}
  dialog.showModal()
  prepare()
}
function show(state,message,actions={}){
  dialog.dataset.estado=state
  dialog.querySelector('[role=status]').textContent=message
  const field=dialog.querySelector('textarea'), row=dialog.querySelector('.row')
  field.hidden=!['revisao','ouvindo','finalizando'].includes(state)
  field.readOnly=state!=='revisao'
  row.replaceChildren()
  for(const [title,handler] of Object.entries(actions)){
    const button=document.createElement('button')
    button.textContent=title
    if(!row.childElementCount)button.className='btn'
    button.onclick=()=>{if(session && row.contains(button))handler()}
    row.append(button)
  }
  const cancel=dialog.querySelector('#cancelar')
  cancel.textContent=['falha','escolha'].includes(state)?'Continuar digitando':'Cancelar'
  ;(state==='revisao'?field:row.firstChild||cancel).focus()
}
function fail(code){
  reset()
  show('falha',(errors[code]||'Não foi possível iniciar ou concluir o ditado.')+' '+fallback,{'Tentar novamente':prepare})
}
const options={langs:['pt-BR'],processLocally:true}
function alternative(reason=''){
  reset()
  const message=reason+' Não foi possível confirmar o reconhecimento local em português.'
  if(dialog.dataset.modo==='local'){show('falha',message+' '+fallback);return}
  show('escolha',message+' Seu navegador pode enviar o áudio ao serviço de reconhecimento dele. A imobiliária recebe apenas o texto que você confirmar.',{'Usar voz pelo navegador':()=>listen(false)})
}
function engine(){return window.SpeechRecognition || window.webkitSpeechRecognition}
async function prepare(installed=false){
  reset()
  const id=generation, C=engine()
  dialog.querySelector('textarea').value=''
  show('preparando','Verificando reconhecimento em português…')
  if(!window.isSecureContext || !C){show('falha','Voz indisponível neste contexto. '+fallback);return}
  clock=setTimeout(()=>alternative(),12000)
  try{
    if(!C.available || !('processLocally' in new C()))return alternative()
    const status=await C.available(options)
    if(id!==generation)return
    clearTimeout(clock)
    if(status==='available'){
      show('pronto','Ditado local em português. A busca no catálogo usa internet.',{'Começar ditado':()=>listen(true)})
    }else if(status==='downloading'){
      show('escolha','O pacote de português está sendo baixado.',{'Verificar novamente':prepare})
    }else if(status==='downloadable' && C.install && !installed){
      show('escolha','Instalar o pacote de português para ditar neste dispositivo? O download consome dados.',{'Instalar português':async()=>{
        show('preparando','Instalando português…')
        clock=setTimeout(()=>alternative('Instalação não confirmada.'),60000)
        try{
          const ok=await C.install({langs:['pt-BR']})
          if(id===generation)ok?prepare(true):alternative('Instalação não confirmada.')
        }catch{if(id===generation)alternative('Falha na instalação.')}
      }})
    }else alternative()
  }catch{if(id===generation)alternative()}
}
function listen(local){
  reset()
  const id=generation, field=dialog.querySelector('textarea')
  let draft='', final=true, stopping=false
  function finish(){
    if(id!==generation)return
    if(!draft)return fail('no-speech')
    reset()
    const {value,start,end,input}=session
    field.value=[value.slice(0,start),draft,value.slice(end)].join(' ').replace(/\s+/g,' ').trim()
    show('revisao',final?'Revise antes de pesquisar.':'Rascunho parcial. Confira antes de pesquisar.',{
      'Pesquisar':()=>{
        const text=field.value.trim()
        if(!text || text.length>500){
          dialog.querySelector('[role=status]').textContent='Use de 1 a 500 caracteres.'
          field.focus();return
        }
        closeVoice()
        input.value=text
        input.form.elements.canal.value='voz'
        input.form.requestSubmit()
      },'Ditar novamente':prepare
    })
  }
  function stop(){
    if(id!==generation || stopping)return
    stopping=true
    clearTimeout(clock)
    show('finalizando','Concluindo o ditado…')
    clock=setTimeout(finish,3500)
    try{recognition.stop()}catch{finish()}
  }
  try{
    const C=engine(), rec=recognition=new C()
    if(local){
      if(!('processLocally' in rec))return alternative()
      rec.processLocally=true
      if(rec.processLocally!==true)return alternative()
    }
    Object.assign(rec,{lang:'pt-BR',continuous:false,interimResults:true,maxAlternatives:1})
    rec.onstart=()=>{
      if(id!==generation || stopping)return
      clearTimeout(clock)
      show('ouvindo','Estou ouvindo…',{'Parar':stop})
      clock=setTimeout(stop,Number(dialog.dataset.tempo)*1000)
    }
    rec.onresult=e=>{
      if(id!==generation)return
      const parts=Array.from(e.results)
      final=parts.every(p=>p.isFinal)
      field.value=draft=parts.map(p=>p[0].transcript.trim()).join(' ').trim()
    }
    rec.onerror=e=>{
      if(id!==generation)return
      if(local && e.error==='language-not-supported')alternative(errors[e.error])
      else fail(e.error)
    }
    rec.onend=finish
    show('solicitando','Autorize o microfone no navegador para começar.')
    clock=setTimeout(()=>{if(id===generation)fail()},15000)
    rec.start()
  }catch(e){if(id===generation)fail(e.name)}
}

