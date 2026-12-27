// Street viewer for open Panoramax imagery (360° panoramas and ordinary photos), drawn with three.js.
const Pano=(()=>{
const API='https://api.panoramax.xyz/api',R=Math.PI/180,T=THREE;
let ren,scene,cam,cv,cur=null,start=null,yaw=0,pitch=0,fov=75,vy=0,vp=0,busy=false,gen=0,arrows=[],dirty=true,on=false,soft=NOGL;
const cache=new Map(),ptr=new Map();let opts={move:true,look:true},cb={},lim=null,down=null,pinch=0;
const dir=(b,e,r)=>new T.Vector3(Math.sin(b)*Math.cos(e)*r,Math.sin(e)*r,-Math.cos(b)*Math.cos(e)*r);
const dist=(a,b)=>{const k=111320,x=(b[0]-a[0])*k*Math.cos(a[1]*R),y=(b[1]-a[1])*k;return[Math.hypot(x,y),(Math.atan2(x,y)/R+360)%360]};
const pos=f=>f.geometry.coordinates;
const fovOf=f=>(f.properties['pers:interior_orientation']||{}).field_of_view;
const is360=f=>fovOf(f)===360;
async function get(url,ms=15000){const c=new AbortController(),t=setTimeout(()=>c.abort(),ms);try{const r=await fetch(url,{signal:c.signal});if(!r.ok)throw Error('HTTP '+r.status);return await r.json()}finally{clearTimeout(t)}}
async function item(col,id){if(cache.has(id))return cache.get(id);const f=await get(`${API}/collections/${col}/items/${id}`);cache.set(id,f);return f}
function tex(url,ms=20000){if(soft)return img(url,ms);return new Promise((ok,no)=>{const im=new Image();im.crossOrigin='anonymous';const t=setTimeout(()=>{im.src='';no(Error('timeout'))},ms);
 im.onload=()=>{clearTimeout(t);const x=new T.Texture(im);x.colorSpace=T.SRGBColorSpace;x.minFilter=T.LinearFilter;x.generateMipmaps=false;x.anisotropy=4;x.needsUpdate=true;ok(x)};im.onerror=()=>{clearTimeout(t);no(Error('image'))};im.src=url})}
const img=(url,ms)=>new Promise((ok,no)=>{const im=new Image();im.crossOrigin='anonymous';const t=setTimeout(()=>no(Error('timeout')),ms);im.onload=()=>{clearTimeout(t);ok({image:im,dispose(){}})};im.onerror=()=>{clearTimeout(t);no(Error('image'))};im.src=url});
function patch(u0,u1,v0,v1,n,m,r){const p=[],uv=[],ix=[];for(let j=0;j<=m;j++)for(let i=0;i<=n;i++){const a=i/n,b=j/m,d=dir((u0+(u1-u0)*a-.5)*2*Math.PI,(.5-(v0+(v1-v0)*b))*Math.PI,r);p.push(d.x,d.y,d.z);uv.push(a,1-b)}
 for(let j=0;j<m;j++)for(let i=0;i<n;i++){const a=j*(n+1)+i;ix.push(a,a+1,a+n+1,a+1,a+n+2,a+n+1)}
 const g=new T.BufferGeometry();g.setAttribute('position',new T.Float32BufferAttribute(p,3));g.setAttribute('uv',new T.Float32BufferAttribute(uv,2));g.setIndex(ix);return g}
const mat=t=>new T.MeshBasicMaterial({map:t,side:T.DoubleSide,transparent:true,depthTest:false,depthWrite:false});
function drop(g){if(!g)return;scene.remove(g);g.traverse(o=>{if(o.geometry){o.geometry.dispose();if(o.material.map)o.material.map.dispose();o.material.dispose()}})}
function init(canvas,callbacks){cv=canvas;cb=callbacks;if(!soft)try{ren=new T.WebGLRenderer({canvas,antialias:true,powerPreference:'high-performance'});ren.setPixelRatio(Math.min(devicePixelRatio||1,2));ren.setClearColor(0x0b1f1b)}catch(e){console.warn(e);soft=true}if(soft)Soft.init(canvas);
 scene=new T.Scene();cam=new T.PerspectiveCamera(75,1,.1,300);size();addEventListener('resize',size);
 cv.addEventListener('pointerdown',e=>{cv.setPointerCapture(e.pointerId);ptr.set(e.pointerId,[e.clientX,e.clientY]);vy=vp=0;if(ptr.size===1)down=[e.clientX,e.clientY,Date.now()];else{down=null;pinch=gap()}});
 cv.addEventListener('pointermove',e=>{const o=ptr.get(e.pointerId);if(!o)return;const dx=e.clientX-o[0],dy=e.clientY-o[1];ptr.set(e.pointerId,[e.clientX,e.clientY]);
  if(ptr.size===2){const g=gap();if(pinch&&opts.look)zoom(pinch/g);pinch=g;return}
  if(!opts.look)return;const k=cam.fov/cv.clientHeight;vy=-dx*k;vp=dy*k;yaw+=vy;pitch+=vp;dirty=true});
 const up=e=>{if(!ptr.delete(e.pointerId))return;if(down&&e.type==='pointerup'&&Date.now()-down[2]<400&&Math.hypot(e.clientX-down[0],e.clientY-down[1])<8){vy=vp=0;tap(e.clientX,e.clientY)}down=null};
 cv.addEventListener('pointerup',up);cv.addEventListener('pointercancel',up);
 cv.addEventListener('wheel',e=>{e.preventDefault();if(opts.look)zoom(e.deltaY>0?1.1:.9)},{passive:false});
 addEventListener('keydown',e=>{if(!on||/INPUT/.test(document.activeElement.tagName))return;const s=6;if(opts.look){if(e.key==='ArrowLeft')yaw-=s;if(e.key==='ArrowRight')yaw+=s}if(e.key==='ArrowUp')ahead(0);if(e.key==='ArrowDown')ahead(180);dirty=true});
 requestAnimationFrame(loop)}
const gap=()=>{const[a,b]=[...ptr.values()];return Math.hypot(a[0]-b[0],a[1]-b[1])};
function zoom(k){fov=Math.max(18,Math.min(lim?lim.vf:95,fov*k));dirty=true}
function size(){const w=innerWidth,h=innerHeight;if(!soft)ren.setSize(w,h,false);cam.aspect=w/h;if(lim)fitFlat();dirty=true}
function fitFlat(){lim.vf=Math.min(lim.v,2*Math.atan(Math.tan(lim.h/2*R)/cam.aspect)/R);fov=Math.min(fov,lim.vf)}
function loop(){requestAnimationFrame(loop);if(!on||!cur)return;
 if(!ptr.size&&(Math.abs(vy)>.01||Math.abs(vp)>.01)){yaw+=vy;pitch+=vp;vy*=.92;vp*=.92;dirty=true}
 if(!soft&&cur.group.userData.fade<1){const f=cur.group.userData.fade=Math.min(1,cur.group.userData.fade+.07);cur.group.children.forEach(m=>m.material.opacity=f);if(f===1&&cur.old){drop(cur.old);cur.old=null}dirty=true}
 if(!dirty)return;dirty=false;
 if(lim){const hh=Math.atan(Math.tan(fov/2*R)*cam.aspect)/R,my=Math.max(0,lim.h/2-hh),mp=Math.max(0,lim.v/2-fov/2);let d=((yaw-cur.az+540)%360+360)%360-180;d=Math.max(-my,Math.min(my,d));yaw=cur.az+d;pitch=Math.max(-mp,Math.min(mp,pitch))}
 else pitch=Math.max(-85,Math.min(85,pitch));
 yaw=(yaw%360+360)%360;cam.fov=fov;cam.updateProjectionMatrix();cam.lookAt(dir(yaw*R,pitch*R,10));cam.updateMatrixWorld();if(soft)Soft.render(yaw,pitch,fov,cam,arrows);else ren.render(scene,cam);cb.heading&&cb.heading(yaw,Math.atan(Math.tan(fov/2*R)*cam.aspect)*2/R);if(!soft)tiles()}
// sharp tiles are fetched only for the part being looked at
function tiles(){const c=cur;if(!c||!c.tiles||c.group.userData.fade<1)return;const v=new T.Vector3(),look=dir(yaw*R,pitch*R,1),half=Math.min(1.4,Math.hypot(fov/2,fov/2*cam.aspect)*R+.35);
 for(const t of c.tiles){if(c.loading>=5)return;if(t.s)continue;v.copy(dir(t.b+c.az*R,t.e,1));if(v.angleTo(look)>half)continue;t.s=1;c.loading++;
  tex(t.url).then(x=>{if(cur!==c){x.dispose();return}const m=new T.Mesh(patch(t.u0,t.u1,t.v0,t.v1,8,8,99),mat(x));m.renderOrder=2;c.group.add(m)}).catch(()=>{}).finally(()=>{c.loading--;dirty=true})}}
async function show(f,keep){const g=++gen,p=f.properties,az=p['view:azimuth']||0,pan=is360(f);let t;
 try{t=await tex(f.assets.sd.href)}catch(e){t=await tex(pan?f.assets.thumb.href:f.assets.hd.href)}
 if(g!==gen){t.dispose();return}
 const grp=new T.Group();grp.userData.fade=keep?0:1;const im=t.image,ratio=im.naturalWidth/im.naturalHeight;let L=null,ts=null;
 let sg=null;if(pan){if(soft){sg=await Soft.cube(im,az,()=>g===gen);if(g!==gen)return}else grp.add(new T.Mesh(patch(0,1,0,1,64,32,100),mat(t)));const s=p['tiles:tile_matrix_sets'],a=f.asset_templates&&f.asset_templates.tiles;
  const m=s&&s.geovisio&&s.geovisio.tileMatrix[0];if(m&&a){ts=[];const W=m.matrixWidth,H=m.matrixHeight;for(let y=0;y<H;y++)for(let x=0;x<W;x++)ts.push({u0:x/W,u1:(x+1)/W,v0:y/H,v1:(y+1)/H,b:((x+.5)/W-.5)*2*Math.PI,e:(.5-(y+.5)/H)*Math.PI,url:a.href.replace('{TileCol}',x).replace('{TileRow}',y)})}}
 else{let h=fovOf(f)||66;h=Math.max(30,Math.min(110,h));const D=100,w=2*D*Math.tan(h/2*R),hh=w/ratio;if(soft)sg=Soft.photo(im,az,h,ratio);else{const m=new T.Mesh(new T.PlaneGeometry(w,hh),mat(t));m.position.set(0,0,-D);grp.add(m)}L={h,v:2*Math.atan(hh/2/D)/R}}
 if(soft){Soft.put(sg);if(ts)setTimeout(()=>{if(g===gen&&on)Soft.sharpen(sg,ts,()=>g===gen).then(()=>dirty=true).catch(()=>{})},900)}else{grp.children[0].renderOrder=1;if(keep)grp.children[0].material.opacity=0}grp.rotation.y=-az*R;scene.add(grp);
 const old=cur;if(old&&old.old)drop(old.old);cur={f,az,group:grp,tiles:ts,loading:0,old:null};
 if(old){if(keep)cur.old=old.group;else drop(old.group)}
 const was=!!lim;lim=L;if(L){fitFlat();if(!keep||!was)fov=L.vf;yaw=az;pitch=0}else if(!keep){yaw=az;pitch=0;fov=innerWidth<innerHeight?80:65}
 clearArrows();dirty=true;on=true;if(opts.move)links(f,g)}
function clearArrows(){arrows.forEach(a=>{scene.remove(a);a.geometry.dispose();a.material.dispose()});arrows=[];cb.steps&&cb.steps(null)}
const link=(f,r)=>f.links.find(l=>l.rel===r&&l.geometry&&l.id&&dist(pos(f),l.geometry.coordinates)[0]<800);
async function links(f,g){const flat=!is360(f);
 if(flat){cb.steps&&cb.steps({b:!!link(f,'prev'),f:!!link(f,'next')});for(const r of['next','prev']){const l=link(f,r);if(l)item(f.collection,l.id).catch(()=>{})}return}
 const best=[];const put=(id,col,c)=>{const[d,b]=dist(pos(f),c);if(d<3||d>120||id===f.id)return;const s=Math.abs(d-10);const k=best.find(x=>Math.abs((x.b-b+540)%360-180)<38);if(k){if(s<k.s)Object.assign(k,{id,col,b,d,s})}else best.push({id,col,b,d,s})};
 for(const l of f.links)if(['prev','next'].includes(l.rel)&&l.geometry)put(l.id,f.collection,l.geometry.coordinates);
 draw(best);
 const[x,y]=pos(f),dy=.00028,dx=dy/Math.cos(y*R);
 try{const r=await get(`${API}/search?limit=80&bbox=${x-dx},${y-dy},${x+dx},${y+dy}&filter=field_of_view%3D360`,9000);if(g!==gen)return;for(const n of r.features){if(!is360(n))continue;cache.set(n.id,n);put(n.id,n.collection,pos(n))}draw(best)}catch(e){}
 if(g===gen)for(const b of best)item(b.col,b.id).then(n=>{new Image().src=n.assets.sd.href}).catch(()=>{})}
function draw(l){clearArrows();for(const a of l){const s=new T.Shape();s.moveTo(0,.75);s.lineTo(.62,-.1);s.lineTo(.62,-.62);s.lineTo(0,.14);s.lineTo(-.62,-.62);s.lineTo(-.62,-.1);s.closePath();
  const m=new T.Mesh(new T.ShapeGeometry(s),new T.MeshBasicMaterial({color:0xff4fa0,side:T.DoubleSide,transparent:true,opacity:.92,depthTest:false}));m.renderOrder=9;const p=dir(a.b*R,0,4.6);m.position.set(p.x,-1.75,p.z);m.rotation.set(-Math.PI/2,0,-a.b*R,'YXZ');m.rotation.order='YXZ';m.rotation.y=-a.b*R;m.rotation.x=-Math.PI/2;m.rotation.z=0;m.userData=a;scene.add(m);arrows.push(m)}dirty=true}
function tap(x,y){if(!opts.move||busy||!arrows.length)return;const v=new T.Vector3();let b=null,bd=64;for(const a of arrows){v.copy(a.position).project(cam);if(v.z>1)continue;const d=Math.hypot((v.x+1)/2*innerWidth-x,(1-v.y)/2*innerHeight-y);if(d<bd){bd=d;b=a}}if(b)go(b.userData.col,b.userData.id)}
function ahead(o){if(!opts.move||!arrows.length||busy)return;let b=null,bd=60;for(const a of arrows){const d=Math.abs((a.userData.b-yaw-o+900)%360-180);if(d<bd){bd=d;b=a}}if(b)go(b.userData.col,b.userData.id)}
async function go(col,id){busy=true;const g=gen;cb.busy&&cb.busy(true);try{const f=await item(col,id);if(g===gen)await show(f,true)}catch(e){cb.fail&&cb.fail()}finally{busy=false;cb.busy&&cb.busy(false)}}
return{init,size,opts:o=>{opts={...opts,...o};if(!opts.move)clearArrows()},
 async load(col,id){on=false;busy=false;lim=null;const f=await item(col,id);await show(f,false);if(!cur||cur.f!==f)throw Error('stale');start=f;return f},
 reset(){if(start){gen++;return show(start,false)}},step(r){const l=cur&&link(cur.f,r);if(l&&!busy)go(cur.f.collection,l.id)},stop(){on=false;gen++;clearArrows()},soft:()=>soft,
 pos:()=>pos(start),zoom,arrows:()=>arrows.length,turn(d){yaw+=d;dirty=true},ahead}
})();
