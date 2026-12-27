const $=s=>document.querySelector(s),RAD=Math.PI/180,ROUNDS=5;
const store={get(k,d){try{const v=JSON.parse(localStorage.getItem('az.'+k));return v===null?d:v}catch(e){return d}},set(k,v){try{localStorage.setItem('az.'+k,JSON.stringify(v))}catch(e){}}};
const REG={P:{n:'Pasaule',s:2000,r:[100,500,1500],b:[[-168,-56],[179,74]]},E:{n:'Eiropa',s:700,r:[50,200,600],b:[[-24,35],[42,71]],f:c=>CO[c]&&CO[c].k==='Europe'||c==='CY'},
 A:{n:'Amerikas',s:1500,r:[100,400,1200],b:[[-168,-56],[-34,72]],f:c=>CO[c]&&/America/.test(CO[c].k)},Z:{n:'Āzija un Okeānija',s:1500,r:[100,400,1200],b:[[26,-48],[180,56]],f:c=>CO[c]&&/Asia|Oceania/.test(CO[c].k)},
 B:{n:'Baltija',s:150,r:[10,40,120],b:[[20.6,53.8],[28.4,59.8]],f:c=>['LV','LT','EE'].includes(c),flat:1},L:{n:'Latvija',s:80,r:[5,20,60],b:[[20.8,55.6],[28.3,58.1]],f:c=>c==='LV',flat:1}};
