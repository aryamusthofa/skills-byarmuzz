// Author: Arya Musthofa Roja (ARMUZZ), Indonesia
// @ts-nocheck
// Dihasilkan oleh port_scene.py dari halaman browser. Pakai three@0.128.0 agar identik dengan preview.
import * as THREE from 'three';
import tl from './timeline.json';
const FPS=tl.fps,DUR=tl.duration,S=tl.shots;
const clamp=(x,a=0,b=1)=>Math.min(b,Math.max(a,x)),ease=t=>t*t*(3-2*t),lerp=(a,b,t)=>a+(b-a)*t,lv=(a,b,t)=>a.map((v,i)=>lerp(v,b[i],t));
export function createScene(canvas,w,h){
// ================= SCENE =================
const rndS=(()=>{let s=7;return()=>{s|=0;s=s+0x6D2B79F5|0;let t=Math.imul(s^s>>>15,1|s);t=t+Math.imul(t^t>>>7,61|t)^t;return((t^t>>>14)>>>0)/4294967296;};})();
const rnd=rndS;
const H=(x,z)=>Math.min(9,Math.max(0,(z+14)*.3)),Y0=H(0,0);
const renderer=new THREE.WebGLRenderer({canvas,antialias:true,preserveDrawingBuffer:true});
renderer.outputEncoding=THREE.sRGBEncoding;
renderer.setPixelRatio(1);renderer.setSize(w,h,false);
const scene=new THREE.Scene(),cam=new THREE.PerspectiveCamera(45,w/h,.5,400);
scene.fog=new THREE.Fog(0xcfd8e3,70,190);scene.background=new THREE.Color();
const hemi=new THREE.HemisphereLight(0xdfe9ff,0x8a7a62,.8),sun=new THREE.DirectionalLight(0xffe2b0,1);scene.add(hemi,sun);
const MA=renderer.capabilities.getMaxAnisotropy();
const cv=(w,h,fn)=>{const c=document.createElement('canvas');c.width=w;c.height=h;fn(c.getContext('2d'),w,h);return c;};
const tex=(c,rx=1,ry=1)=>{const t=new THREE.CanvasTexture(c);t.wrapS=t.wrapT=THREE.RepeatWrapping;t.repeat.set(rx,ry);t.anisotropy=MA;t.encoding=THREE.sRGBEncoding;return t;};
const M=o=>new THREE.MeshLambertMaterial(o);
// tekstur prosedural
const stoneT=tex(cv(256,256,(g,w,h)=>{g.fillStyle='#6e5c46';g.fillRect(0,0,w,h);for(let r=0;r<16;r++)for(let k=0;k<8;k++){g.fillStyle=`hsl(${32+rnd()*8},${25+rnd()*12}%,${52+rnd()*16}%)`;g.fillRect(k*32+(r%2?16:0)+1.5,r*16+1.5,29,13);}}),10,5);
const WIN=(g,x,y,fill)=>{g.fillStyle=fill;g.fillRect(x,y,36,44);};
const facT=tex(cv(128,192,(g,w,h)=>{g.fillStyle='#fff';g.fillRect(0,0,w,h);g.fillStyle='rgba(0,0,0,.07)';for(let i=0;i<300;i++)g.fillRect(rnd()*w,rnd()*h,2,2);
 for(let r=0;r<3;r++)for(let k=0;k<2;k++){const x=14+k*58,y=14+r*60;g.fillStyle='#8a7b6a';g.fillRect(x-3,y-3,42,50);WIN(g,x,y,'#2b3a4d');g.fillStyle='#4a5f78';g.fillRect(x,y,36,10);g.fillStyle='#8a7b6a';g.fillRect(x+17,y,2,44);}}));
const litT=tex(cv(128,192,(g,w,h)=>{g.fillStyle='#000';g.fillRect(0,0,w,h);for(let r=0;r<3;r++)for(let k=0;k<2;k++)if(rnd()<.65)WIN(g,14+k*58,14+r*60,rnd()<.5?'#ffd08a':'#ffb35a');}));
const roofT=tex(cv(64,64,(g,w,h)=>{g.fillStyle='#fff';g.fillRect(0,0,w,h);g.fillStyle='rgba(0,0,0,.28)';for(let y=0;y<h;y+=8)g.fillRect(0,y,w,2);}),2,2);
const landT=tex(cv(256,256,(g,w,h)=>{g.fillStyle='#b9a37e';g.fillRect(0,0,w,h);for(let i=0;i<900;i++){g.fillStyle=`hsla(${30+rnd()*50},30%,${35+rnd()*30}%,.35)`;g.fillRect(rnd()*w,rnd()*h,3+rnd()*5,3+rnd()*5);}}),24,24);
const waterT=tex(cv(256,256,(g,w,h)=>{g.fillStyle='#bcd3e6';g.fillRect(0,0,w,h);for(let i=0;i<500;i++){g.fillStyle=rnd()<.5?'rgba(255,255,255,.45)':'rgba(70,110,150,.35)';g.fillRect(rnd()*w,rnd()*h,6+rnd()*18,1.5);}}),60,60);
const archC=cv(64,96,(g)=>{g.fillStyle='#fff';g.beginPath();g.moveTo(8,96);g.lineTo(8,34);g.arc(32,34,24,Math.PI,0);g.lineTo(56,96);g.fill();});
const archT=new THREE.CanvasTexture(archC);archT.anisotropy=MA;

// air + daratan
const water=new THREE.Mesh(new THREE.PlaneGeometry(500,500).rotateX(-Math.PI/2),new THREE.MeshPhongMaterial({map:waterT,color:0x4a86b8,specular:0xffffff,shininess:70}));water.position.y=.3;scene.add(water);
const tg=new THREE.PlaneGeometry(160,160,48,48).rotateX(-Math.PI/2),pp_=tg.attributes.position;
for(let i=0;i<pp_.count;i++)pp_.setY(i,H(pp_.getX(i),pp_.getZ(i)));tg.computeVertexNormals();scene.add(new THREE.Mesh(tg,M({map:landT})));

// menara (Lathe, 64 segmen = halus)
const tower=new THREE.Group();tower.position.y=Y0-.3;
const prof=[[3.8,0],[3.35,1.5],[3,3],[2.95,14],[3.1,14.5],[3.95,15.1],[4,15.7],[3.35,15.75],[3.3,16.2],[3.3,19.2],[3.7,19.5],[3.75,19.9],[0.01,19.9]].map(p=>new THREE.Vector2(p[0],p[1]));
tower.add(new THREE.Mesh(new THREE.LatheGeometry(prof,64),M({map:stoneT})));
const rm=M({color:0x6f7c8c,map:roofT});
const add=(g,m,y)=>{const x=new THREE.Mesh(g,m);x.position.y=y;tower.add(x);return x;};
add(new THREE.ConeGeometry(4.35,7,64),rm,23.4);add(new THREE.CylinderGeometry(.55,.65,1.4,16),M({color:0xb59b78}),27.6);add(new THREE.ConeGeometry(.8,1.4,16),rm,28.9);add(new THREE.CylinderGeometry(.06,.06,2,6),M({color:0x444b55}),30.2);
const sm=M({color:0xa38a68});[16.3,16.9].forEach(y=>{const t=add(new THREE.TorusGeometry(3.95,.07,8,64).rotateX(Math.PI/2),sm,y);});
const posts=new THREE.InstancedMesh(new THREE.CylinderGeometry(.05,.05,.65,6),sm,32),mm=new THREE.Matrix4();
for(let i=0;i<32;i++){const a=i/32*6.283;mm.makeTranslation(Math.sin(a)*3.95,16.6,Math.cos(a)*3.95);posts.setMatrixAt(i,mm);}tower.add(posts);
const winMat=new THREE.MeshBasicMaterial({map:archT,color:0x2a2118,transparent:true,alphaTest:.5});
[[17.7,12,3.33,.95,1.6],[8,8,2.97,.55,1.2],[11.5,8,2.97,.55,1.2],[5,6,3.2,.55,1.1]].forEach(([y,n,r,w,h])=>{for(let i=0;i<n;i++){const a=i/n*6.283+(y===11.5?.39:0),p=new THREE.Mesh(new THREE.PlaneGeometry(w,h),winMat);p.position.set(Math.sin(a)*r,y,Math.cos(a)*r);p.rotation.y=a;tower.add(p);}});
scene.add(tower);

// kota (instancing)
const walls=[0xe8d8b8,0xd9c7a3,0xc9b793,0xe3cfc0,0xbfae96,0xd8d2c4],roofs=[0xd9622b,0xc9542a,0xe07a3c],items=[];
for(let x=-62;x<62;x+=4.2)for(let z=-13;z<56;z+=4.2){const px=x+(rnd()-.5)*1.5,pz=z+(rnd()-.5)*1.5;if(rnd()<.15||Math.hypot(px,pz)<10)continue;items.push({x:px,z:pz,w:2.4+rnd()*1.2,d:2.4+rnd()*1.2,h:2+rnd()*4.5,c:walls[rnd()*6|0],r:roofs[rnd()*3|0]});}
const bMat=M({map:facT,emissiveMap:litT,emissive:0xffb35a,emissiveIntensity:0});
const B=new THREE.InstancedMesh(new THREE.BoxGeometry(1,1,1).translate(0,.5,0),bMat,items.length);
const R=new THREE.InstancedMesh(new THREE.ConeGeometry(.75,1,4).rotateY(Math.PI/4).translate(0,.5,0),M({map:roofT}),items.length);
const q=new THREE.Quaternion(),cc=new THREE.Color();
items.forEach((b,i)=>{const g=H(b.x,b.z)-.3;
 B.setMatrixAt(i,mm.compose(new THREE.Vector3(b.x,g,b.z),q,new THREE.Vector3(b.w,b.h,b.d)));B.setColorAt(i,cc.set(b.c));
 R.setMatrixAt(i,mm.compose(new THREE.Vector3(b.x,g+b.h,b.z),q,new THREE.Vector3(b.w*1.1,1.3,b.d*1.1)));R.setColorAt(i,cc.set(b.r));});
scene.add(B,R);

// tepi seberang + masjid
const far=new THREE.Group(),fm=M({map:facT,color:0xc8c0b4,emissiveMap:litT,emissive:0xffb35a,emissiveIntensity:0});
for(let x=-100;x<100;x+=3.5){const h=3+rnd()*5,m=new THREE.Mesh(new THREE.BoxGeometry(3,h,3),fm);m.position.set(x,.3+h/2,-90-rnd()*8);far.add(m);}
const fa=(g,c,x,y,z)=>{const m=new THREE.Mesh(g,M({color:c}));m.position.set(x,y,z);far.add(m);};
fa(new THREE.SphereGeometry(6,32,16,0,6.283,0,1.5708),0x8f98a6,-22,6,-92);fa(new THREE.CylinderGeometry(6,6.5,6,32),0xd6cdbd,-22,3,-92);
[-9,9].forEach(dx=>{fa(new THREE.CylinderGeometry(.5,.7,22,12),0xe0d9cc,-22+dx,11,-92);fa(new THREE.ConeGeometry(.8,3,12),0x7d8794,-22+dx,23.5,-92);});
scene.add(far);

// perahu + camar
const boats=[0,1,2,3,4].map(i=>{const g=new THREE.Group();const h=new THREE.Mesh(new THREE.BoxGeometry(4,.9,1.5),M({color:0xf2efe8})),c=new THREE.Mesh(new THREE.BoxGeometry(1.6,1,1.2),M({color:i%2?0xd9622b:0x3a5f8a}));c.position.set(.3,.9,0);g.add(h,c);g.position.z=-22-i*9;scene.add(g);return g;});
const gulls=[0,1,2,3,4,5,6,7].map(i=>{const g=new THREE.Group(),w=new THREE.MeshBasicMaterial({color:0xffffff}),L=new THREE.Mesh(new THREE.BoxGeometry(1.6,.06,.45).translate(.8,0,0),w),Rr=new THREE.Mesh(new THREE.BoxGeometry(1.6,.06,.45).translate(-.8,0,0),w);g.add(L,Rr);g.userData={L,R:Rr};scene.add(g);return g;});

// ================= KAMERA PER SHOT =================
const shots=[
 t=>({p:lv([-34,5,-52],[-10,10,-28],t),l:[0,Y0+11,0],fov:45}),
 t=>{const a=lerp(1.2,3,t),r=lerp(27,23,t);return{p:[Math.sin(a)*r,lerp(18,15,t),Math.cos(a)*r],l:[0,Y0+13,0],fov:40};},
 t=>({p:lv([3,Y0+2.5,8],[5,Y0+27,16],t),l:lv([0,Y0+7,0],[0,Y0+27,0],t),fov:55}),
 t=>({p:lv([-48,20,42],[48,19,24],t),l:lv([-12,9,12],[12,Y0+12,0],t),fov:62}),
 t=>({p:lv([30,3,-40],[-10,4.5,-22],t),l:lv([4,Y0+14,0],[-4,Y0+16,0],t),fov:38}),
 t=>({p:lv([0,24,24],[0,52,84],t),l:lv([0,Y0+10,-6],[0,5,-30],t),fov:42})];
// palet waktu: subuh → pagi → siang → senja → malam
const K=[0,300,600,760,900];
const SKY=[0xf3cdb0,0xbcd9f2,0xa6cdf2,0xf2a06b,0x1c2a4a].map(c=>new THREE.Color(c)),SUN=[0xffc99a,0xfff0d8,0xffffff,0xff9a55,0x6b7fc0].map(c=>new THREE.Color(c));
const SI=[.9,1.1,1.25,.95,.3],SY=[8,28,48,7,12],HI=[.7,.85,.9,.6,.5];
const kfn=(a,f)=>{let i=0;while(i<3&&f>=K[i+1])i++;return lerp(a[i],a[i+1],ease(clamp((f-K[i])/(K[i+1]-K[i]))));};
const kfc=(a,f,o)=>{let i=0;while(i<3&&f>=K[i+1])i++;return o.lerpColors(a[i],a[i+1],ease(clamp((f-K[i])/(K[i+1]-K[i]))));};
const WD=new THREE.Color(0x2a2118),WL=new THREE.Color(0xffc062),WBASE=new THREE.Color(0x4a86b8),tmp=new THREE.Color();
function renderFrame(f){
 let i=0;while(i<5&&f>=S[i+1])i++;const t=clamp((f-S[i])/(S[i+1]-S[i])),c=shots[i](i===3?t:ease(t));
 c.p[1]=Math.max(c.p[1],H(c.p[0],c.p[2])+2);cam.position.set(...c.p);cam.lookAt(...c.l);
 if(cam.fov!==c.fov){cam.fov=c.fov;cam.updateProjectionMatrix();}
 kfc(SKY,f,scene.background);scene.fog.color.copy(scene.background);hemi.color.copy(scene.background);
 kfc(SUN,f,sun.color);sun.intensity=kfn(SI,f);sun.position.set(45,kfn(SY,f),55);hemi.intensity=kfn(HI,f);
 water.material.color.copy(WBASE).lerp(scene.background,.3);waterT.offset.set(f*.0012,f*.0007);
 const lit=ease(clamp((f-690)/100));bMat.emissiveIntensity=lit*1.1;fm.emissiveIntensity=lit;winMat.color.copy(WD).lerp(WL,lit);
 boats.forEach((b,k)=>{b.position.x=((f*(.35+k*.1)+k*40)%160)-80;b.position.y=.7+Math.sin(f*.08+k)*.08;b.rotation.z=Math.sin(f*.06+k)*.03;});
 gulls.forEach((g,k)=>{const a=f*.012*(k%2?1:-1)+k,r=14+k*2;g.position.set(Math.sin(a)*r,Y0+24+Math.sin(f*.03+k)*2,Math.cos(a)*r);g.rotation.y=a+(k%2?1:-1)*1.5708;const w=Math.sin(f*.55+k)*.6;g.userData.L.rotation.z=w;g.userData.R.rotation.z=-w;});
 renderer.render(scene,cam);
}

return {renderFrame,dispose(){renderer.dispose();}};
}
