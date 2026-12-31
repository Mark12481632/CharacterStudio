'use strict';
const board = document.querySelector('#board');
const people = JSON.parse(board.dataset.people);
const photos = JSON.parse(board.dataset.photos);
const cards = [...board.querySelectorAll('.panel')];
const pick = document.querySelector('#pick-chapter');
const chapter = pick.value;
const save = document.querySelector('#save-board');
const propose = document.querySelector('#propose');
const statusLine = document.querySelector('#status');
const progress = document.querySelector('#progress');
const field = (card, name) => card.querySelector('[name="' + name + '"]');
const names = card => [...new Set(field(card,'characters').value.split(',').map(s => s.trim()).filter(Boolean))];
let busy = false;
let art = null;

function count() {
  if (!progress) return;
  const approved = cards.filter(card => field(card,'approved').checked).length;
  progress.textContent = approved + ' of ' + cards.length + ' approved';
}

function showPeople(card, refs) {
  const list = card.querySelector('.portraits');
  list.replaceChildren();
  for (const name of names(card)) {
    const person = people.find(p => p.name.toLowerCase() === name.toLowerCase());
    const row = document.createElement('div');
    const label = document.createElement('b');
    label.textContent = name;
    row.append(label);
    list.append(row);
    if (!person?.options.length) {
      const missing = document.createElement('small');
      missing.textContent = 'No portrait linked · See Manage characters';
      row.append(missing);
      continue;
    }
    const image = document.createElement('img');
    image.alt = name;
    image.loading = 'lazy';
    const select = document.createElement('select');
    select.dataset.person = person.id;
    select.setAttribute('aria-label',name + ' portrait');
    const previous = refs[person.id] ?? person.refs[0];
    if (!person.options.includes(previous)) select.add(new Option('Choose a portrait',''));
    for (const id of person.options) select.add(new Option(photos[id],String(id)));
    select.value = person.options.includes(previous) ? String(previous) : '';
    const display = () => {
      image.hidden = !select.value;
      if (select.value) image.src = '/characters/' + select.value;
    };
    select.onchange = display;
    display();
    row.append(image,select);
  }
}

function portraits(card) {
  const result = {};
  for (const select of card.querySelectorAll('select[data-person]')) {
    if (select.value) result[select.dataset.person] = Number(select.value);
  }
  return result;
}

for (const card of cards) {
  const saved = JSON.parse(card.dataset.portraits);
  showPeople(card,saved);
  if (!save) continue;
  const approval = field(card,'approved');
  const current = portraits(card);
  if (Object.keys({...saved,...current}).some(id => saved[id] !== current[id])) {
    approval.checked = false;
    board.dataset.dirty = 'true';
    statusLine.textContent = 'Portrait mappings changed. Check the affected illustrations and save again.';
  }
  card.oninput = event => {
    if (event.target !== approval) approval.checked = false;
    if (event.target === field(card,'characters')) showPeople(card,portraits(card));
    board.dataset.dirty = 'true';
    statusLine.textContent = '';
    count();
    art?.refresh();
  };
}
count();
function collect(card) {
  return {
    description:field(card,'description').value,
    dialogue:field(card,'dialogue').value,
    caption:field(card,'caption').value,
    characters:names(card), portraits:portraits(card),
    approved:field(card,'approved').checked
  };
}

