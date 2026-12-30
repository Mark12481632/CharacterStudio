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

test('editor drags the body separately from the anchor, then cancels without saving', async () => {
  const button = {dataset:{path:'/gallery/7'}};
  const calls = [];
  const drawing = new Proxy({}, {get:() => () => {}});
  const canvas = {getContext:()=>drawing,setPointerCapture(){},
    getBoundingClientRect:()=>({left:20,top:10,width:512,height:512})};
  const controls = {canvas,'#part':{replaceChildren(){}},'#words':{},'#save-edit':{},'#cancel-edit':{},'#edit-status':{}};
  const dialog = {querySelector:key=>controls[key],showModal(){},close(){this.onclose();}};
  const context = {
    document:{querySelector:()=>dialog,querySelectorAll:()=>[button]},
    Image:class {async decode(){}}, Option:class {}, Blob, atob, FormData:Map,
    createImageBitmap:async()=>({close(){}}),
    post: async (path,fields) => {
      assert.equal(path,'/gallery/7/preview');
      const item = fields.has('items') ? JSON.parse(fields.get('items'))[0] :
        {pos:[100,100],target:[300,500],text:'Test'};
      calls.push(item);
      const [x,y] = item.pos;
      return {layer:'',items:[{...item,rect:[x,y,x+200,y+80]}]};
    }
  };
  vm.runInNewContext(fs.readFileSync('studio/static/editor.js','utf8'),context);
  await button.onclick();
  const point=(x,y)=>({clientX:20+x/2,clientY:10+y/2,isPrimary:true,pointerId:1});
  canvas.onpointerdown(point(150,120));
  canvas.onpointermove(point(200,760));
  canvas.onlostpointercapture();
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(calls[1].pos,[150,740]);
  assert.deepEqual(calls[1].target,[300,500]);
  canvas.onpointerdown(point(300,500));
  canvas.onpointermove(point(420,250));
  await new Promise(resolve=>setImmediate(resolve));
  assert.deepEqual(calls[2].pos,[150,740]);
  assert.deepEqual(calls[2].target,[420,250]);
  controls['#cancel-edit'].onclick();
  assert.equal(calls.length,3);
});

test('bulk removal warns only about last references and Cancel sends nothing', async () => {
  const boxes = [{value:'5',dataset:{refs:'1'}},{value:'9',dataset:{refs:'2'}}];
  const all = {}, feedback = {}, count = {}, button = {value:'delete'};
  const form = {dataset:{page:'1'},querySelectorAll:()=>[button],getAttribute:()=>'/galleries/images'};
  const elements = {'#bulk':form,'#feedback':feedback,'#selected-total':count,'#select-page':all};
  const messages = [], requests = [];
  const context = {
    document:{querySelector:key=>elements[key],querySelectorAll:key=>key==='.pick input'?boxes:[form]},
    sessionStorage:{getItem(){},removeItem(){},setItem(){}},
    FormData:class extends URLSearchParams {constructor(){super('album=1&image=5&image=9');}},
    location:{replace(){}},
    confirm:message=>{messages.push(message);return messages.length>1;},
    fetch:async (url,{body})=>{requests.push(body);return {ok:true,json:async()=>({removed:2,deleted:1})};}
  };
  vm.runInNewContext(fs.readFileSync('studio/static/galleries.js','utf8'),context);
  assert.equal(button.disabled,true);
  all.checked=true;
  all.onchange();
  assert.equal(count.textContent,'2 selected');
  assert.equal(button.disabled,false);
  const event = {preventDefault(){},submitter:button};
  await form.onsubmit(event);
  assert.match(messages[0],/permanently deletes 1/);
  assert.equal(requests.length,0);
  await form.onsubmit(event);
  assert.deepEqual(requests[0].getAll('permanent'),['5']);
  assert.equal(requests[0].get('action'),'delete');
});

test('PDF pages move in both directions without dropping a source', () => {
  const context = {document:{
    querySelectorAll:()=>[], querySelector:key=>key === '#pdf-error' ? {textContent:''} : null
  }};
  vm.runInNewContext(fs.readFileSync('studio/static/pdfs.js','utf8'),context);
  const order = ['8','3','5'];
  context.reorder(order,0,2);
  assert.deepEqual(order,['3','5','8']);
  context.reorder(order,2,0);
  assert.deepEqual(order,['8','3','5']);
});

test('stale servers cannot send SFX or bell text to generation', async () => {
  for (const marker of ['SFX: "BANG!"','BELL: ""']) {
    const s = setup(false);
    s.prompt.value = marker;
    await s.scene.onsubmit({preventDefault(){}});
    assert.match(s.panel.textContent,/Restart CharacterStudio/);
    assert.equal(s.posts,0);
  }
});

test('account forms pass the selected manager action and clear one-time passwords', async () => {
  const username = {}, password = {}, done = {};
  const receipt = {
    querySelector: key => ({b:username,code:password,button:done})[key],
    showModal() { this.open = true; },
    close() { this.onclose(); }
  };
  const form = {action:'/accounts', append(){}, reset(){}};
  const button = {value:'reset'};
  let refreshed = false;
  vm.runInNewContext(fs.readFileSync('studio/static/accounts.js', 'utf8'), {
    document:{
      body:{dataset:{account:'1'}}, forms:[form], querySelector:()=>receipt,
      createElement:()=>({setAttribute(){}})
    },
    confirm:()=>true,
    FormData:class {constructor(source,submitter) { this.submitter = submitter; }},
    location:{reload(){refreshed=true;}},
    fetch:async (path,{body,headers}) => {
      assert.equal(path,'/accounts');
      assert.equal(headers['X-Account'],'1');
      assert.equal(headers['X-Studio'],'1');
      assert.equal(body.submitter,button);
      return {ok:true,json:async()=>({username:'Alex',temporary:'synthetic'})};
    }
  });
  await form.onsubmit({preventDefault(){},submitter:button});
  assert.equal(receipt.open,true);
  assert.equal(username.textContent,'Alex');
  assert.equal(password.textContent,'synthetic');
  done.onclick();
  assert.equal(password.textContent,'');
  assert.equal(refreshed,true);
});

test('other tabs discard drafts and history revalidates after account changes', () => {
  let pageshow,channel,cleared=false,destination;
  vm.runInNewContext(fs.readFileSync('studio/static/session.js','utf8'), {
    window:{BroadcastChannel:true,addEventListener(event,fn){pageshow=fn;}},
    BroadcastChannel:class {constructor(){channel=this;}},
    sessionStorage:{clear(){cleared=true;}},
    location:{replace(url){destination=url;},reload(){destination='reload';}}
  });
  channel.onmessage();
  assert.equal(cleared,true);
  assert.equal(destination,'/');
  pageshow({persisted:true});
  assert.equal(destination,'reload');
});
