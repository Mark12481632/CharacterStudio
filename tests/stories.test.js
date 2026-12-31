const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const script = fs.readFileSync('studio/static/stories.js', 'utf8');

class Control {
  dataset = {};
  children = [];
  value = '';
  selectedIndex = 0;
  setAttribute() {}
  append(...items) { this.children.push(...items); }
  replaceChildren(...items) { this.children = items; }
  querySelector() { return new Control(); }
  querySelectorAll(tag) {
    return this.children.flatMap(child => child.tag === tag ? [child] : child.querySelectorAll(tag));
  }
}

function setup(genres) {
  const story = {
    genres, confirmed:false, interpretation:'', history:[],
    chapters:[{id:'first', title:'One', prose:'', approved:false}]
  };
  const controls = {};
  const get = id => controls[id] ??= new Control();
  get('workspace').dataset = {story:JSON.stringify(story), revision:'1'};
  const calls = [];
  const main = new Control();
  const context = {
    window:{addEventListener(){}}, Option:Control,
    location:{pathname:'/stories/test',search:'?new=1'}, history:{replaceState(){}},
    document:{
      getElementById(id) {
        if (id === 'books') return null;
        return get(id);
      },
      body:{dataset:{account:'22'}},
      querySelector(selector) { return selector === 'main' ? main : null; },
      createElement(tag) { return Object.assign(new Control(), {tag}); }
    },
    async fetch(path, options) {
      assert.equal(path,'/stories/test');
      assert.equal(options.headers['X-Account'],'22');
      assert.equal(options.headers['X-Studio'],'1');
      const data = JSON.parse(options.body);
      calls.push(data);
      if (data.action === 'interpret') {
        story.interpretation = data.message ? 'Frozen mystery' : '';
        story.history.push({task:'interpret',message:data.message,brief:story.interpretation,
          discussion:data.message ? 'Ready to save.' : 'Where is it set?'});
      }
      if (data.action === 'confirm') story.confirmed = true;
      if (data.action === 'opening') story.history.push({
        task:'opening', discussion:'Idea', proposal:'Snow', decision:'pending', chapter:'first'
      });
      if (data.action === 'accept') story.history[data.turn].decision = 'accepted';
      return {ok:true,json:async () => structuredClone({story,revision:data.revision+1})};
    }
  };
  vm.runInNewContext(script, context);
  return {calls, get, click:action => get('workspace').onclick({target:{dataset:{action}}})};
}

const settle = () => new Promise(resolve => setImmediate(resolve));

for (const genres of [[], ['noir','icepunk']]) {
  test('Opening waits for brief confirmation, genres = ' + genres.length, async () => {
    const {calls, get, click} = setup(genres);
    await settle();
    assert.deepEqual(calls.map(c => c.action), ['interpret']);
    assert.equal(get('latest').children.at(-1).textContent, 'Where is it set?');
    assert.equal(get('start').hidden, true);
    get('reply').value = 'Frozen cities';
    click('interpret');
    await settle();
    assert.equal(calls.at(-1).message, 'Frozen cities');
    assert.equal(get('reply').value, '');
    assert.equal(get('draft-text').textContent, 'Frozen mystery');
    assert.equal(get('start').hidden, false);
    get('reply').value = 'Wait';
    click('confirm');
    assert.equal(calls.length, 2);
    get('reply').value = '';
    click('confirm');
    await settle();
    assert.deepEqual(calls.slice(-2).map(c => c.action), ['confirm','opening']);
    assert.equal(get('review').hidden, true);
    assert.equal(get('conversation').hidden, false);
    assert.equal(get('writing').hidden, false);
    assert.equal(get('prose').value, '');
    get('history').querySelectorAll('textarea')[0].value = 'Mist';
    get('history').querySelectorAll('button')[0].onclick();
    await settle();
    assert.equal(calls.at(-1).action,'accept');
    assert.equal(calls.at(-1).passage,'Mist');
    assert.equal(calls.at(-1).revision,calls.length);
    assert.equal(get('status').textContent,'Saved');
  });
}

test('Portrait choices preserve the default, filter by image name and send only after approval', async () => {
  const inputs = ['Winter', 'Summer'].map((textContent, i) => ({
    value:String(i+1), checked:true, parentElement:{textContent}
  }));
  const select = new Control();
  select.dataset.first = '2';
  const nodes = {};
  const get = key => nodes[key] ??= new Control();
  const form = get('#cast-form');
  form.elements = {namedItem:() => select};
  form.querySelectorAll = () => inputs;
  form.reportValidity = () => true;
  const img = {};
  get('#candidate').querySelector = () => img;
  const requests = [];
  let approve = false;
  const context = {
    document:{querySelector:get,body:{dataset:{account:'1'}}},
    window:{addEventListener(){}},
    location:{pathname:'/stories/test/characters'},
    Option:class {constructor(label,value){this.label=label;this.value=value;}},
    FormData:class extends Map {constructor(){super([['description','Pilot'],['portrait','Alex']]);}},
    confirm:() => approve,
    URL:{createObjectURL:()=>'blob:preview',revokeObjectURL(){}},
    fetch: async (path,options) => {
      requests.push([path,options]);
      return {ok:true,headers:{get:()=>'image/png'},blob:async ()=>'bytes'};
    }
  };
  vm.runInNewContext(fs.readFileSync('studio/static/cast.js','utf8'),context);
  assert.equal(select.value,'2');
  get('#find').oninput({target:{value:'summ'}});
  assert.equal(inputs[0].parentElement.hidden,true);
  assert.equal(inputs[0].checked,true);
  inputs[1].checked=false;
  inputs[1].onchange();
  assert.deepEqual(Array.from(select.children,c=>c.value),['1']);
  get('#generate').onclick();
  assert.equal(requests.length,0);
  approve=true;
  get('#generate').onclick();
  await settle();
  assert.equal(requests[0][0],'/stories/test/characters/preview');
  assert.equal(requests[0][1].body.get('approve'),'yes');
  assert.equal(img.src,'blob:preview');
  assert.equal(requests.length,1);
});

