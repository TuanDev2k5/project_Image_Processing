const $=s=>document.querySelector(s),side=$('aside'),view=$('article'),error=$('[role=alert]')
const steps=['Căn chỉnh','Phục hồi','Chiều sâu','Tìm ảnh']
const examples=['chelsea.png','coffee.png','astronaut.png']
let stage=0,photos=[],urls=[],aligned,restored,focused,confirmed=false,busy=false
let settings={mode:"auto",glare:75,retinex:40,lift:65,highlights:0,strength:7,x:50,y:50,radius:8,cut:0,detail:65}
let subject='auto',points=[],pointLabel=1
function resetSubject(){subject='auto';points=[];pointLabel=1;focused=null}
const labels={marked:'Nguồn sáng phát hiện',sources:'Mặt nạ nguồn sáng',guard:'Vùng bảo vệ',corrected:'Ngay sau giảm lóa',glare:'Mức giảm lóa theo pixel',full:'Toàn khung',panorama:'Ảnh ghép đã cắt viền',reference:'Tham chiếu',raw:'Trước lọc',ratio:'Sau lọc',inliers:'Inlier',warp:'Sau biến đổi',valid:'Pixel hợp lệ',overlay:'Chồng ảnh',original:'Đầu vào',gaussian:'Gaussian',restored:'Non-local Means',effect:'Hiệu ứng',depth:'Độ sâu · sáng là gần',mask:'Vùng chọn mềm',edge:'Biên chủ thể'}
function escapeText(t){let a=document.createElement('span');a.textContent=t;return a.innerHTML}
function card(url,label,full=false){
 return '<figure class="'+(full?'primary':'')+'"><img alt="'+label+'" src="'+url+'"><figcaption>'+label+(url.startsWith('/')?'<a download href="'+url+'">↓ Tải</a>':'')+'</figcaption></figure>'
}
function renderImages(obj,keys=Object.keys(obj.images),big=''){
 return '<div class="grid">'+keys.map(k=>card(obj.images[k],labels[k.replace(/\d/g,'').replace(/^(crop|error)_/,'')]+(k.match(/\d/)?.[0]?' '+k.slice(-1):''),k===big)).join('')+'</div>'
}
function slider(k,label,min,max){
 return '<label>'+label+'<output>'+settings[k]+'</output><input type="range" id="'+k+'" min="'+min+'" max="'+max+'" value="'+settings[k]+'"></label>'
}
async function api(path,fields){
 let options={}
 if(fields){
  const body=new FormData()
  for(const [k,v] of Object.entries(fields))for(const file of [].concat(v))if(file!=null)body.append(k,file)
  options={method:'POST',body,headers:{'X-Studio':'local'}}
 }
 const res=await fetch('/'+path,options)
 if(!res.headers.get('content-type')?.includes('json'))throw Error('Không nhận được dữ liệu. Kiểm tra máy chủ và giới hạn 64 MB.')
 const j=await res.json()
 if(!res.ok)throw Error(j.error)
 return j
}
async function task(fn){
 if(busy)return
 busy=true;error.hidden=true;$('#progress').hidden=false;document.body.classList.add('busy')
 const btn=$('#run'),title=btn?.textContent
 if(btn)btn.textContent='Đang xử lý…'
 try{await fn()}catch(e){error.textContent=e.message;error.hidden=false;window.scrollTo(0,0)}
 finally{busy=false;$('#progress').hidden=true;document.body.classList.remove('busy');if(btn)btn.textContent=title}
}
function load(files){
 if(!files.length||files.length>3)throw Error('Chọn từ 1 đến 3 ảnh.')
 urls.forEach(u=>URL.revokeObjectURL(u))
 photos=Array.from(files);urls=photos.map(f=>URL.createObjectURL(f))
 aligned=restored=focused=null;confirmed=false;settings.mode='auto';settings.cut=0;resetSubject();draw(0)
}
function draw(n){
 stage=n;error.hidden=true
 $('nav').innerHTML=steps.map((s,i)=>'<button data-i="'+i+'" class="'+(n===i?'active':'')+'" '+((i===1&&!confirmed)||(i===2&&!restored)?'disabled':'')+'><strong>0'+(i+1)+'</strong>'+s+'</button>').join('')
 side.innerHTML='<small>BƯỚC 0'+(n+1)+' / 04</small>'
 if(n===0){
  side.innerHTML+='<h1>Thêm ảnh</h1><p>Chọn một ảnh hoặc ghép 2–3 góc chụp chồng lấp. Với 3 ảnh, ứng dụng tự thử mốc khác nếu cần.</p><label class="drop"><span>↥</span>Kéo thả hoặc chọn ảnh<input id="files" type="file" multiple accept="image/jpeg,image/png,image/webp"><p>JPG, PNG, WebP · tối đa 64 MB</p></label>'+
  (photos.length?'<p>'+photos.map(f=>escapeText(f.name)).join(' · ')+'</p>':'')+
  '<button id="run" '+(!photos.length?'disabled':'')+'>'+(photos.length===1?'Dùng ảnh đơn':'Căn chỉnh ảnh')+' →</button><p>Hoặc thử ảnh mẫu</p><div class="samples">'+examples.map((f,i)=>'<button data-example="'+i+'"><img class="thumb" src="/static/'+f+'" alt="'+f+'"></button>').join('')+'</div>'
  $('#files').onchange=e=>task(()=>load(e.target.files))
  $('.drop').ondragover=e=>e.preventDefault()
  $('.drop').ondrop=e=>{e.preventDefault();task(()=>load(e.dataTransfer.files))}
  if(aligned){
   const failed=aligned.state==='rejected'
   side.insertAdjacentHTML('beforeend','<div class="status '+(failed?'bad':'')+'"><b>'+aligned.state+'</b><br>'+aligned.info+'</div><button id="next">'+(failed?'Dùng ảnh tham chiếu':'Tiếp tục phục hồi')+' →</button>')
   view.innerHTML='<h2>Kết quả căn chỉnh</h2><p>SIFT → lọc tỉ lệ → RANSAC · tối đa 90 đường mỗi hình</p>'+renderImages(aligned,Object.keys(aligned.images).sort((a,b)=>Number(b==='panorama')-Number(a==='panorama')),'panorama')
  }else view.innerHTML='<div class="row"><h2>'+(photos.length?'Ảnh đầu vào':'Không gian làm việc')+'</h2><small>'+(photos.length?photos.length+' ẢNH':'XEM TRƯỚC')+'</small></div>'+(photos.length?'<div class="grid">'+urls.map((url,i)=>card(url,i?'Góc '+(i+1):'Tham chiếu')).join('')+'</div>':'<figure class="hero"><img src="/static/chelsea.png" alt="Chelsea"><span>Ảnh mẫu · Chelsea</span></figure><figcaption>Chọn ảnh mẫu để bắt đầu<button class="light" data-example="0">Thử ảnh này →</button></figcaption>')
 }else if(n===1){
  side.innerHTML+='<h1>Phục hồi ảnh</h1><label>Chế độ<select id="mode"><option value="auto">Tự động theo nội dung</option><option value="light">Cân bằng ánh sáng</option><option value="night">Ảnh thiếu sáng</option><option value="denoise">Chỉ giảm nhiễu</option><option value="deblur">Khôi phục nét</option></select></label><p>Tự động dò quầng đèn, vùng tối, nhiễu và độ nhòe. Chọn Cân bằng ánh sáng để tự chỉnh.</p>'+slider('lift','Nâng sáng vùng tối (%)',0,100)+slider('glare','Giảm quầng và vệt sáng (%)',0,100)+slider('retinex','Retinex và lọc giữ biên (%)',0,100)+slider('highlights','Giảm vùng sáng (%)',0,100)+slider('detail','Khôi phục nét (%)',0,100)+slider('strength','Mức khử nhiễu',1,30)+slider('x','Chi tiết ngang (%)',0,100)+slider('y','Chi tiết dọc (%)',0,100)+'<label>Ảnh sạch đối chiếu (tùy chọn)<input type="file" id="clean"></label><button id="run">Phục hồi ảnh</button>'+(restored?'<button id="next" class="light">Chỉnh chiều sâu →</button>':'')
  $('#mode').value=settings.mode
  const toggle=()=>{
   const mode=$('#mode').value
   $('#lift').parentElement.hidden=!['night','light'].includes(mode)
   $('#glare').parentElement.hidden=$('#retinex').parentElement.hidden=$('#lift').parentElement.hidden
   $('#highlights').parentElement.hidden=mode!=='light'
   $('#strength').parentElement.hidden=!['night','denoise'].includes(mode)
   $('#detail').parentElement.hidden=mode!=='deblur'
  }
  $('#mode').onchange=e=>{settings.mode=e.target.value;toggle()}
  toggle()
  const night=restored?.mode==='night'
  labels.gaussian=(restored?.lift||restored?.highlights)?'Gamma':restored?.detail?'Làm nét cơ bản':'Gaussian'
  const applied=[]
  if(restored?.glare)applied.push('Giảm lóa '+restored.glare+'%')
  if(restored?.retinex)applied.push('Retinex và lọc giữ biên '+restored.retinex+'%')
  if(restored?.strength)applied.push('Giảm nhiễu '+restored.strength)
  if(restored?.detail)applied.push('Khôi phục nét '+restored.detail+'%')
  if(restored?.lift)applied.push('Nâng sáng '+restored.lift+'%')
  if(restored?.highlights)applied.push('Giảm vùng sáng '+restored.highlights+'%')
  labels.restored=applied.length?'Ảnh phục hồi':'Giữ nguyên ảnh'
  view.innerHTML=restored?'<p class="status">'+(applied.join(' · ')||'Giữ nguyên ảnh vì mức xử lý bằng 0')+' · Độ sáng trung bình '+restored.before+' → '+restored.after+' / 255</p><div class="row"><h2>So sánh toàn ảnh</h2><button class="light" id="compare">Trước và sau</button></div>'+renderImages(restored,['original','gaussian','restored'])+'<h2>Cùng vùng chi tiết</h2>'+renderImages(restored,['crop_original','crop_gaussian','crop_restored'])+(restored.images.error_original?'<h2>Sai khác tuyệt đối với ảnh sạch</h2>'+renderImages(restored,['error_original','error_gaussian','error_restored']):''):card(aligned.images.panorama||aligned.images.reference,'Ảnh đầu vào')
  if(restored?.images.glare){
   view.insertAdjacentHTML('beforeend','<h2>Kiểm tra vùng giảm lóa</h2><p>Viền xanh đánh dấu các cụm nguồn sáng. Vệt sáng có thể kéo dài ngoài viền. Vùng trắng trên bản đồ bảo vệ không được tăng sáng trở lại.</p>'+renderImages(restored,['marked','sources','glare','guard'])+'<h2>So sánh sau khi nâng sáng</h2>'+renderImages(restored,['corrected','restored']))
  }else if(restored&&['night','light'].includes(settings.mode)&&settings.glare){
   view.insertAdjacentHTML('beforeend','<p>Không tìm thấy nguồn sáng gây lóa đủ rõ để áp dụng bộ lọc.</p>')
  }
 }else if(n===2){
  const clicks=subject==='points'
  const selector='<label>Chọn chủ thể<select id="subject"><option value="auto">Tự động · IS-Net</option><option value="points">Bấm vào vật thể · MobileSAM</option><option value="depth">Theo độ gần</option></select></label>'
  const controls=clicks?'<p>Bấm bên trong chủ thể trên ảnh. Thêm điểm giữ nếu thiếu chi tiết hoặc loại vùng nền bị chọn nhầm.</p><div class="row"><button id="keep" class="'+(pointLabel?'':'light')+'">+ Giữ</button><button id="omit" class="'+(pointLabel?'light':'')+'" '+(!points.length?'disabled':'')+'>− Loại</button></div><button class="light" id="undo" '+(!points.length?'disabled':'')+'>Hoàn tác điểm ('+points.length+'/16)</button>':'<p>Kiểm tra vùng chọn và biên. Nếu chọn nhầm, hãy chuyển sang bấm vào vật thể.</p>'
  side.innerHTML+='<h1>Làm nổi chủ thể</h1>'+selector+controls+slider('radius','Độ mờ',0,20)+(subject==='depth'?slider('cut','Ngưỡng gần (0 = tự động)',0,99):'')+'<button id="run" '+(clicks&&!points.length?'disabled':'')+'>Áp dụng hiệu ứng</button>'+(focused?'<label><input style="width:auto" type="checkbox" id="extra"> Lập chỉ mục cả ảnh hiệu ứng</label><button id="next" class="light">Lưu và tìm ảnh →</button>':'')
  $('#subject').value=subject
  $('#subject').onchange=e=>{subject=e.target.value;focused=null;draw(2)}
  const msg={auto:'IS-Net · Chủ thể tự động',points:'MobileSAM · Theo điểm đã chọn',depth:'Ngưỡng gần '+focused?.cut+'%',fallback:'Không tách được chủ thể rõ ràng. Đang dùng độ sâu. Bạn có thể bấm chọn vật thể.'}
  const pick=clicks?'<div class="pick"><img id="target" alt="Chọn chủ thể" src="'+restored.images.restored+'">'+points.map(([x,y,l])=>'<i style="left:'+x*100+'%;top:'+y*100+'%;background:'+(l?'#038755':'#d82840')+'">'+(l?'+':'−')+'</i>').join('')+'</div>':''
  view.innerHTML=pick+(focused?'<p class="status">'+msg[focused.method]+'</p>'+renderImages(focused,['effect','depth','mask','edge'],'effect'):clicks?'':card(restored.images.restored,'Ảnh phục hồi'))
  if(focused&&clicks)$('article .status').scrollIntoView({block:'nearest'})
 }else{
  side.innerHTML+='<h1>Tìm theo mô tả</h1><p>Nhập câu tiếng Anh. Điểm cosine càng cao, ảnh càng gần mô tả.</p><input type="text" id="query" placeholder="A boat on the water" aria-label="Mô tả"><button id="run">Tìm ảnh</button><button class="light" id="all">Xem tất cả</button><a href="/export" download>↓ Xuất bộ sưu tập ZIP</a><button class="light" id="rebuild">Dựng lại chỉ mục</button>'
  $('#query').onkeydown=e=>{if(e.key==='Enter')$('#run').click()}
  view.innerHTML=''
 }
 if(!(n===2&&focused&&subject==='points'))window.scrollTo(0,0)
}
async function search(q){
 const {items}=await api('search'+(q===undefined?'':'?q='+encodeURIComponent(q)))
 view.innerHTML='<h2>'+ (q?'Kết quả':'Bộ sưu tập')+' · '+items.length+'</h2>'+(items.length?'<div class="grid">'+items.map((t,i)=>card(t.url,'#'+(i+1)+' · '+(t.name.endsWith('_effect.png')?'Hiệu ứng':'Phục hồi')+(t.score==null?'':' · '+t.score.toFixed(4)))).join('')+'</div>':'<p>Chưa có ảnh. Hoàn tất bước chiều sâu để lưu vào bộ sưu tập.</p>')
}
document.oninput=e=>{const t=e.target;if(t.type==='range'){settings[t.id]=+t.value;t.previousElementSibling.value=t.value}}
document.onclick=e=>{
 const b=e.target.closest('button')
 if(!b){
  if(e.target.id==='target'){
   const r=e.target.getBoundingClientRect()
   if(!r.width||!r.height||points.length>=16)return
   points.push([Math.min(1,Math.max(0,(e.clientX-r.left)/r.width)),Math.min(1,Math.max(0,(e.clientY-r.top)/r.height)),pointLabel])
   focused=null;draw(2);return
  }
  if(e.target.matches('article img')){$('dialog img').src=e.target.src;$('dialog').showModal()}
  return
 }
 task(async()=>{
  if(b.id==='compare'){
   const box=document.createElement('dialog')
   box.id='comparison'
   box.innerHTML='<button>Đóng ×</button><div class="pair"><figure><h2>Trước phục hồi</h2><img alt="Trước"></figure><figure><h2>Sau phục hồi</h2><img alt="Sau"></figure></div>'
   const [before,after]=box.querySelectorAll('img')
   before.src=restored.images.original
   after.src=restored.images.restored
   box.querySelector('button').onclick=()=>box.close()
   box.onclose=()=>box.remove()
   document.body.append(box)
   box.showModal()
  }else if(['keep','omit','undo'].includes(b.id)){
   if(b.id==='undo'){points.pop();focused=null}
   pointLabel=b.id==='omit'?0:1
   draw(2)
  }else if(b.dataset.example!=null){
   const f=examples[b.dataset.example],r=await fetch('/static/'+f)
   if(!r.ok)throw Error('Chạy setup.cmd để tải ảnh mẫu.')
   load([new File([await r.blob()],f)])
  }else if(b.dataset.i!=null||b.id==='library'){draw(+(b.dataset.i??3));if(stage===3)await search()}
  else if(b.id==='run'){
   if(stage===0){aligned=await api('align',{photos});confirmed=aligned.state!=='rejected';restored=focused=null;draw(0)}
   else if(stage===1){restored=await api('restore',{id:aligned.id,reference:'yes',...settings,clean:$('#clean').files[0]});resetSubject();draw(1)}
   else if(stage===2){focused=await api('focus',{id:restored.id,...settings,subject,points:JSON.stringify(points)});draw(2);if(subject==='points')$('article .status').scrollIntoView({block:'start'})}
   else await search($('#query').value)
  }else if(b.id==='next'){
   if(stage===0)confirmed=true
   if(stage===2){
    await api('archive',{id:restored.id})
    if($('#extra').checked)await api('archive',{id:focused.id,kind:'effect'})
   }
   draw(stage+1);if(stage===3)await search()
  }else if(b.id==='all'){draw(3);await search()}
  else if(b.id==='rebuild'){await api('rebuild',{});await search();view.insertAdjacentHTML('afterbegin','<p class="status">Đã dựng lại chỉ mục</p>')}
 })
}
draw(0)
api('status').then(s=>{
 const missing=Object.keys(s).filter(k=>!s[k])
 $('#models').textContent=missing.length?'Thiếu '+missing.join(', ')+' · chạy setup.cmd':'Độ sâu, tách chủ thể và CLIP sẵn sàng'
 if(missing.length)$('#models').className='bad'
}).catch(()=>$('#models').textContent='Không kết nối được máy chủ')

