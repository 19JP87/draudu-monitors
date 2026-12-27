// Guess map: vector map with Latvian names (OpenFreeMap / OpenStreetMap data).
const circle=(ll,km)=>{const o=[],R=Math.PI/180,d=km/6371,a=ll[1]*R,l=ll[0]*R;for(let i=0;i<=96;i++){const b=i/96*2*Math.PI,y=Math.asin(Math.sin(a)*Math.cos(d)+Math.cos(a)*Math.sin(d)*Math.cos(b)),x=l+Math.atan2(Math.sin(b)*Math.sin(d)*Math.cos(a),Math.cos(d)-Math.sin(a)*Math.sin(y));o.push([x/R,y/R])}return o};
const nearLng=(x,ref)=>{while(x-ref>180)x-=360;while(x-ref<-180)x+=360;return x};
const FM={style(){const n=['coalesce',['get','name:lv'],['get','name:latin'],['get','name']],font=['Noto Sans Regular'],bold=['Noto Sans Bold'],S='o';
 const road=(id,cls,c,w,min)=>({id,type:'line',source:S,'source-layer':'transportation',minzoom:min,filter:['in',['get','class'],['literal',cls]],layout:{'line-cap':'round','line-join':'round'},paint:{'line-color':c,'line-width':['interpolate',['exponential',1.5],['zoom'],min,.5,18,w]}});
 const lab=(id,cls,sz,min,max,c,f)=>({id,type:'symbol',source:S,'source-layer':'place',minzoom:min,maxzoom:max,filter:['in',['get','class'],['literal',cls]],layout:{'text-field':n,'text-font':f||font,'text-size':sz,'text-max-width':7,'symbol-sort-key':['coalesce',['get','rank'],99]},paint:{'text-color':c,'text-halo-color':'#fff','text-halo-width':1.5}});
 return{version:8,glyphs:'https://tiles.openfreemap.org/fonts/{fontstack}/{range}.pbf',sources:{[S]:{type:'vector',url:'https://tiles.openfreemap.org/planet'}},layers:[
 {id:'bg',type:'background',paint:{'background-color':'#F7FAF5'}},
 {id:'wood',type:'fill',source:S,'source-layer':'landcover',filter:['in',['get','class'],['literal',['wood','grass']]],paint:{'fill-color':['match',['get','class'],'wood','#C3DFC4','#E1EED5'],'fill-opacity':.8}},
 {id:'ice',type:'fill',source:S,'source-layer':'landcover',filter:['==',['get','class'],'ice'],paint:{'fill-color':'#fff'}},
 {id:'town',type:'fill',source:S,'source-layer':'landuse',filter:['==',['get','class'],'residential'],paint:{'fill-color':'#EEE4D2','fill-opacity':.8}},
 {id:'water',type:'fill',source:S,'source-layer':'water',paint:{'fill-color':'#9CCBE0'}},
 {id:'river',type:'line',source:S,'source-layer':'waterway',minzoom:7,paint:{'line-color':'#7DB6D0','line-width':['interpolate',['linear'],['zoom'],7,.6,14,2]}},
 {id:'bld',type:'fill',source:S,'source-layer':'building',minzoom:14,paint:{'fill-color':'#D9CDBB'}},
 road('r4',['minor','service','track'],'#C9B797',9,12),road('r3',['secondary','tertiary'],'#D9A95C',11,9),road('r2',['trunk','primary'],'#C98B3C',12,6),road('r1',['motorway'],'#A8641C',13,5),
 {id:'rail',type:'line',source:S,'source-layer':'transportation',minzoom:9,filter:['==',['get','class'],'rail'],paint:{'line-color':'#555','line-width':1,'line-dasharray':[4,3]}},
 {id:'b4',type:'line',source:S,'source-layer':'boundary',minzoom:4,filter:['all',['>=',['get','admin_level'],3],['<=',['get','admin_level'],4],['!=',['get','maritime'],1]],paint:{'line-color':'#8AA097','line-width':.7,'line-dasharray':[3,2]}},
 {id:'b2',type:'line',source:S,'source-layer':'boundary',filter:['all',['==',['get','admin_level'],2],['!=',['get','maritime'],1]],paint:{'line-color':'#0F3D33','line-width':['interpolate',['linear'],['zoom'],0,.6,8,2]}},
 {id:'rn',type:'symbol',source:S,'source-layer':'transportation_name',minzoom:12,layout:{'symbol-placement':'line','text-field':['coalesce',['get','name:latin'],['get','name'],['get','ref']],'text-font':font,'text-size':12},paint:{'text-color':'#4b3a1c','text-halo-color':'#fff','text-halo-width':1.3}},
 {id:'rr',type:'symbol',source:S,'source-layer':'transportation_name',minzoom:7,maxzoom:13,filter:['has','ref'],layout:{'symbol-placement':'line','text-field':['get','ref'],'text-font':bold,'text-size':10,'text-rotation-alignment':'viewport'},paint:{'text-color':'#7a4a10','text-halo-color':'#fff','text-halo-width':2}},
 lab('vil',['village','suburb','hamlet','quarter','neighbourhood'],12,10,20,'#3f4f49'),lab('twn',['town'],13,7,20,'#24352f'),lab('cty',['city'],['interpolate',['linear'],['zoom'],3,12,10,17],3.5,16,'#10231f',bold),lab('st',['state','province'],12,4.5,7,'#7c8f87'),lab('cnt',['country'],['interpolate',['linear'],['zoom'],1,11,6,18],.8,8,'#0F3D33',bold),lab('con',['continent'],14,0,.8,'#0F3D33',bold)]}},
create(el,pick){const m=new maplibregl.Map({container:el,style:FM.style(),center:[15,35],zoom:.4,attributionControl:false,dragRotate:false,pitchWithRotate:false,maxPitch:0,touchPitch:false});m.touchZoomRotate.disableRotation();m.keyboard.disableRotation();
 m.addControl(new maplibregl.AttributionControl({compact:true}));
 let marks=[],wait=[];const ready=f=>m.getSource('g')?f():wait.push(f);
 m.on('load',()=>{m.addSource('g',{type:'geojson',data:{type:'FeatureCollection',features:[]}});
  m.addLayer({id:'gf',type:'fill',source:'g',filter:['==',['geometry-type'],'Polygon'],paint:{'fill-color':['get','c'],'fill-opacity':.13}});m.addLayer({id:'gl',type:'line',source:'g',paint:{'line-color':['get','c'],'line-width':3}});wait.forEach(f=>f());wait=[]});
 const data=fs=>ready(()=>m.getSource('g').setData({type:'FeatureCollection',features:fs}));
 const mark=(ll,cls,t)=>{const d=document.createElement('div');d.className='pin '+cls;d.textContent=t||'';marks.push(new maplibregl.Marker({element:d}).setLngLat(ll).addTo(m))};
 const clear=()=>{marks.forEach(x=>x.remove());marks=[];data([])};
 const ring=(ll,km,c)=>({type:'Feature',properties:{c},geometry:{type:'Polygon',coordinates:[circle(ll,km)]}});
 if(pick)m.on('click',e=>pick([((e.lngLat.lng+540)%360+360)%360-180,e.lngLat.lat]));
 return{clear,resize:()=>m.resize(),raw:m,
  guess(ll,km){clear();mark(ll,'');data(km?[ring(ll,km,'#D11B73')]:[])},
  view(b){m.resize();m.fitBounds(b,{padding:14,animate:false})},
  reveal(list){clear();const fs=[],b=new maplibregl.LngLatBounds();for(const r of list){b.extend(r.t);mark(r.t,'t',r.n||'⚑');r.g.forEach((g,i)=>{if(!g)return;const c=i?'#1C5FC4':'#D11B73',ll=[nearLng(g.ll[0],r.t[0]),g.ll[1]];b.extend(ll);mark(ll,i?'b':'');if(g.km)fs.push(ring(ll,g.km,c));fs.push({type:'Feature',properties:{c},geometry:{type:'LineString',coordinates:[ll,r.t]}})})}data(fs);m.resize();m.fitBounds(b,{padding:55,maxZoom:list.length>1?6:13,duration:0})}}}};
