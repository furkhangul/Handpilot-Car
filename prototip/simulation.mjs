import * as THREE from 'three';
import { OrbitControls } from 'three/addons/OrbitControls.js';
import { previewSnapshot, visualState } from './simulation-state.mjs';

const $ = id => document.getElementById(id);
const sceneEl = $('scene');
const fallback = $('scene-fallback');
const els = {
  sceneMode: $('scene-mode'), direction: $('direction'), scenarios: $('scenarios'),
  handStage: $('hand-stage'), handName: $('hand-pose-name'), handHint: $('hand-pose-hint'),
  handView: $('hand-view-label'), handSignal: $('hand-signal-label'), feedLabel: $('laptop-feed-label')
};
const POSE_LABELS = {
  stop:['EL YOK','El 0,5 sn görünmezse araç durur'],
  forward:['YUMRUK','İleri sürüş · başparmak kapalı'],
  reverse:['AÇIK AVUÇ','Yavaş geri sürüş'],
  left:['BAŞPARMAK SOL','Hareket halindeyken sola kavis'],
  right:['BAŞPARMAK SAĞ','El sırtı görünür · yalnız başparmak sağa açık'],
  handLost:['EL KAYBI','Güvenli duruş'],
  linkLost:['BAĞLANTI KAYBI','Sinyal kesildi · araç durur']
};
const HAND_CYCLE = ['forward','left','right','reverse','stop'];
let scenario = 'stop';
let driveDirection = 0;
let preview = previewSnapshot(scenario);
let renderer, scene, camera, orbit, car, wheels, lights;
let frame = 0, lastFrame = 0;
let mounted = false;
const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)');

