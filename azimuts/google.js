// Optional Google mode: official Maps JavaScript API with the player's own key. Google views are only ever shown with a Google map.
const GG=(()=>{let p=null,pano,sv,start,cb={},O={move:true,look:true},bad=false;
const ID='ALL AR AT AU BD BE BG BO BR BT BW CA CH CL CO CZ DE DK DO EC EE ES FI FR GB GH GR GT HR HU ID IE IL IN IS IT JO JP KE KG KH KR KZ LA LK LS LT LU LV ME MG MK MN MT MX MY NG NL NO NZ OM PA PE PH PL PT QA RO RS RW SE SG SI SK SN SZ TH TN TR TW UA UG US UY VN ZA'.split(' ').slice(1);
function load(key){if(p)return p;p=new Promise((ok,no)=>{const t=setTimeout(()=>no(Error('Google neatbild')),20000);window.gm_authFailure=()=>{bad=true;clearTimeout(t);no(Error('Google noraidīja atslēgu'));cb.auth&&cb.auth()};window.__gok=()=>{clearTimeout(t);ok()};
 const s=document.createElement('script');s.src='https://maps.googleapis.com/maps/api/js?key='+encodeURIComponent(key)+'&v=weekly&loading=async&language=lv&callback=__gok';s.onerror=()=>{clearTimeout(t);p=null;s.remove();no(Error('Nav savienojuma ar Google'))};document.head.append(s)});p.catch(()=>{if(!bad)p=null});return p}
return{COUNTRIES:ID,load,failed:()=>bad,init(el,c){cb=c;if(pano)return;sv=new google.maps.StreetViewService();pano=new google.maps.StreetViewPanorama(el,{addressControl:false,showRoadLabels:false,fullscreenControl:false,motionTracking:false,motionTrackingControl:false,enableCloseButton:false,zoomControl:false,panControl:false,visible:true});
  pano.addListener('pov_changed',()=>cb.heading(pano.getPov().heading,180/Math.pow(2,pano.getZoom())*Math.min(1,innerWidth/innerHeight)+20))},
 opts(o){O={...O,...o};if(pano)pano.setOptions({linksControl:O.move,clickToGo:O.move,keyboardShortcuts:O.move,scrollwheel:O.look,disableDoubleClickZoom:!O.look})},
 async find(ll,radius){const r=await sv.getPanorama({location:{lng:ll[0],lat:ll[1]},radius,preference:'nearest',sources:['outdoor']}).catch(e=>{if(String(e.code||e).includes('ZERO'))return null;throw e});
  if(!r||!/google/i.test(r.data.copyright||'')||!(r.data.links||[]).length)return null;const l=r.data.location;return{id:l.pano,ll:[l.latLng.lng(),l.latLng.lat()],date:r.data.imageDate,name:l.description}},
 show(l){start=l;pano.setPano(l.id);pano.setPov({heading:0,pitch:0});pano.setZoom(0);cb.heading(0,90)},reset(){start&&this.show(start)},
 map(el,pick){const C=google.maps,m=new C.Map(el,{center:{lat:35,lng:15},zoom:1,disableDefaultUI:true,gestureHandling:'greedy',clickableIcons:false});let a=[];
  const L=x=>({lng:x[0],lat:x[1]}),clear=()=>{a.forEach(x=>x.setMap(null));a=[]};
  const mk=(ll,c,t)=>a.push(new C.Marker({map:m,position:L(ll),label:t?{text:t,color:'#fff',fontSize:'12px'}:undefined,icon:{path:C.SymbolPath.CIRCLE,scale:t?12:10,strokeColor:t?'#fff':c,strokeWeight:t?2:5,fillColor:t?'#0F3D33':'#fff',fillOpacity:.95}}));
  const ring=(ll,km,c)=>a.push(new C.Circle({map:m,center:L(ll),radius:km*1000,strokeColor:c,strokeWeight:3,fillColor:c,fillOpacity:.13,clickable:false}));
  if(pick)m.addListener('click',e=>pick([e.latLng.lng(),e.latLng.lat()]));
  return{clear,resize(){},guess(ll,km){clear();mk(ll,'#D11B73');if(km)ring(ll,km,'#D11B73')},view(b){m.fitBounds({west:b[0][0],south:b[0][1],east:b[1][0],north:b[1][1]},4)},
   reveal(list){clear();const b=new C.LatLngBounds();for(const r of list){b.extend(L(r.t));mk(r.t,'',r.n||'⚑');r.g.forEach((g,i)=>{if(!g)return;const c=i?'#1C5FC4':'#D11B73';b.extend(L(g.ll));mk(g.ll,c);if(g.km)ring(g.ll,g.km,c);a.push(new C.Polyline({map:m,path:[L(g.ll),L(r.t)],geodesic:true,strokeColor:c,strokeWeight:3}))})}m.fitBounds(b,50)}}}}})();
