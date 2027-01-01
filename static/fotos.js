window.addEventListener('load',()=>{
const box=document.querySelector('#fotos-group')
if(!box)return
let files=document.createElement('input')
files.type='file';files.multiple=true;files.accept='image/jpeg,image/png,image/webp'
box.prepend('Adicionar várias fotos ',files)
if(location.pathname.includes('/imovel/')&&location.pathname.includes('/change/')){
 let view=document.createElement('input');view.type='submit';view.name='_visualizar';view.value='Salvar e visualizar'
 document.querySelector('.submit-row').append(view)
}
const form=box.closest('form')
form.addEventListener('submit',e=>{
 if(!files.files.length&&![...box.querySelectorAll('[type=file]')].some(i=>i.files.length))return
 e.preventDefault()
 let req=new XMLHttpRequest(),progress=document.createElement('progress')
 progress.max=100;progress.style='position:fixed;top:0;left:0;width:100%;z-index:9999;height:16px'
 form.prepend(progress)
 req.open('POST',form.action)
 req.upload.onprogress=x=>{if(x.lengthComputable)progress.value=x.loaded*100/x.total}
 req.onerror=()=>{progress.remove();alert('Falha de rede. Tente salvar novamente.')}
 req.onload=()=>{
 if(req.status!==200){req.onerror();return}
 if(req.responseURL!==location.href||!req.responseText.includes('class="errornote"')){location.assign(req.responseURL);return}
 progress.remove()
 let doc=new DOMParser().parseFromString(req.responseText,'text/html')
 alert([...doc.querySelectorAll('.errorlist')].map(x=>x.parentElement.querySelector('label')?.textContent+' '+x.innerText).join('\n')||'Revise o formulário.')
 }
 req.send(new FormData(form,e.submitter))
})
let rows=()=>[...box.querySelectorAll('.inline-related:not(.empty-form)')]
function order(){rows().forEach((r,i)=>r.querySelector('[name$="-ordem"]').value=i+1)}
let dragged
function setup(r){
 r.draggable=true
 r.ondragstart=()=>dragged=r
 r.ondragover=e=>e.preventDefault()
 r.ondrop=e=>{if(dragged){e.preventDefault();r.before(dragged);order()}}
 for(let dir of [-1,1]){
 let b=document.createElement('button');b.type='button';b.textContent=dir<0?'Subir':'Descer'
 b.onclick=()=>{let next=rows()[rows().indexOf(r)+dir];if(next){dir<0?next.before(r):next.after(r);order();b.focus()}}
 r.prepend(b)}
 let f=r.querySelector('[name$="-arquivo"][type=file]')
 f.onchange=()=>{let pic=new Image();pic.width=120;pic.src=URL.createObjectURL(f.files[0]);r.prepend(pic)}
}
rows().forEach(setup)
document.addEventListener('formset:added',e=>{if(box.contains(e.target))setup(e.target)})
files.onchange=()=>{for(let f of files.files){
 if(f.size>12582912){alert(f.name+' supera 12 MB');continue}
 box.querySelector('.add-row a').click()
 let el=rows().at(-1).querySelector('[name$="-arquivo"][type=file]'),dt=new DataTransfer()
 dt.items.add(f);el.files=dt.files;el.onchange()
}order();files.value=''}
})