const MOVE=[['Brīva','Var iet un griezties'],['Stāvi','Var tikai griezties'],['Kadrs','Skats nekustas']],TIME=[[0,'Nav'],[30,'30 s'],[120,'2 min'],[300,'5 min']],SRC=['360°','360° + foto','Google'];
const RB=[500,250,100],MISS=150,MAXR=1500;
let POOL=[],CO={},set=Object.assign({r:'P',m:0,t:0,s:0},store.get('set',{})),G=null,gm={},timer=0,picked=null,ring=-1,fmap=null;
const esc=s=>String(s==null?'':s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const flag=c=>/^[A-Z]{2}$/.test(c||'')&&c!=='XK'?String.fromCodePoint(...[...c].map(x=>127397+x.charCodeAt())):'🏳';
const nf=n=>Math.round(n).toString().replace(/\B(?=(\d{3})+$)/g,'\u00a0');
const km=d=>d<1?nf(d*1000)+' m':d<100?d.toFixed(1).replace('.',',')+' km':nf(d)+' km';
const hav=(a,b)=>{const x=Math.sin((b[1]-a[1])*RAD/2)**2+Math.cos(a[1]*RAD)*Math.cos(b[1]*RAD)*Math.sin((b[0]-a[0])*RAD/2)**2;return 12742*Math.asin(Math.min(1,Math.sqrt(x)))};
function toast(t){const e=$('#toast');e.textContent=t;e.classList.add('on');clearTimeout(toast.t);toast.t=setTimeout(()=>e.classList.remove('on'),2600)}
function rng(s){let h=2166136261;for(const c of s)h=Math.imul(h^c.charCodeAt(0),16777619);return()=>{h=h+0x6D2B79F5|0;let t=Math.imul(h^h>>>15,1|h);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296}}
const inPoly=(p,rs)=>{let c=false;for(const r of rs)for(let i=0,j=r.length-1;i<r.length;j=i++)if((r[i][1]>p[1])!==(r[j][1]>p[1])&&p[0]<(r[j][0]-r[i][0])*(p[1]-r[i][1])/(r[j][1]-r[i][1])+r[i][0])c=!c;return c};
const countryAt=ll=>{for(const c in CO)if(CO[c].p.some(q=>inPoly(ll,q)))return c;return null};
const rand4=()=>Array.from({length:4},()=>'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'[Math.random()*32|0]).join('');
const mkCode=(o,x)=>o.r+o.m+o.t+o.s+'-'+x;
function parse(c){const m=/^([PEAZBL])([0-2])([0-3])([0-2])-?([A-Z0-9]{4})$/.exec(c.trim().toUpperCase());return m&&{r:m[1],m:+m[2],t:+m[3],s:+m[4],x:m[5]}}

/* ---------- home ---------- */
function seg(el,items,val,on){el.setAttribute('role','radiogroup');el.innerHTML='';items.forEach(([v,l])=>{const b=document.createElement('button');b.type='button';b.textContent=l;b.setAttribute('role','radio');b.setAttribute('aria-checked',v===val);b.onclick=()=>on(v);el.append(b)})}
function home(){const up=(k,v)=>{set[k]=v;store.set('set',set);home()};
 seg($('#regions'),Object.entries(REG).map(([k,r])=>[k,r.n]),set.r,v=>up('r',v));seg($('#segMove'),MOVE.map((x,i)=>[i,x[0]]),set.m,v=>up('m',v));seg($('#segTime'),TIME.map((x,i)=>[i,x[1]]),set.t,v=>up('t',v));
 seg($('#segSrc'),SRC.map((x,i)=>[i,x]),set.s,v=>{if(v===2&&!store.get('gkey',''))return settings();up('s',v)});
 const fl=REG[set.r].flat&&set.s!==2;$('#regionNote').textContent=fl?'Baltijā atvērtu 360° skatu vēl nav, tāpēc šeit ir parastas ceļu un ielu fotogrāfijas. Ar Google ir pilni 360° skati.':'';$('#regionNote').hidden=!fl;
 $('#srcNote').textContent=MOVE[set.m][1]+'. '+['Atvērtie Panoramax 360° skati.','Vairāk valstu, bet daļa vietu ir parastas fotogrāfijas.','Google Street View ar tavu atslēgu.'][set.s];
 const h=store.get('best',{}),ks=Object.keys(h).filter(k=>REG[k]);$('#bestBox').innerHTML=ks.length?'<h2>Rekordi</h2><table><tr><th>Teritorija</th><th>Spēles</th><th>Labākais</th></tr>'+ks.map(k=>`<tr><td>${REG[k].n}</td><td>${h[k].n}</td><td>${nf(h[k].b)}</td></tr>`).join('')+'</table>':''}
function screen(n){$('#home').hidden=n!=='home';$('#game').hidden=n!=='game';$('#final').hidden=n!=='final';scrollTo(0,0);if(n==='home')home()}
function dialog(html){const d=$('#dlg');d.innerHTML=html;d.showModal();d.querySelectorAll('[data-x]').forEach(b=>b.onclick=()=>d.close());return d}
function rules(){dialog(`<h2>Kā spēlēt</h2><ol><li>Tevi nomet nezināmā vietā. Velc ar pirkstu, lai paskatītos apkārt, un pieskaries rozā bultām uz zemes, lai ietu.</li><li>Atver karti un ieliec punktu tur, kur, tavuprāt, atrodies.</li><li>Izvēlies drošības apli. Jo mazāks aplis, jo lielāks bonuss, ja īstā vieta ir tajā iekšā.</li></ol><p><b>Punkti:</b> līdz 1000 par attālumu. Aplis dod +500, +250 vai +100. Ja vieta ir ārpus apļa, zaudē ${MISS}. Bez apļa riska nav.</p><p>Spēlē ir ${ROUNDS} raundi. Ar maršruta kodu cits telefons dabū tās pašas vietas.</p><button class="primary" data-x style="width:100%">Skaidrs</button>`)}
function settings(){const k=store.get('gkey',''),host=location.origin+'/*';const d=dialog(`<h2>Google Maps</h2><p>Ar savu API atslēgu spēle izmanto Google Street View un Google karti. Atslēga paliek tikai šajā ierīcē.</p><ol><li>Atver <b>console.cloud.google.com</b>, izveido projektu un ieslēdz norēķinus.</li><li>Ieslēdz <b>Maps JavaScript API</b>.</li><li>Izveido API atslēgu un ierobežo to vietnei:<br><code style="word-break:break-all">${esc(host)}</code></li><li>Uzliec dienas limitu sadaļā Quotas, lai negaidīti nerastos izmaksas.</li></ol><label>API atslēga<input id="gk" type="password" autocomplete="off" placeholder="${k?'Atslēga ir saglabāta':'Ielīmē šeit'}"></label><div class="pair"><button data-x>Aizvērt</button>${k?'<button id="gdel">Dzēst atslēgu</button>':''}<button class="primary" id="gsave">Saglabāt</button></div>`);
 $('#gsave').onclick=()=>{const v=$('#gk').value.trim();if(!v)return toast('Ielīmē atslēgu');store.set('gkey',v);set.s=2;store.set('set',set);d.close();if(GG.failed())location.reload();home();toast('Google režīms ieslēgts')};
 if(k)$('#gdel').onclick=()=>{store.set('gkey','');if(set.s===2)set.s=0;store.set('set',set);d.close();home();toast('Atslēga izdzēsta')}}

/* ---------- picking places: the same code gives the same places ---------- */
function* spots(cfg,rd){const R=REG[cfg.r],r=rng(mkCode(cfg,cfg.x)+rd),ok=c=>!R.f||R.f(c);const by={};
 for(const p of POOL){if(!ok(p[4]))continue;if(!R.flat&&!p[5]&&cfg.s!==1)continue;(by[p[4]]=by[p[4]]||[]).push(p)}
 const cs=Object.keys(by);for(;;){const free=cs.filter(c=>!G.used.has(c)),u=free.length>=ROUNDS?free:cs;const w=u.map(c=>Math.sqrt(Math.min(40,by[c].length)));let t=r()*w.reduce((a,b)=>a+b,0),i=0;while(i<u.length-1&&(t-=w[i])>0)i++;const l=by[u[i]];yield l[r()*l.length|0]}}
function randomIn(c,r){const ps=CO[c].p,ar=ps.map(q=>{let a=0;const o=q[0];for(let i=1;i<o.length;i++)a+=(o[i-1][0]-o[i][0])*(o[i-1][1]+o[i][1]);return Math.abs(a)});let t=r()*ar.reduce((a,b)=>a+b,0),i=0;while(i<ps.length-1&&(t-=ar[i])>0)i++;const o=ps[i][0],xs=o.map(p=>p[0]),ys=o.map(p=>p[1]),x0=Math.min(...xs),x1=Math.max(...xs),y0=Math.min(...ys),y1=Math.max(...ys);for(let k=0;k<200;k++){const p=[x0+r()*(x1-x0),y0+r()*(y1-y0)];if(inPoly(p,ps[i]))return p}return o[0]}
async function findPlace(rd,alive){const c=G.cfg;
 if(c.s===2){const r=rng(mkCode(c,c.x)+rd),cs=GG.COUNTRIES.filter(k=>CO[k]&&(!REG[c.r].f||REG[c.r].f(k)));for(let i=0;i<40&&alive();i++){const free=cs.filter(k=>!G.used.has(k)),u=free.length>=ROUNDS?free:cs,k=u[r()*u.length|0],l=await GG.find(randomIn(k,r),REG[c.r].flat?5000:40000);if(!l)continue;const cc=countryAt(l.ll)||k;G.used.add(cc);GG.show(l);return{ll:l.ll,cc,google:1,date:l.date,name:l.name}}throw Error('Google neatrada vietu')}
 let n=0;for(const p of spots(c,rd)){if(!alive())return;if(n++>=12)throw Error('Neizdevās ielādēt skatus');try{const f=await Pano.load(p[1],p[0]);const q=f.properties,pr=(f.providers||[]).filter(x=>(x.roles||[]).includes('producer')).pop();G.used.add(p[4]);return{ll:f.geometry.coordinates.slice(0,2),cc:p[4],date:(q.datetime||'').slice(0,10),by:q['geovisio:producer']||(pr&&pr.name)||'Panoramax',lic:q.license||''}}catch(e){if(!alive())return}}}

/* ---------- game ---------- */
const view=()=>G.cfg.s===2?GG:Pano;const map=()=>gm[G.cfg.s===2?'g':'o'];
const cbs={heading:tape,steps(s){$('#steps').hidden=!s||(!s.b&&!s.f);if(s){$('#stepB').disabled=!s.b;$('#stepF').disabled=!s.f}},busy(b){document.body.style.cursor=b?'progress':''},fail(){toast('Tālāk skats neielādējās')},auth(){if(G&&G.cfg.s===2){leave();toast('Google noraidīja atslēgu. Pārbaudi iestatījumus.')}}};
function tape(h,w){const c=$('#tape'),d=Math.min(2,devicePixelRatio||1),W=c.clientWidth,H=c.clientHeight;if(!W)return;if(c.width!==W*d){c.width=W*d;c.height=H*d}const x=c.getContext('2d');x.setTransform(d,0,0,d,0,0);x.clearRect(0,0,W,H);x.fillStyle='rgba(9,38,32,.88)';x.fillRect(0,0,W,H);x.textAlign='center';const span=150;
 for(let a=Math.ceil((h-span/2)/15)*15;a<=h+span/2;a+=15){const k=(a%360+360)%360,X=W/2+(a-h)/span*W,card={0:'Z',45:'ZA',90:'A',135:'DA',180:'D',225:'DR',270:'R',315:'ZR'}[k];x.fillStyle=card?'#fff':'#9cc4b5';if(card){x.font=(card.length<2?'700 20px':'700 15px')+' BarlowC';x.fillText(card,X,k%90?21:23)}else{x.font='600 11px Barlow';x.fillText(k,X,20)}x.fillRect(X-.75,H-6,1.5,6)}
 x.fillStyle='#FF4FA0';x.beginPath();x.moveTo(W/2-6,0);x.lineTo(W/2+6,0);x.lineTo(W/2,8);x.fill();x.fillRect(W/2-1,H-9,2,9)}
async function begin(cfg,duel,daily){G={cfg,duel,daily,rd:0,pl:0,used:new Set(),res:[],id:Math.random()};const id=G.id;screen('game');loading('Sagatavoju spēli…');
 try{if(cfg.s===2){const k=store.get('gkey','');if(!k){leave();return settings()}await GG.load(k);if(!G||G.id!==id)return;GG.init($('#gview'),cbs);gm.g=gm.g||GG.map($('#gmap'),pick)}else{if(!Pano.ready){Pano.init($('#pano'),cbs);Pano.ready=1}gm.o=gm.o||makeMap($('#map'),pick)}}
 catch(e){console.error(e);if(G&&G.id===id)leave();return toast(e.message&&/oogle/.test(e.message)?e.message:'Kļūda: '+(e.message||e))}
 const g=cfg.s===2;$('#gview').hidden=!g;$('#gmap').hidden=!g;$('#pano').hidden=g;Soft.hide(g);$('#map').hidden=g;Pano.size&&!g&&Pano.size();
 view().opts({move:cfg.m===0,look:cfg.m<2});round()}
function loading(t){$('#load').classList.toggle('off',!t);if(t)$('#load span').innerHTML=t}
async function round(){const g=G,rd=g.rd;g.pl=0;closeSheet();$('#credit').textContent='';loading('Meklēju vietu…');clearInterval(timer);$('#timer').hidden=true;hud();$('#steps').hidden=true;
 const slow=setTimeout(()=>loading('Meklēju vietu…<br><small>Attēlu serveris atbild lēni</small>'),9000);
 try{const l=await findPlace(rd,()=>G===g&&g.rd===rd);clearTimeout(slow);if(G!==g||!l)return;g.loc=l;g.gs=[];$('#credit').textContent=l.google?'':'Attēls: Panoramax, atvērtie dati';loading('');turn()}
 catch(e){clearTimeout(slow);if(G!==g)return;console.error(e);loading('Skatu neizdevās ielādēt.<br>Pārbaudi internetu.<br><br><button id="again" class="primary">Mēģināt vēlreiz</button>');$('#again').onclick=round}}
function turn(){picked=null;ring=-1;map().clear();rings();$('#sheet').classList.remove('res');$('#result').hidden=true;$('#guessui').hidden=false;$('#bar').hidden=false;hud();setTimeout(()=>map().view(REG[G.cfg.r].b),60);
 const t=TIME[G.cfg.t][0];clearInterval(timer);$('#timer').hidden=!t;if(t){const end=Date.now()+t*1000,tick=()=>{const s=Math.max(0,Math.ceil((end-Date.now())/1000)),e=$('#timer');e.textContent=(s/60|0)+':'+String(s%60).padStart(2,'0');e.classList.toggle('hot',s<=10);if(!s){clearInterval(timer);toast('Laiks beidzies');submit()}};tick();timer=setInterval(tick,250)}}
const total=p=>G.res.reduce((a,r)=>a+(r.g[p]?r.g[p].pts:0),0);
function hud(){$('#round').textContent=`${G.rd+1}/${ROUNDS}`;$('#who').hidden=!G.duel;$('#who').textContent=`${G.pl+1}. spēlētājs`;$('#score').textContent=nf(total(G.pl))+' p.';$('#toStart').hidden=G.cfg.m===2}
function rings(){const R=REG[G.cfg.r];seg($('#segRing'),[[-1,'Bez'],...R.r.map((k,i)=>[i,`${nf(k)} km +${RB[i]}`])],ring,v=>{ring=v;rings();draw()});$('#ringLabel').textContent=ring<0?'Drošības aplis: bonuss, ja īstā vieta ir tajā iekšā':`Ja vieta būs ārpus apļa: −${MISS} punktu`}
function draw(){const b=$('#confirm');b.disabled=!picked;b.textContent=picked?'Apstiprināt':'Ieliec punktu kartē';if(picked)map().guess(picked,ring<0?0:REG[G.cfg.r].r[ring])}
function pick(ll){if(!G||!G.loc||$('#sheet').classList.contains('res'))return;picked=ll;draw()}
function openSheet(){$('#sheet').classList.add('open');map().resize()}
function closeSheet(){$('#sheet').classList.remove('open','res')}
function submit(){clearInterval(timer);const R=REG[G.cfg.r],t=G.loc.ll;let g=null;if(picked){const d=hav(picked,t),base=d<.05?1000:Math.round(1000*Math.exp(-d/R.s)),bon=ring<0?0:d<=R.r[ring]?RB[ring]:-MISS;g={ll:picked,d,base,bon,km:ring<0?0:R.r[ring],pts:Math.max(0,base+bon),cc:countryAt(picked)}}
 G.gs.push(g);
 if(G.duel&&G.pl===0){G.pl=1;closeSheet();const p=view().reset();loading('Nodod telefonu 2. spēlētājam.<br><br><button id="rdy" class="primary">Esmu gatavs</button>');hud();const q=G;$('#rdy').onclick=async()=>{await p;if(G!==q)return;loading('');turn()};picked=null;return}
 G.res.push({t,cc:G.loc.cc,g:G.gs,loc:G.loc});reveal()}
function reveal(){const l=G.loc,r=G.res[G.res.length-1],s=$('#sheet');if(G.cfg.s!==2)Pano.stop();$('#steps').hidden=true;s.classList.add('open','res');$('#guessui').hidden=true;const el=$('#result');el.hidden=false;const n=CO[l.cc]?CO[l.cc].n:l.cc;
 const line=(g,i)=>{if(!g)return`<div class="pl"><span>${G.duel?`<i class="dot" style="background:${i?'#1C5FC4':'#D11B73'}"></i>${i+1}. spēlētājs`:'Nav minējuma'}</span><b>0 p.</b></div>`;return`<div class="pl"><span>${G.duel?`<i class="dot" style="background:${i?'#1C5FC4':'#D11B73'}"></i>${i+1}. spēlētājs, `:'Attālums '}${km(g.d)}</span><b>${nf(g.base)}</b></div>`+(g.km?`<div class="pl"><span>${g.bon>0?'Vieta ir aplī':'Vieta ārpus apļa'}</span><b>${g.bon>0?'+':'−'}${Math.abs(g.bon)}</b></div>`:'')};
 const g0=r.g[0],same=!G.duel&&g0&&g0.cc===l.cc&&!['L'].includes(G.cfg.r);
 el.innerHTML=`<h2>${flag(l.cc)} ${esc(n)}${l.name?', '+esc(l.name):''}</h2>${same?'<p>Valsts uzminēta.</p>':''}${G.duel?'':`<div class="big">${nf(g0?g0.pts:0)} punkti</div>`}${r.g.map(line).join('')}<small>${l.date?'Uzņemts '+esc(l.date)+'. ':''}${l.google?'':`Foto: ${esc(l.by)}, Panoramax${l.lic?', '+esc(l.lic):''}. `}<a target="_blank" rel="noopener" href="${l.google?`https://www.google.com/maps/search/?api=1&query=${l.ll[1]},${l.ll[0]}`:`https://www.openstreetmap.org/?mlat=${l.ll[1]}&mlon=${l.ll[0]}#map=15/${l.ll[1]}/${l.ll[0]}`}">Atvērt vietu kartē</a></small><button class="primary" id="next">${G.rd+1<ROUNDS?'Nākamais raunds':'Kopsavilkums'}</button>`;
 $('#next').onclick=()=>{if(++G.rd<ROUNDS)round();else finish()};$('#score').textContent=nf(total(0))+' p.';setTimeout(()=>{map().resize();map().reveal([{t:r.t,g:r.g}])},320)}
function finish(){const A=total(0),B=G.duel?total(1):0,c=G.cfg,code=mkCode(c,c.x);if(!G.duel){const b=store.get('best',{}),o=b[c.r]||{n:0,b:0};G.rec=A>o.b&&o.n>0;b[c.r]={n:o.n+1,b:Math.max(o.b,A)};store.set('best',b)}
 const sq=G.res.map(r=>{const p=r.g[0]?r.g[0].pts:0;return p>=1000?'🟣':p>=700?'🟢':p>=350?'🟡':p>=100?'🟠':'⚪'}).join('');
 const el=$('#final');el.innerHTML=`<header>${G.duel?`<h1 style="font-size:46px">${A===B?'Neizšķirts':`Uzvar ${A>B?1:2}. spēlētājs`}</h1><p>${nf(A)} pret ${nf(B)} punktiem</p>`:`<div class="big">${nf(A)}</div><p>no ${nf(ROUNDS*MAXR)} punktiem, ${REG[c.r].n}${G.rec?'. Jauns rekords!':''}</p>`}</header>
 <div id="fmap"></div><section><table>${G.res.map((r,i)=>`<tr><td>${i+1}. ${flag(r.cc)} ${esc(CO[r.cc]?CO[r.cc].n:r.cc)}</td>${r.g.map(g=>`<td style="text-align:right">${g?km(g.d)+'<br><b>'+nf(g.pts)+'</b>':'<b>0</b>'}</td>`).join('')}</tr>`).join('')}</table><small>Maršruta kods: <b>${code}</b>. Ar to cits telefons dabū tās pašas vietas.</small></section>
 <section class="go"><button class="primary" id="shr">Izaicināt draugu</button><div class="pair"><button id="new">Spēlēt vēlreiz</button><button id="hm">Sākums</button></div></section>`;
 screen('final');const list=G.res.map((r,i)=>({t:r.t,g:r.g.map(g=>g&&{ll:g.ll}),n:String(i+1)}));fmap=c.s===2?GG.map($('#fmap')):makeMap('fmap');setTimeout(()=>fmap.reveal(list),200);
 const duel=G.duel;$('#shr').onclick=()=>share(`Azimuts, ${REG[c.r].n}: ${nf(A)} punkti ${sq}\nPārspēj mani! Maršruta kods: ${code}`);
 $('#new').onclick=()=>{free();begin({...c,x:rand4()},duel)};$('#hm').onclick=()=>{free();G=null;screen('home')}}
function makeMap(el,p){if(!Pano.soft())try{return FM.create(el,p)}catch(e){console.warn(e);const b=typeof el==='string'?$('#'+el):el;b.replaceChildren();b.className=''}return LM.create(el,p)}
function free(){if(fmap&&fmap.raw)fmap.raw.remove();fmap=null}
function share(t){const web=location.protocol==='https:'&&!/androidplatform/.test(location.host);const u='\n'+(web?location.origin+location.pathname:'https://19jp87.github.io/draudu-monitors/azimuts/')+'#'+/[A-Z]\d{3}-\w{4}/.exec(t)[0];if(window.Android&&Android.share)return Android.share(t+u);if(navigator.share)navigator.share({text:t+u}).catch(()=>{});else navigator.clipboard.writeText(t+u).then(()=>toast('Nokopēts')).catch(()=>toast('Neizdevās nokopēt'))}
function leave(){clearInterval(timer);G=null;closeSheet();if(Pano.ready)Pano.stop();screen('home')}
function quit(){const d=dialog('<h2>Beigt spēli?</h2><p>Šīs spēles punkti netiks saglabāti.</p><div class="pair"><button data-x>Turpināt</button><button class="primary" id="yes">Beigt</button></div>');$('#yes').onclick=()=>{d.close();leave()}}
window.appBack=()=>{const d=$('#dlg');if(d.open){d.close();return true}if(!$('#game').hidden){if($('#sheet').classList.contains('open')&&!$('#sheet').classList.contains('res'))closeSheet();else quit();return true}if(!$('#final').hidden){$('#hm').click();return true}return false};
$('#play').onclick=()=>begin({...set,x:rand4()});$('#duel').onclick=()=>begin({...set,x:rand4()},true);
$('#daily').onclick=()=>{const d=new Date(),n=(d.getFullYear()%10)*1000+(d.getMonth()+1)*50+d.getDate();begin({r:'P',m:0,t:0,s:0,x:String(n).padStart(4,'0')},false,true)};
$('#codeForm').onsubmit=e=>{e.preventDefault();const c=parse($('#code').value);if(!c)return toast('Kods nav pareizs');$('#code').blur();begin(c)};
$('#openRules').onclick=rules;$('#openSettings').onclick=settings;$('#quit').onclick=quit;$('#openMap').onclick=openSheet;$('#closeMap').onclick=closeSheet;$('#confirm').onclick=()=>picked&&submit();$('#toStart').onclick=()=>view().reset();$('#stepF').onclick=()=>Pano.step('next');$('#stepB').onclick=()=>Pano.step('prev');
(async()=>{home();const pl=$('#play');pl.disabled=true;try{[POOL,CO]=await Promise.all(['data/pool.json','data/countries.json'].map(u=>fetch(u).then(r=>r.json())));pl.disabled=false;const c=parse(decodeURIComponent(location.hash.slice(1)));if(c){history.replaceState(null,'',location.pathname);$('#code').value=mkCode(c,c.x);begin(c)}else if(!store.get('seen',0)){store.set('seen',1);rules()}}catch(e){console.error(e);toast('Neizdevās ielādēt spēles datus')}})();
if('serviceWorker'in navigator&&location.protocol==='https:'&&!/androidplatform/.test(location.host))navigator.serviceWorker.register('sw.js').catch(()=>{});
