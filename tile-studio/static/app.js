'use strict'
const $=id=>document.getElementById(id), canvas=$('board'), ctx=canvas.getContext('2d')
let doc=null, ix=0, photo, drag=null, adding=false, historyList=[], list=[], dirty=false, saveTimer, revision=0, pending=Promise.resolve(), busy=false
const current=()=>doc?.boxes[ix]
const message=t=>$('msg').textContent=t
async function api(path,data,group){
 const headers={'X-Editor':'tile-studio'}
 if(group)headers['X-Group']=encodeURIComponent(group)
 const res=await fetch(path,data===undefined?{}:{method:'POST',headers,body:data instanceof Blob?data:JSON.stringify(data)})
 const result=await res.json()
 if(!res.ok)throw Error(result.error||'保存できませんでした')
 return result
}
function report(e){message(e.message||String(e))}
window.onunhandledrejection=e=>report(e.reason)
function tileImg(t){let img=new Image();img.src='/tiles/'+t+'.png';img.alt=t;return img}
async function refresh(){
 const s=await api('/summary')
 list=s.items
 $('queue').replaceChildren(...list.map((r,i)=>new Option((i+1)+'  '+r.group+'  '+(r.ready?'✓ ': '')+r.done+'/'+r.total,r.id)))
 $('queue').value=doc?.id||''
 $('count').textContent='完了 '+list.filter(r=>r.ready).length+' / '+list.length+' 画像'
 $('stats').replaceChildren(...s.tiles.map(t=>{
   const el=document.createElement('span');el.append(tileImg(t),t+'  '+(s.counts[t]||0));return el
 }))
 if(!$('palette').childElementCount){
   s.zones.forEach((name,i)=>$('zone').add(new Option(name,i)))
   for(let t of s.tiles){
     const b=document.createElement('button')
     b.dataset.tile=t;b.append(tileImg(t),t);b.title=t;b.onclick=()=>confirmTile(t)
     if(t==='5mr')b.style.gridColumnStart=1
     $('palette').append(b)
   }
 }
}
async function persist(){
 clearTimeout(saveTimer)
 if(!doc||!dirty||doc.demo)return
 const copy=structuredClone(doc), rev=revision
 pending=pending.catch(()=>{}).then(()=>api('/save',copy))
 try{
   await pending
   if(rev===revision){dirty=false;statusLine();await refresh()}
 }catch(e){message('保存できません　'+e.message);throw e}
}
function edited(complete=false){
 doc.ready=complete;dirty=!doc.demo;revision++
 clearTimeout(saveTimer)
 if(dirty&&!complete)saveTimer=setTimeout(()=>persist().catch(report),650)
 render()
}
function checkpoint(){
 historyList.push({boxes:structuredClone(doc.boxes),ix})
 if(historyList.length>60)historyList.shift()
}
async function openImage(key){
 if(!key)return
 await persist()
 const r=await api('/record/'+key)
 const img=new Image();img.src=r.demo?'/demo.png':'/image/'+key;await img.decode()
 doc=r;photo=img;ix=Math.max(0,r.boxes.findIndex(b=>!b.ok));historyList=[];adding=false;dirty=false
 if(!r.demo)$('group').value=doc.group;$('queue').value=key
 $('blank').hidden=true;canvas.style.display='block'
 canvas.width=r.w;canvas.height=r.h
 message('');render()
}
async function ingest(files,practice=false){
 if(busy||!files.length)return
 busy=true
 try{
   const group=practice?'練習':$('group').value.trim()
   if(!group)throw Error('牌譜名を入力してください')
   const items=[]
   for(let f of files){
     message('画像を読み込み中 '+(items.length+1)+' / '+files.length)
     items.push(await api('/import',f,group))
   }
   await refresh();await openImage(items[0].id)
   message(doc.demo?'練習モード。合成画像は学習データから除外されます。':items.length+'枚を読み込みました。重複 '+items.filter(i=>i.duplicate).length+'枚は保存済みの内容を使用します。')
 }finally{busy=false}
}
$('demo').onclick=()=>openImage('demo')
$('regroup').onclick=async()=>{
 if(!doc||doc.demo)return message('画像を追加してから変更してください。')
 const name=$('group').value.trim()
 if(!name)return message('牌譜名を入力してください。')
 doc.group=name;edited(doc.ready);await persist();message('この画像の牌譜名を変更しました。')
}
$('files').onchange=e=>{ingest([...e.target.files]);e.target.value=''}
document.onpaste=e=>{const images=[...e.clipboardData.files].filter(f=>f.type.startsWith('image/'));if(images.length){e.preventDefault();ingest(images)}}
document.ondragover=e=>e.preventDefault()
document.ondrop=e=>{e.preventDefault();ingest([...e.dataTransfer.files].filter(f=>f.type.startsWith('image/')))}
$('queue').onchange=e=>openImage(e.target.value)
function step(n){const i=list.findIndex(r=>r.id===doc?.id);return openImage(list[i+n]?.id)}
$('next').onclick=()=>step(1);$('prev').onclick=()=>step(-1)
$('zoom').onchange=()=>{canvas.style.width=100*Number($('zoom').value)+'%';draw()}
function paint(box,out){
 const c=out.getContext('2d'),w=out.width,h=out.height
 c.clearRect(0,0,w,h)
 if(!box)return
 c.save();c.translate(w/2,h/2);c.rotate(box.rot*Math.PI/2)
 const a=box.rot%2?h:w,b=box.rot%2?w:h
 c.drawImage(photo,box.x,box.y,box.w,box.h,-a/2,-b/2,a,b);c.restore()
}
function ratio(){return canvas.width/canvas.getBoundingClientRect().width}
function draw(){
 if(!doc)return
 ctx.drawImage(photo,0,0)
 const s=ratio()
 function rect(b,color){
   ctx.strokeStyle=color;ctx.lineWidth=s*1.6
   ctx.strokeRect(b.x,b.y,b.w,b.h)
 }
 doc.boxes.forEach(b=>rect(b,b.ok?'#38e0a7':'#ffbe65'))
 const b=current()
 if(b){
   rect(b,'#fff');ctx.fillStyle='#fff'
   for(let x of [b.x,b.x+b.w])for(let y of [b.y,b.y+b.h])ctx.fillRect(x-3*s,y-3*s,6*s,6*s)
 }
 if(drag?.preview)rect(drag.preview,'#71dbff')
 paint(b,$('crop'))
}
function statusLine(){
 const done=doc?.boxes.filter(b=>b.ok).length||0
 $('state').textContent=doc?done+' / '+doc.boxes.length+' 牌　'+(doc.demo?'練習':dirty?'保存待ち':doc.ready?'確認完了':'下書き'):''
 $('finish').disabled=!done||done!==doc?.boxes.length
 $('save').disabled=!doc||doc.demo
}
function render(){
 draw();statusLine()
 const b=current()
 $('heading').textContent=b?'枠 '+(ix+1)+'　'+b.tile+'　'+(b.ok?'確定済み':'仮ラベル'):'枠を選択してください'
 $('zone').value=b?.zone??0
 $('add').textContent=adding?'追加をやめる':'枠を追加'
 $('undo').disabled=!historyList.length
 for(let id of ['zone','ccw','cw','confirm','del'])$(id).disabled=!b
 if(b?.tile==='?')$('confirm').disabled=true
 for(let btn of $('palette').children){btn.disabled=!b;btn.classList.toggle('active',btn.dataset.tile===b?.tile)}
 const bar=$('thumbs')
 const pos=bar.scrollLeft
 bar.replaceChildren(...(doc?.boxes||[]).map((box,i)=>{
   const el=document.createElement('button'),img=document.createElement('canvas')
   img.width=48;img.height=66;paint(box,img);el.append(img,box.tile)
   el.className=(i===ix?'sel ':'')+(box.ok?'ok':'')
   el.onclick=()=>{ix=i;render()};return el
 }))
 bar.scrollLeft=pos
 let t=bar.children[ix]
 if(t){
   let r=t.getBoundingClientRect(),p=bar.getBoundingClientRect()
   if(r.right>p.right||r.left<p.left)bar.scrollLeft+=r.left-p.left-p.width/2
 }
}
function confirmTile(t){
 const b=current();if(!b||t==='?')return
 checkpoint();b.tile=t;b.ok=true
 let n=doc.boxes.findIndex((x,j)=>j>ix&&!x.ok)
 if(n<0)n=doc.boxes.findIndex(x=>!x.ok)
 if(n>=0)ix=n
 edited()
}
$('confirm').onclick=()=>confirmTile(current()?.tile)
$('undo').onclick=()=>{if(historyList.length){let p=historyList.pop();doc.boxes=p.boxes;ix=p.ix;edited()}}
$('del').onclick=()=>{if(current()){checkpoint();doc.boxes.splice(ix,1);ix=Math.max(0,Math.min(ix,doc.boxes.length-1));edited()}}
function rotate(n){if(current()){checkpoint();current().rot=(current().rot+n)%4;current().ok=false;edited()}}
$('cw').onclick=()=>rotate(1);$('ccw').onclick=()=>rotate(3)
$('zone').onchange=e=>{checkpoint();current().zone=+e.target.value;current().ok=false;edited()}
$('add').onclick=()=>{adding=!adding;render()}
$('split').onchange=()=>{adding=true;render()}
const clamp=(n,a,b)=>Math.max(a,Math.min(n,b))
function point(e){
 const r=canvas.getBoundingClientRect(),s=ratio()
 return [clamp(Math.round((e.clientX-r.left)*s),0,doc.w),clamp(Math.round((e.clientY-r.top)*s),0,doc.h)]
}
canvas.onpointerdown=e=>{
 if(drag||e.button!==0)return
 const [x,y]=point(e),margin=ratio()*5
 canvas.setPointerCapture(e.pointerId)
 const b=current()
 if(!adding&&b){
   for(let dx of [0,1])for(let dy of [0,1]){
     if(Math.abs(x-b.x-dx*b.w)<margin&&Math.abs(y-b.y-dy*b.h)<margin){
       drag={mode:'resize',x:b.x+(1-dx)*b.w,y:b.y+(1-dy)*b.h};return
     }
   }
 }
 let hit=adding?-1:doc.boxes.findLastIndex(b=>x>=b.x&&y>=b.y&&x<=b.x+b.w&&y<=b.y+b.h)
 if(hit>=0){ix=hit;drag={mode:'move',x,y};render()}
 else drag={mode:'new',x,y}
}
canvas.onpointermove=e=>{
 if(!drag)return
 const [x,y]=point(e),d=drag,b=current()
 if(d.mode==='move'){
   d.preview={...b,x:clamp(b.x+x-d.x,0,doc.w-b.w),y:clamp(b.y+y-d.y,0,doc.h-b.h)}
 }else d.preview={x:Math.min(x,d.x),y:Math.min(y,d.y),w:Math.abs(x-d.x),h:Math.abs(y-d.y)}
 draw()
}
canvas.onpointercancel=()=>{drag=null;draw()}
canvas.onpointerup=()=>{
 if(!drag)return
 const d=drag,b=d.preview;drag=null
 if(!b||Math.min(b.w,b.h)<5){draw();return}
 if(d.mode==='new'){
   const split=+$('split').value,n=Math.abs(split),axis=split>0?'x':'y',span=split>0?'w':'h'
   if(b[span]<5*n||doc.boxes.length+n>200){message('枠の数または大きさを確認してください');draw();return}
   checkpoint();ix=doc.boxes.length
   for(let j=0;j<n;j++){
     const start=Math.round(b[span]*j/n),end=Math.round(b[span]*(j+1)/n)
     doc.boxes.push({...b,[axis]:b[axis]+start,[span]:end-start,rot:0,zone:b.y>doc.h*.77?0:7,tile:'?',ok:false,manual:true})
   }
   adding=false;$('split').value='1'
 }else{
   if(d.mode==='move'&&b.x===current().x&&b.y===current().y){draw();return}
   checkpoint();Object.assign(current(),b,{ok:false})
 }
 edited()
}
$('save').onclick=async()=>{await persist();message('下書きを保存しました')}
$('finish').onclick=async()=>{
 if(!doc||$('finish').disabled)return
 if(doc.demo){message('練習完了。牌譜名を入力し、本物のスクショを追加してください。');return}
 try{edited(true);await persist();message('確認完了。学習用の書き出し対象に追加しました。')}
 catch(e){doc.ready=false;statusLine();report(e)}
}
$('export').onclick=async()=>{
 await persist();message('書き出し中…')
 const s=await api('/export',{})
 message(s.folder+' に '+s.images+'画像・'+s.tiles+'牌を保存。'+(s.validation.length?'検証用　'+s.validation.join('、'):'検証用に別の牌譜も追加してください。'))
}
window.onbeforeunload=e=>{if(dirty){e.preventDefault();e.returnValue=true}}
window.onkeydown=e=>{
 if(e.ctrlKey&&e.key.toLowerCase()==='s'){e.preventDefault();$('save').click();return}
 if(!doc||drag||['INPUT','SELECT','TEXTAREA'].includes(e.target.tagName))return
 if(e.key==='Enter'&&!['export','demo','finish','save'].includes(e.target.id)){e.preventDefault();$('confirm').click()}
 if(e.key==='Delete')$('del').click()
 if(e.key.toLowerCase()==='r'&&!e.ctrlKey)rotate(1)
 if(e.ctrlKey&&e.key.toLowerCase()==='z'){e.preventDefault();$('undo').click()}
 if(e.key.startsWith('Arrow')&&doc.boxes.length){e.preventDefault();ix=clamp(ix+(e.key==='ArrowLeft'?-1:1),0,doc.boxes.length-1);render()}
}
window.onresize=draw
refresh().then(()=>list.length?openImage(list.at(-1).id):render())
