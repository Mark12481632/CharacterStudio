const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const script = fs.readFileSync('studio/static/studio.js', 'utf8');

function setup(legacy) {
  const panel = {setAttribute() {}, scrollIntoView() {}};
  const button = {disabled:false, before(el) { assert.equal(el, panel); }};
  const scene = {action:'/generate', dataset:{}, querySelector:() => button};
  const elements = {'#scene':scene, '#prompt':{}, '#refs':{}, output:{},
    '#rejection':legacy ? null : panel};
  const state = {scene, prompt:elements["#prompt"], panel, button, notice:elements.output, posts:0};
  vm.runInNewContext(script, {
    document:{
      forms:[scene, {action:'/gallery/1/delete', dataset:{page:'1'}}],
      createElement:() => panel,
      querySelector:key => elements[key],
      querySelectorAll:key => key.startsWith('form ') ? [button] : []
    },
    sessionStorage:{getItem(){}, setItem(){}, removeItem(){}},
    location:{replace(url){ state.redirect = url; }},
    FormData:class {}, AbortController,
    setInterval(fn){state.tick = fn; return 1;},
    clearInterval(){state.tick = null;},
    setTimeout(fn,ms){if (ms === 330000) state.timeout = fn;},
    clearTimeout(){},
    fetch(url, {signal}) {
      if (url === '/matches') return {ok:true,json:async () => ({names:[]})};
      assert.equal(url, '/generate');
      state.posts++;
      return new Promise((resolve, reject) => {
        signal.addEventListener('abort', () => reject(signal.reason));
        state.finish = error => resolve({ok:!error, json:async () => ({error})});
      });
    }
  });
  return state;
}

for (const legacy of [true,false]) {
  test('generation with a gallery entry, legacy template = ' + legacy, async () => {
    const s = setup(legacy);
    const request = s.scene.onsubmit({preventDefault(){}});
    assert.equal(s.posts, 1);
    assert.equal(s.button.disabled, true);
    assert.match(s.notice.textContent, /Generating.*0:00/);
    s.finish();
    await request;
    assert.match(s.redirect, /#gallery$/);
    assert.equal(s.tick, null);
  });
}

test('rejection and timeout both restore controls without automatic retries', async () => {
  const s = setup(true);
  const request = s.scene.onsubmit({preventDefault(){}});
  s.finish('Rejected');
  await request;
  assert.equal(s.panel.textContent, 'Rejected');
  assert.equal(s.button.disabled, false);
  const retry = s.scene.onsubmit({preventDefault(){}});
  s.timeout();
  await retry;
  assert.match(s.panel.textContent, /stopped waiting/);
  assert.equal(s.button.disabled, false);
  assert.equal(s.posts, 2);
  assert.equal(s.tick, null);
});

test('redirecting a bubble maps a scaled gallery click to PNG coordinates', async () => {
  const img = {parentElement:{href:'/gallery/4'}, classList:{toggle(){}},
    getBoundingClientRect:() => ({left:20,top:10,width:256,height:256})};
  const select = {value:'0',dataset:{url:'/gallery/4/aim'},
    closest:() => ({querySelector:() => img})};
  const requests = [];
  vm.runInNewContext(script, {
    document:{forms:[],querySelector:() => ({}),
      querySelectorAll:key => key === '.aim' ? [select] : []},
    sessionStorage:{getItem(){},setItem(){}},
    setTimeout(){},FormData:Map,
    fetch:async (url,{body}) => {
      requests.push([url, Object.fromEntries(body)]);
      return {ok:true,json:async () => ({})};
    }
  });
  let intercepted = false;
  await img.parentElement.onclick({clientX:84,clientY:170,preventDefault(){intercepted=true;}});
  assert.equal(intercepted,true);
  assert.deepEqual(requests,[['/gallery/4/aim',{index:'0',x:256,y:640}]]);
  assert.match(img.src,/^\/gallery\/4\?aim=/);
  assert.equal(select.value,'');
});

test('a stale server cannot receive marked dialogue for generation', async () => {
  const s = setup(true);
  s.prompt.value = 'Petra says: "Hello!"';
  await s.scene.onsubmit({preventDefault(){}});
  assert.match(s.panel.textContent, /Restart CharacterStudio/);
  assert.equal(s.posts, 0);
  assert.equal(s.button.disabled, false);
});

test('reuse restores the preview prompt and moderation at High without generating', () => {
  const fields = {'#scene':{scrollIntoView(){}}, '#prompt':{focus(){}}, '#mode':{}, '#quality':{}, '#refs':{}, '#rejection':{}};
  const button = {dataset:{mode:'low'},closest:() => ({querySelector:() => ({textContent:'My scene'})})};
  const storage = new Map([['studio-quality','low']]);
  vm.runInNewContext(script, {
    document:{forms:[],querySelector:key => fields[key],querySelectorAll:key => key === '.reuse' ? [button] : []},
    sessionStorage:{getItem:key => storage.get(key),setItem:(key,val) => storage.set(key,val)},
    setTimeout(){}
  });
  assert.equal(fields['#quality'].value,'low');
  button.onclick();
  assert.equal(fields['#prompt'].value,'My scene');
  assert.equal(fields['#mode'].value,'low');
  assert.equal(storage.get('studio-quality'),'high');
});