function material(color, metalness=0, roughness=.65) { return new THREE.MeshStandardMaterial({ color, metalness, roughness }); }
function box(w,h,d,color,x,y,z,metalness=0) {
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(w,h,d), material(color,metalness));
  mesh.position.set(x,y,z); car.add(mesh); return mesh;
}
function cylinder(radius,height,color,x,y,z,rotationZ=0) {
  const mesh = new THREE.Mesh(new THREE.CylinderGeometry(radius,radius,height,24), material(color,.2,.6));
  mesh.rotation.z = rotationZ; mesh.position.set(x,y,z); car.add(mesh); return mesh;
}
function wheel(x,z) {
  const pivot = new THREE.Group(); pivot.position.set(x,.43,z); car.add(pivot);
  const tire = new THREE.Mesh(new THREE.CylinderGeometry(.44,.44,.27,32), material(0x1b1d1c,0,.95));
  tire.rotation.z = Math.PI/2; pivot.add(tire);
  const hub = new THREE.Mesh(new THREE.CylinderGeometry(.29,.29,.275,12), material(0xe6bd18,0,.55));
  hub.rotation.z = Math.PI/2; pivot.add(hub);
  const cap = new THREE.Mesh(new THREE.CylinderGeometry(.085,.085,.28,16), material(0x222524,.55,.45));
  cap.rotation.z = Math.PI/2; pivot.add(cap);
  wheels.push({pivot,x});
}
function buildCar() {
  car = new THREE.Group(); scene.add(car); wheels=[];
  const chassis = box(2.18,.19,3.45,0x25282a,0,.57,0);
  chassis.material.roughness=.82;
  box(1.94,.10,2.0,0x925936,0,.80,.25); // photographed pertinax board
  box(1.45,.085,.60,0x202c2b,0,.91,.35);
  box(.73,.055,.45,0x969f95,0,.99,.35,.5); // ESP32 shield
  box(.42,.05,.38,0x283d33,-.60,.93,.75); // driver module
  box(.29,.10,.62,0x2e7eb9,.69,.94,.68); // converter
  box(.22,.16,.25,0x48bd68,.64,1.01,-.15);
  box(.22,.16,.25,0x48bd68,.34,1.01,-.15);
  box(.75,.13,1.12,0x151b19,-.63,.91,-.78); // battery holder
  for (let i=0;i<2;i++) {
    const battery = cylinder(.16,1.0,0x9da59c,-.81+i*.36,1.08,-.78,Math.PI/2);
    battery.rotation.z=0; battery.rotation.x=Math.PI/2;
    box(.3,.025,.3,0x8bdc3b,-.81+i*.36,1.23,-.48);
  }
  // Motor housings and axle positions are illustrative, not dimensional drawings.
  for(const x of [-1.20,1.20]) for(const z of [-1.23,1.23]) wheel(x,z);
  for(const x of [-.63,.63]) {
    box(.3,.25,.48,0xd7bd65,x,.62,-1.35);
    box(.38,.18,.12,0xe9efdb,x,.83,-1.70);
  }
  box(.55,.045,.18,0xd9ff43,0,.75,-1.75); // front marker
  const antenna = new THREE.Mesh(new THREE.CylinderGeometry(.012,.012,.65,8), material(0x91d8ca));
  antenna.position.set(.2,1.36,.43); car.add(antenna);
  const led = new THREE.Mesh(new THREE.SphereGeometry(.045,12,8),new THREE.MeshStandardMaterial({color:0xff563e,emissive:0xff2816,emissiveIntensity:2}));
  led.position.set(.54,1.06,.46); car.add(led);
  car.rotation.y=-.18;
  return car;
}
function setupScene() {
  if (mounted) return;
  mounted=true;
  try {
    renderer = new THREE.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'});
    renderer.setPixelRatio(Math.min(window.devicePixelRatio||1,1.75));
    renderer.outputColorSpace=THREE.SRGBColorSpace;
    renderer.setSize(sceneEl.clientWidth,sceneEl.clientHeight);
    renderer.domElement.addEventListener('webglcontextlost', event => {event.preventDefault(); fallback.hidden=false; cancelAnimationFrame(frame);});
    sceneEl.appendChild(renderer.domElement);
    scene = new THREE.Scene();
    scene.fog = new THREE.Fog(0x11201a,9,18);
    camera = new THREE.PerspectiveCamera(38,sceneEl.clientWidth/sceneEl.clientHeight,.1,100);
    camera.position.set(6,5.5,7.4);
    orbit = new OrbitControls(camera,renderer.domElement);
    orbit.target.set(0,.48,0); orbit.minDistance=4.4; orbit.maxDistance=12;
    orbit.maxPolarAngle=Math.PI/2.05; orbit.enableDamping=!reducedMotion.matches;
    orbit.update();
    lights = new THREE.HemisphereLight(0xb9e8ce,0x25342c,2.4); scene.add(lights);
    const key = new THREE.DirectionalLight(0xffffff,2.4); key.position.set(3,7,5); scene.add(key);
    const rim = new THREE.DirectionalLight(0xb0ff84,1.0); rim.position.set(-5,3,-4); scene.add(rim);
    const floor = new THREE.Mesh(new THREE.PlaneGeometry(250,250),material(0x17231e,0,.95));
    floor.rotation.x=-Math.PI/2; floor.position.y=-.04; scene.add(floor);
    const grid = new THREE.GridHelper(200,220,0x435849,0x283a30); grid.position.y=-.02; scene.add(grid);
    const ring = new THREE.Mesh(new THREE.RingGeometry(2.9,2.92,96),new THREE.MeshBasicMaterial({color:0x536d52,side:THREE.DoubleSide,transparent:true,opacity:.55}));
    ring.rotation.x=-Math.PI/2;ring.position.y=.005;scene.add(ring);
    buildCar();
    const resize = () => { if(!renderer) return; const w=Math.max(1,sceneEl.clientWidth), h=Math.max(1,sceneEl.clientHeight); camera.aspect=w/h;camera.updateProjectionMatrix();renderer.setSize(w,h); };
    const observer = new ResizeObserver(resize);observer.observe(sceneEl);window._handpilotResize=observer;
    lastFrame=performance.now();
    const animate = now => {
      if (!renderer) return;
      const dt=Math.min((now-lastFrame)/1000,.06);lastFrame=now;
      const snap=preview;
      const v=visualState(snap,Date.now());
      if (!reducedMotion.matches && document.visibilityState==='visible') {
        const wheelRate=v.wheelRate;
        for(const w of wheels){ const inner=(v.turn==='L'&&w.x<0)||(v.turn==='R'&&w.x>0); w.pivot.rotation.x-=wheelRate*dt*(inner?.4:1); }
        if (wheelRate) {
          const yawRate=(v.turn==='L'?.52:v.turn==='R'?-.52:0)*(snap?.command.d===-1?-1:1);
          const midYaw=car.rotation.y+yawRate*dt/2;
          const travel=(snap?.command.d||0)*Math.abs(wheelRate)*.20*dt;
          car.position.x-=Math.sin(midYaw)*travel;
          car.position.z-=Math.cos(midYaw)*travel;
          car.rotation.y+=yawRate*dt;
        }
        car.position.y=Math.sin(now/700)*.012;
        const targetX=car.position.x, targetZ=car.position.z;
        const follow=1-Math.exp(-dt*1.5);
        const dx=(targetX-orbit.target.x)*follow, dz=(targetZ-orbit.target.z)*follow;
        orbit.target.x+=dx;orbit.target.z+=dz;camera.position.x+=dx;camera.position.z+=dz;
      }
      orbit.update();renderer.render(scene,camera);frame=requestAnimationFrame(animate);
    };frame=requestAnimationFrame(animate);
  } catch (error) { console.error('3B sahne açılamadı:',error);fallback.hidden=false; }
}
function renderUi(){
  const v=visualState(preview,Date.now());
  const pose=scenario;
  const poseText=POSE_LABELS[pose];
  els.handStage.dataset.pose=pose;
  els.handView.textContent=pose==='linkLost'?'BAĞLANTI / KESİLDİ':pose==='right'?'SAĞ EL / EL SIRTI':pose==='stop'||pose==='handLost'?'SAĞ EL / SANAL':'SAĞ EL / AVUÇ İÇİ';
  els.handSignal.textContent=pose==='linkLost'?'× SİNYAL YOK':'● KAMERA ÖNÜ';
  els.feedLabel.textContent=pose==='linkLost'?'SİNYAL KESİLDİ / EL GÖSTERİLMİYOR':pose==='right'?'EL SIRTI / BAŞPARMAK SAĞA':'EL POZU / TEMSİLÎ KAMERA GÖRÜNÜMÜ';
  els.handName.textContent=poseText[0];
  els.handHint.textContent=(pose==='left'||pose==='right')&&driveDirection===0?'Önce yumruk veya açık avuç seç':poseText[1];
  els.handStage.setAttribute('aria-label',`Sanal el: ${els.handName.textContent}. Sonraki poza geç`);
  els.scenarios.querySelectorAll('button').forEach(b=>b.classList.toggle('is-active',b.dataset.scenario===scenario));
  els.sceneMode.textContent=v.commandText;
  const back=preview.command.d===-1;
  els.direction.textContent=v.turn==='L'?(back?'↙':'↖'):v.turn==='R'?(back?'↘':'↗'):preview.command.d===1?'↑':back?'↓':'■';
}
// Gerçek sistemde ayrı bir durdurma hareketi yok: el 0,5 sn görünmezse araç durur (config.HAND_LOST_STOP_S).
const HAND_LOST_STOP_MS=500;
let stopTimer=null;
function chooseScenario(next){
  clearTimeout(stopTimer);stopTimer=null;
  const wasMoving=preview.command.speed>0;
  if(next==='forward')driveDirection=1;
  if(next==='reverse')driveDirection=-1;
  if(next==='stop'||next==='handLost'||next==='linkLost')driveDirection=0;
  scenario=next;
  if((next==='stop'||next==='handLost')&&wasMoving){
    renderUi(); // El görünmüyor; araç 0,5 sn son komutla devam eder, sonra durur.
    stopTimer=setTimeout(()=>{stopTimer=null;preview=previewSnapshot(scenario,Date.now(),0);renderUi();},HAND_LOST_STOP_MS);
    return;
  }
  preview=previewSnapshot(scenario,Date.now(),driveDirection);renderUi();
}
els.scenarios.addEventListener('click',event=>{const b=event.target.closest('button[data-scenario]');if(b)chooseScenario(b.dataset.scenario);});
els.handStage.addEventListener('click',()=>{const index=HAND_CYCLE.indexOf(scenario);chooseScenario(HAND_CYCLE[(index+1)%HAND_CYCLE.length]);});
$('reset-view').addEventListener('click',()=>{if(!camera||!orbit)return;camera.position.set(6+car.position.x,5.5,7.4+car.position.z);orbit.target.set(car.position.x,.48,car.position.z);orbit.update();});
window.addEventListener('pagehide',()=>{cancelAnimationFrame(frame);window._handpilotResize?.disconnect();orbit?.dispose();if(scene){scene.traverse(obj=>{obj.geometry?.dispose();if(obj.material){(Array.isArray(obj.material)?obj.material:[obj.material]).forEach(m=>m.dispose());}});}renderer?.dispose();renderer?.domElement.remove();renderer=null;});
setupScene();renderUi();
