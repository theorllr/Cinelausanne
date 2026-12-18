'use strict'
const cinemas=['Pathé Flon','Pathé Les Galeries','Cinémathèque suisse – Capitole','Cinéma Bellevaux','CityClub Pully','Le Cinématographe','Zinéma','Cinétoile Malley Lumière']
const urls=["https://www.pathe.ch/fr/cinemas/cinema-pathe-flon","https://www.pathe.ch/fr/cinemas/cinema-pathe-les-galeries","https://live.cinematheque.ch/","https://www.cinemabellevaux.ch/programme-par-jour","https://cityclubpully.ch/","https://lecinematographe.ch/","https://www.zinema.ch/agenda/","https://www.cinetoile.ch/"]
const externalVenues={0:'PatheFlon',1:'PatheLesGaleries',5:'LeCinematographe'}
const $=id=>document.getElementById(id)
const zone={timeZone:'Europe/Zurich'}
const today=()=>new Date().toLocaleDateString('sv-SE',zone)
const stamp=v=>new Date(v).toLocaleString('fr-CH',{...zone,dateStyle:'short',timeStyle:'short'})
const norm=s=>s.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase().replace(/\s+/g,' ')
const esc=x=>String(x).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;')
const link=(url,label)=>'<a target="_blank" rel="noopener noreferrer" href="'+esc(url)+'">'+esc(label)+' ↗</a>'
let data={},keys=[],day=0,failed=false
$('cinemas').innerHTML=cinemas.map((c,i)=>`<label><input type="checkbox" value="${i}" checked>${c}</label>`).join('')
$('filters').open=!matchMedia('(max-width:650px)').matches
const checks=[...$('cinemas').querySelectorAll('input')]
try{
 const saved=JSON.parse(localStorage.getItem('cine-v3-cinemas'))
 if(Array.isArray(saved))checks.forEach(e=>e.checked=saved.includes(+e.value))
}catch{}
function selectDay(i){
 if(i<0||i>=keys.length)return
 day=i
 dates();render()
 $('dates').querySelector('.active').scrollIntoView({block:'nearest',inline:'nearest'})
}
$('previous').onclick=()=>selectDay(day-7)
$('next').onclick=()=>selectDay(day+7)
function dates(){
 const week=Math.floor(day/7),start=week*7
 const short=i=>new Date(keys[i]+'T12:00Z').toLocaleDateString('fr-CH',{...zone,day:'numeric',month:'short'})
 $('week').innerHTML=Array.from({length:4},(_,i)=>`<option value="${i}">${short(i*7)} – ${short(i*7+6)} ${keys[i*7+6].slice(0,4)}</option>`).join('')
 $('week').value=String(week)
 $('previous').disabled=week===0
 $('next').disabled=week===3
 $('dates').innerHTML=keys.slice(start,start+7).map((k,index)=>{
  const i=start+index,n=data[k]?.rows.length||0
  const d=new Date(k+'T12:00Z')
  return `<button class="${day===i?'active':''}" aria-pressed="${day===i}"><small>${i?d.toLocaleDateString('fr-CH',{...zone,weekday:'short'}):'Aujourd’hui'}</small>${d.toLocaleDateString('fr-CH',{...zone,day:'numeric',month:'short'})}<small>${n?n+' séance'+(n>1?'s':''):'À confirmer'}</small></button>`
 }).join('')
 ;[...$('dates').children].forEach((b,i)=>b.onclick=()=>selectDay(start+i))
}
function render(){
 const list=data[keys[day]]?.rows||[]
 const picked=checks.filter(x=>x.checked).map(x=>+x.value)
 try{localStorage.setItem('cine-v3-cinemas',JSON.stringify(picked))}catch{}
 $('coverage').querySelector('summary').textContent='Consulter les 8 programmes officiels'
 const current=new Date().toLocaleTimeString('fr-CH',{...zone,hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
 const stale=x=>x.stale||Date.now()-Date.parse(x.updated)>7200000
 const covered=new Set(list.map(x=>x.c))
 const extra=picked.filter(c=>externalVenues[c]&&!covered.has(c))
 const label=new Date(keys[day]+'T12:00Z').toLocaleDateString('fr-CH',{...zone,day:'numeric',month:'long'})
 $('external').hidden=!extra.length
 $('external').innerHTML='Horaires du '+label+' sur OutNow<br>'+extra.map(c=>
   link('https://outnow.ch/fr/Programmes-cinema/Lausanne/'+externalVenues[c]+'/'+keys[day]+'/#date',cinemas[c])
 ).join('')+'<small>Ces séances sont consultables séparément, selon les dates publiées. Les autres filtres s’appliquent uniquement à la liste ci-dessous.</small>'
 const last=data[keys[day]]?.updated
 $('status').textContent=(failed?'Chargement impossible. ':'')+(last?'Dernière actualisation le '+stamp(last)+' · '+covered.size+'/8 cinémas affichés.':'Aucun horaire confirmé pour cette date.')+(list.some(stale)?' Certaines séances proviennent d’une sauvegarde ou datent de plus de deux heures.':'')
 $('sources').innerHTML=cinemas.map((name,i)=>link(urls[i],name+(covered.has(i)?'':' · programme officiel'))).join(' ')
 const selected=(id,value)=>$(id).value==='all'||$(id).value===String(value)
 const rows=list.filter(r=>picked.includes(r.c)&&selected('lang',r.audio)&&selected('subs',r.subs)&&selected('year',r.year)&&
  (!$('original').checked||r.original)&&norm(r.name).includes(norm($('search').value))&&
  r.t>=($('from').value||'00:00')&&r.t<=($('to').value||'23:59')&&(!$('future').checked||day>0||r.t>=current))
 const sort=$('sort').value
 rows.sort((a,b)=>(sort==='title'?a.name.localeCompare(b.name,'fr',{sensitivity:'base'}):sort==='rating'?(b.rating??-1)-(a.rating??-1):sort==='desc'?b.t.localeCompare(a.t):0)||a.t.localeCompare(b.t))
 const groups=new Map()
 const filmMode=$('mode').value==='film'
 for(const r of rows){
  const k=filmMode?norm(r.name)+'|'+(r.year||''):r
  if(!groups.has(k))groups.set(k,[])
  groups.get(k).push(r)
 }
 $('count').textContent=rows.length+' séance'+(rows.length===1?'':'s')+(filmMode?' · '+groups.size+' film'+(groups.size===1?'':'s'):'')
 $('results').innerHTML=[...groups.values()].map(g=>{
  const r=g[0],m=r.tmdb
  const poster=/^\/[\w.-]+$/.test(m?.poster_path)?'<img class="poster" alt="" loading="lazy" src="https://image.tmdb.org/t/p/w185'+m.poster_path+'">':''
  const info=[r.year,m&&link('https://www.themoviedb.org/movie/'+Number(m.id),'TMDB'),/^https:\/\/letterboxd\.com\/film\/[\w-]+\/$/.test(r.letterboxd)&&link(r.letterboxd,'Letterboxd'),Number.isFinite(r.rating)&&'Letterboxd '+esc(r.rating)+' / 5'].filter(Boolean).join(' · ')
  const times=g.map(x=>link(/^https:\/\//.test(x.source)?x.source:urls[x.c],[filmMode&&x.t,cinemas[x.c],x.room,x.l||x.audio,'ST '+x.subs,stale(x)&&'À vérifier · '+stamp(x.updated)].filter(Boolean).join(' · '))).join('')
  return `<article class="session ${poster?'':'noimage'}"><div class="time">${esc(r.t)}</div>${poster}<div><div class="film">${esc(r.name)}</div><div class="meta">${info}</div>${m?.overview?'<details><summary>Synopsis</summary>'+esc(m.overview)+'</details>':''}<div class="${filmMode?'group-times':'meta'}">${times}</div></div></article>`
 }).join('')||'<p>'+(extra.length&&picked.every(c=>!covered.has(c))?'Consulte les horaires de la date choisie sur OutNow.':list.length?'Aucune séance ne correspond aux filtres.':'Consulte les programmes officiels ci-dessus.')+'</p>'
}
async function refresh(){
 const start=today()
 if(keys[0]!==start)day=0
 keys=Array.from({length:28},(_,i)=>new Date(Date.parse(start+'T12:00Z')+i*86400000).toISOString().slice(0,10))
 try{
  const res=await fetch('data.json',{cache:'no-store'})
  if(!res.ok)throw Error()
  const json=await res.json()
  if(!json.days)throw Error()
  data=json.days;failed=false
 }catch{failed=true}
 const base=keys.flatMap(k=>data[k]?.rows||[])
 for(const [id,k] of [['lang','audio'],['subs','subs'],['year','year']]){
  const el=$(id),val=el.value
  el.length=1
  const opts=[...new Set(base.map(x=>x[k]).filter(Boolean))].sort(id==='year'?(a,b)=>b-a:undefined)
  opts.forEach(v=>el.add(new Option(v,v)))
  if(opts.map(String).includes(val))el.value=val
 }
 $('credits').hidden=!base.some(x=>x.tmdb)
 const rating=$('sort').querySelector('[value=rating]')
 rating.disabled=!base.some(x=>Number.isFinite(x.rating))
 rating.textContent=rating.disabled?'Note Letterboxd indisponible':'Note Letterboxd'
 dates();render()
}
document.querySelectorAll('input,select').forEach(e=>e.onchange=render)
$('week').onchange=()=>selectDay(7*Number($('week').value)+day%7)
$('search').oninput=render
for(const id of ['all','none'])$(id).onclick=()=>{checks.forEach(e=>e.checked=id==='all');render()}
refresh()
setInterval(()=>{if(today()!==keys[0])refresh();else if($('future').checked)render()},60000)
setInterval(refresh,15*60000)