async function submit(action) {
  if (busy) return;
  const data = {action,chapter,revision:Number(board.dataset.revision)};
  if (action === 'propose') {
    data.replace = Boolean(cards.length);
    if (data.replace && !confirm('Permanently remove all generated images, edits and approvals for this chapter with a new AI proposal? Writing charges apply.')) return;
  } else {
    for (const card of cards) if (field(card,'approved').checked && !field(card,'description').reportValidity()) return;
    data.panels = cards.map(collect);
  }
  board.inert = busy = true;
  statusLine.textContent = action === 'propose' ? 'Planning illustrations from the chapter…' : 'Saving storyboard…';
  try {
    const result = await send(data);
    delete board.dataset.dirty;
    statusLine.textContent = 'Storyboard saved.';
    if (action === 'propose') location.replace(location.pathname+'?chapter='+encodeURIComponent(chapter));
    else { save.textContent = 'Saved ✓'; art?.update(result.versions); }
  } catch (error) {
    statusLine.textContent = error.message;
    statusLine.scrollIntoView({block:'center'});
  } finally {
    board.inert = busy = false;
  }
}
if (save) {
  save.onclick = () => submit('save');
  board.oninput = () => { if (board.dataset.dirty) save.textContent = 'Save storyboard'; };
}
if (propose) propose.onclick = () => submit('propose');
pick.onchange = () => {
  const target = pick.value;
  pick.value = chapter;
  location.assign(location.pathname + '?chapter=' + encodeURIComponent(target));
};
window.addEventListener('beforeunload', event => {
  if (board.dataset.dirty || busy) {
    event.preventDefault();
    event.returnValue = true;
  }
});

async function send(data) {
    const response = await fetch(location.pathname,{
      method:'POST',body:JSON.stringify(data),
      headers:{'Content-Type':'application/json','X-Studio':'1','X-Account':document.body.dataset.account}
    });
    const result = await response.json().catch(() => null);
    if (!response.ok || !result?.revision) throw Error(result?.error || 'Check your session before retrying.');
    board.dataset.revision = String(result.revision);
    return result;
}

