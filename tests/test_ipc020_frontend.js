/* Dependency-free DOM test, complemented by tests/ptz_browser_check.py. */
'use strict';
const assert = require('node:assert/strict');
const {test} = require('node:test');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
class Element {
  constructor(){this.hidden=false;this.disabled=false;this.dataset={};this.attrs=new Map();this.children=[];this.events={};this.classList={toggle(){}};this.style={setProperty(){}};}
  setAttribute(k,v){this.attrs.set(k,v);}
  toggleAttribute(k,v){if(v)this.attrs.set(k,'');else this.attrs.delete(k);}
  hasAttribute(k){return this.attrs.has(k);}
  addEventListener(k,v){this.events[k]=v;}
  append(e){this.children.push(e);}
  attachShadow(){const root=new Element();const nodes=new Map();root.querySelector=k=>{if(!nodes.has(k))nodes.set(k,new Element());return nodes.get(k);};this.shadowRoot=root;}
}
const registry=new Map([['more-info-camera',class{}]]);
const customElements={get:k=>registry.get(k),define:(k,v)=>registry.set(k,v),whenDefined:()=>Promise.resolve()};
const store=new Map();const localStorage={getItem:k=>store.get(k)||null,setItem:(k,v)=>store.set(k,v)};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,'../custom_components/xiaomi_camera_native/frontend/camera-controls.js'),'utf8'),{HTMLElement:Element,document:{createElement:()=>new Element(),querySelectorAll:()=>[]},customElements,localStorage,Symbol});
const full={left:'button.left',right:'button.right',up:'button.up',down:'button.down'};
const horizontal={left:'button.left',right:'button.right'};
const make=()=>new (registry.get('xiaomi-camera-ptz-controls'))();
const set=(c,buttons,ready=true,id='camera.test',state='idle',api={callService:async()=>{}})=>c.setContext({entity_id:id,state,attributes:{xiaomi_pan_tilt_buttons:buttons,pan_tilt_ready:ready}},api);
const dirs=c=>Object.keys(c._buttons).filter(k=>!c._buttons[k].hidden);
test('horizontal only / readiness / unavailable / full capability',()=>{const c=make();set(c,horizontal,false);assert.deepEqual(dirs(c),['left','right']);assert(c._buttons.left.disabled);assert(c._buttons.up.hidden);set(c,horizontal);assert(!c._buttons.left.disabled);set(c,full);assert.deepEqual(dirs(c),['up','left','right','down']);set(c,full,true,'camera.test','unavailable');assert(c._buttons.down.disabled);set(c,{up:'bad'});assert.deepEqual(dirs(c),[]);});
test('one command, busy guard, no hidden or unsupported movement',async()=>{const c=make();let release;const calls=[];set(c,horizontal,true,'camera.test','idle',{callService:(...a)=>{calls.push(a);return new Promise(r=>release=r);}});const p=c._press('left');await c._press('right');await c._press('up');assert.equal(calls.length,1);assert.equal(calls[0][0],'button');assert.equal(calls[0][1],'press');assert.equal(calls[0][2].entity_id,'button.left');release();await p;assert(!c._buttons.right.disabled);});
test('stale request must not change next camera; prefs isolated',async()=>{const c=make();let release;set(c,full,true,'camera.a','idle',{callService:()=>new Promise(r=>release=r)});const p=c._press('up');c._preferences.opacity=50;c._persist();set(c,full,true,'camera.b');assert.equal(c._preferences.opacity,35);release();await p;assert(!c._buttons.up.disabled);set(c,full,true,'camera.a');assert.equal(c._preferences.opacity,50);});