test('Storyboard edits reopen only the changed panel and save partial approvals', async () => {
  const cards = ['Rain','Snow'].map(value => {
    const fields = {
      description:{value,reportValidity:()=>true},characters:{value:''},
      dialogue:{value:''},caption:{value:''},approved:{checked:true}
    };
    return {fields,dataset:{portraits:'{}'},querySelectorAll:()=>[],
      querySelector:q => q === '.portraits' ? new Control() : fields[q.split('"')[1]]};
  });
  const nodes = {};
  const get = id => nodes[id] ??= new Control();
  const board = get('#board');
  board.dataset = {people:'[]',photos:'{}',revision:'5'};
  board.querySelectorAll = () => cards;
  get('#pick-chapter').value = 'two';
  let sent;
  const context = {
    document:{querySelector:get,body:{dataset:{account:'1'}}},
    window:{addEventListener(){}},location:{pathname:'/stories/book/storyboard'},
    fetch:async (path,opts) => {
      sent=JSON.parse(opts.body);
      return {ok:true,json:async()=>({revision:6})};
    }
  };
  vm.runInNewContext(fs.readFileSync('studio/static/storyboard.js','utf8'),context);
  cards[0].fields.caption.value='Evening';
  cards[0].oninput({target:cards[0].fields.caption});
  assert.equal(get('#progress').textContent,'1 of 2 approved');
  await get('#save-board').onclick();
  assert.equal(sent.chapter,'two');
  assert.deepEqual(sent.panels.map(p=>p.approved),[false,true]);
  assert.equal(sent.panels[0].caption,'Evening');
  assert.equal(board.dataset.revision,'6');
  assert.equal(board.dataset.dirty,undefined);
});

test('Image batches require confirmation, skip existing and unapproved panels and stop between requests', async () => {
  const get = {};
  const node = () => {
    const el = new Control();
    el.add = child => el.append(child);
    el.scrollIntoView = () => {};
    return el;
  };
  const query = id => get[id] ??= node();
  const board = query('#board');
  board.dataset = {art:'/stories/book/art/',people:'[]',photos:'{}',revision:'5'};
  const version = {description:'image',id:'original',quality:'low',state:'accepted',style:'graphic'};
  const versions = [[version],[],[],[]];
  const cards = versions.map((items,i) => {
    const fields = {};
    const card = node();
    card.dataset = {portraits:'{}',versions:JSON.stringify(items)};
    card.querySelector = q => fields[q] ??= node();
    card.querySelector('[name="approved"]').checked=i!==1;
    card.querySelector('[name="description"]').value='image';
    return card;
  });
  board.querySelectorAll = () => cards;
  query('#pick-chapter').value='first';
  query('#art-quality').value='low';
  query('#art-style').value='graphic';
  for(const id of ['#art-quality','#art-style']) query(id).selectedOptions=[{textContent:query(id).value}];
  let allow=false;
  const calls=[];
  const context = {
    window:{addEventListener(){}},location:{pathname:'/stories/book/storyboard'},
    document:{querySelector:query,createElement:node,body:{dataset:{account:'1'}}},
    Option:Control,
    confirm:message=>{assert.match(message,/USD/);return allow;},
    fetch:async (path,opts)=>{
      const data=JSON.parse(opts.body);
      calls.push(data);
      versions[data.index].push({...version,id:'new',state:'available'});
      query('#stop').onclick();
      return {ok:true,json:async()=>({versions, revision:6})};
    }
  };
  vm.runInNewContext(fs.readFileSync('studio/static/storyboard.js','utf8'),context);
  assert.equal(query('#batch').textContent,'Generate approved (2)');
  await query('#batch').onclick();
  assert.equal(calls.length,0);
  allow=true;
  await query('#batch').onclick();
  assert.deepEqual(calls.map(d=>d.index),[2]);
  assert.equal(calls[0].paid,true);
  assert.equal(query('#batch').textContent,'Generate approved (1)');
  assert.equal(board.dataset.revision,'6');
  const notice = cards[3].querySelector('.generation-error');
  let scrolled = false;
  notice.scrollIntoView = () => { scrolled = true; };
  const success = context.fetch;
  context.fetch = async () => ({ok:false,json:async()=>({error:'Provider declined request'})});
  await query('#batch').onclick();
  assert.equal(scrolled,true);
  assert.equal(notice.hidden,false);
  assert.match(notice.textContent,/Panel 4.*failed[.]\nProvider declined request/);
  assert.equal(cards[2].querySelector('.generation-error').hidden,true);
  context.fetch = success;
  await cards[3].querySelector('.generate').onclick();
  assert.equal(notice.hidden,true);
  assert.equal(notice.textContent,'');
  assert.equal(board.inert,false);
});