function setupArt() {
  const quality = document.querySelector('#art-quality');
  const style = document.querySelector('#art-style');
  const batch = document.querySelector('#batch');
  const viewer = document.querySelector('#viewer');
  const grid = document.querySelector('#review-grid');
  const rendering = document.querySelector('#rendering');
  const stop = document.querySelector('#stop');
  const review = document.querySelector('#review-images');
  let versions = cards.map(card => JSON.parse(card.dataset.versions));
  const selected = [];
  let stopped = false;
  const approved = index => save && field(cards[index],'approved').checked;
  const pending = () => cards.map((_,i)=>i).filter(i=>approved(i) && !versions[i].length);
  const price = n => '$' + ((quality.value === 'low' ? 0.02157 : 0.21072)*n).toFixed(3);
  const node = (tag,text) => {
    const el = document.createElement(tag);
    if (text) el.textContent = text;
    return el;
  };
  const button = (text,fn) => {
    const el = node('button',text);
    el.onclick = fn;
    return el;
  };
  const defaultVersion = items => items.find(v=>v.state==='accepted') || items.at(-1);
  function image(v,clean=false) {
    const img = node('img');
    img.alt = 'Storyboard illustration';
    img.loading = 'lazy';
    img.src = board.dataset.art + v.id + (clean ? '?clean=1' : '?revision='+board.dataset.revision);
    return img;
  }
  function view(entries,title) {
    viewer.querySelector('h2').textContent = title;
    grid.replaceChildren();
    for (const {i,v,clean} of entries) {
      const figure = node('figure');
      figure.append(image(v,clean),node('figcaption','Panel '+(i+1)+' · Version '+(versions[i].indexOf(v)+1)+' · '+v.state+' · '+v.style+' · '+v.quality+' — '+v.description));
      grid.append(figure);
    }
    viewer.showModal();
    viewer.scrollTop = 0;
  }
  document.querySelector('#close-viewer').onclick = () => viewer.close();
  review.onclick = () => view(versions.flatMap((items,i) => items.length ? [{i,v:defaultVersion(items)}] : []),'Chapter review · accepted or latest');
  function positionBubbles(i,v) {
    if (busy) return;
    if (board.dataset.dirty) return fail('Save the storyboard before editing lettering.');
    const path = board.dataset.art + v.id;
    const revision = board.dataset.revision;
    openLetteringEditor(path,path+'?clean=1',async (url,data) => {
      data.set('revision',revision);
      const response = await fetch(url,{method:'POST',body:data,
        headers:{'X-Studio':'1','X-Account':document.body.dataset.account}});
      const result = await response.json().catch(()=>null);
      if (!response.ok || !result) throw Error(result?.error || 'Reopen the storyboard and check your login.');
      return result;
    }, result => {
      board.dataset.revision = String(result.revision);
      const card = cards[i];
      const {dialogue,caption,approved} = result.lettering;
      field(card,'dialogue').value = dialogue;
      field(card,'caption').value = caption;
      field(card,'approved').checked = approved;
      selected[i] = v.id;
      update(result.versions,i);
      count();
      statusLine.textContent = approved ? 'Lettering saved.' : 'Lettering saved. Review and approve the panel again.';
    });
  }
  function paint(i) {
    const card = cards[i];
    const area = card.querySelector('.versions');
    const items = versions[i];
    area.replaceChildren();
    if (!items.length) {
      const placeholder = node('div','No image yet');
      placeholder.className = 'placeholder';
      area.append(placeholder);
      return;
    }
    const v = items.find(item=>item.id===selected[i]) || defaultVersion(items);
    const zoom = button('',()=>view([{i,v}],'Illustration '+(i+1)));
    zoom.className = 'zoom';
    zoom.title = 'Enlarge';
    zoom.append(image(v));
    const menu = node('select');
    menu.setAttribute('aria-label','Panel '+(i+1)+' image version');
    items.forEach((item,n)=>menu.add(new Option('V'+(n+1)+' · '+item.state+' · '+item.quality+' · '+item.style,item.id)));
    menu.value = v.id;
    menu.oninput = e => e.stopPropagation();
    menu.onchange = () => { selected[i] = menu.value; paint(i); };
    const actions = node('div');
    actions.className = 'bar';
    actions.append(button('Enlarge',zoom.onclick),button('Without text',()=>view([{i,v,clean:true}],'Original artwork')));
    if (items.length>1) actions.append(button('Compare',()=>view(items.map(item=>({i,v:item})),'Compare versions')));
    if (save) {
      if (typeof openLetteringEditor === 'function' &&
          (field(card,'dialogue').value.trim() || field(card,'caption').value.trim())) {
        actions.append(button('Edit text & positions',()=>positionBubbles(i,v)));
      }
      if (v.state!=='accepted') actions.append(button('Accept image',()=>change(i,'accept-image',v.id)));
      if (v.state!=='rejected') actions.append(button('Reject',()=>change(i,'reject-image',v.id)));
    }
    area.append(zoom,menu,actions);
    const accepted = items.findIndex(item=>item.state==='accepted');
    if (accepted!==-1) {
      const label = node('p','✓ Version '+(accepted+1)+' accepted');
      label.className='accepted';
      area.append(label);
    }
    if (v.description!==field(card,'description').value.trim()) area.append(node('p','Created from an earlier description.'));
  }
  function refresh() {
    review.disabled = !versions.some(items=>items.length);
    if (!save) return;
    const todo = pending();
    const dirty = Boolean(board.dataset.dirty);
    batch.disabled = !todo.length || dirty;
    batch.textContent = 'Generate approved ('+todo.length+')';
    document.querySelector('#estimate').textContent = (dirty ? 'Save your changes before generating. ' : '') +
      'Estimated image output: '+price(1)+' each · '+price(todo.length)+' for this batch, plus prompt and reference input charges. USD.';
    cards.forEach((card,i)=>{
      const generate = card.querySelector('.generate');
      generate.disabled = !approved(i) || dirty;
      generate.textContent = !approved(i) ? 'Approve panel first' : dirty ? 'Save storyboard first' :
        (versions[i].length ? 'Regenerate' : 'Generate image')+' · '+price(1);
    });
  }
  function update(items,index) {
    versions = items;
    if (index===undefined) cards.forEach((_,i)=>paint(i));
    else paint(index);
    refresh();
  }
  function request(action,index,options) {
    return send({action,index,chapter,revision:Number(board.dataset.revision),...options});
  }
  function fail(msg) {
    statusLine.textContent = msg;
    statusLine.scrollIntoView({block:'center'});
  }
  async function change(i,action,version) {
    if (busy) return;
    if (board.dataset.dirty) return fail('Save the storyboard first to keep your edits.');
    const deleting = action==='delete-panel';
    if (deleting && !confirm('Delete panel '+(i+1)+' and all its image versions? Its passage will remain with the adjacent panel.')) return;
    board.inert = busy = true;
    try {
      const result = await request(action,i,{version,confirm:deleting});
      if (version) {
        update(result.versions,i);
        statusLine.textContent = 'Image decision saved.';
      } else {
        const target = Math.min(result.versions.length,i+(['duplicate','after'].includes(action)?2:1));
        location.replace(location.pathname+'?chapter='+encodeURIComponent(chapter)+'&rev='+result.revision+'#panel-'+target);
      }
    } catch(error) { fail(error.message); }
    finally { board.inert = busy = false; }
  }
  stop.onclick = () => { stopped = true; stop.disabled = true; stop.textContent = 'Stopping after this image…'; };
  async function generate(indices) {
    if (busy || board.dataset.dirty || !indices.length) return;
    const options = {style:style.value,quality:quality.value,paid:true};
    const numbers = indices.map(i=>i+1).join(', ');
    if (!confirm('Generate '+indices.length+' image(s) for panel(s) '+numbers+'?\n'+style.selectedOptions[0].textContent+' · '+quality.selectedOptions[0].textContent+
      '\nEstimated output '+price(indices.length)+' USD, plus text and portrait input charges. OpenAI receives image descriptions and selected references.')) return;
    board.inert = busy = true;
    stopped = false;
    rendering.hidden = false;
    stop.hidden = indices.length<2;
    stop.disabled = false;
    stop.textContent = 'Stop after this image';
    statusLine.textContent = '';
    let done = 0;
    let failure;
    try {
      for (const i of indices) {
        if (stopped) break;
        rendering.querySelector('span').textContent = 'Generating panel '+(i+1)+' · '+(done+1)+' of '+indices.length+'…';
        const result = await request('generate',i,{...options,regenerate:Boolean(versions[i].length)});
        const notice = cards[i].querySelector('.generation-error');
        notice.hidden = true;
        notice.textContent = '';
        selected[i]=result.versions[i].at(-1).id;
        update(result.versions,i);
        done++;
      }
      statusLine.textContent = done+' image(s) saved for review.'+(stopped ? ' Batch stopped.' : '');
    } catch(error) {
      const index = indices[done];
      const summary = 'Panel '+(index+1)+' · Image generation failed.' +
        (indices.length > 1 ? ' Batch stopped. '+done+' of '+indices.length+' completed.' : '');
      statusLine.textContent = summary;
      failure = cards[index].querySelector('.generation-error');
      failure.textContent = summary+'\n'+error.message+'\nCheck saved versions before retrying.';
    } finally {
      rendering.hidden = true;
      board.inert = busy = false;
      if (failure) {
        failure.hidden = false;
        failure.scrollIntoView({block:'center'});
      }
    }
  }
  if (save) {
    const prefs = 'story-art-' + board.dataset.art;
    for (const control of [quality,style]) {
      const key = prefs + control.id;
      const stored = window.sessionStorage?.getItem(key);
      if (stored && [...control.options].some(option=>option.value===stored)) control.value = stored;
      control.onchange = () => {
        window.sessionStorage?.setItem(key,control.value);
        refresh();
      };
    }
    batch.onclick = () => generate(pending());
    cards.forEach((card,i)=>{
      card.querySelector('.generate').onclick = ()=>generate([i]);
      card.querySelectorAll('[data-edit]').forEach(el=>el.onclick=()=>change(i,el.dataset.edit));
    });
  }
  update(versions);
  return {refresh,update};
}
if (board.dataset.art && cards.length) art = setupArt();
