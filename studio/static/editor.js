'use strict';

function moveItem(item, drag, x, y) {
  const clamp = value => Math.max(0, Math.min(1023, Math.round(value)));
  if (drag.pointer) {
    item.target = [clamp(x), clamp(y)];
    return;
  }
  const [l,t,r,b] = item.rect;
  const left = Math.min(clamp(x - drag.dx), 1023 - (r-l));
  const top = Math.min(clamp(y - drag.dy), 1023 - (b-t));
  item.rect = [left,top,left+r-l,top+b-t];
}

function setupEditor(dialog) {
  const get = sel => dialog.querySelector(sel);
  const canvas = get('canvas');
  const ctx = canvas.getContext('2d');
  const part = get('#part'), words = get('#words'), status = get('#edit-status');
  const save = get('#save-edit'), cancel = get('#cancel-edit');
  const effects = get('#sfx-controls');
  const size = get('#sfx-size'), angle = get('#sfx-angle'), color = get('#sfx-color');
  function showStyle(style) {
    if (!effects) return;
    effects.hidden = !style;
    if (!style) return;
    size.value = style.size;
    angle.value = style.rotation;
    color.value = style.color;
    get('#size-label').textContent = style.size + ' px';
    get('#angle-label').textContent = style.rotation + '°';
  }
  let state;

  function paint(s) {
    ctx.clearRect(0,0,1024,1024);
    ctx.drawImage(s.photo,0,0,1024,1024);
    ctx.drawImage(s.layer,0,0);
    const current = s.items[s.index];
    const [x,y,r,b] = current.rect;
    ctx.strokeStyle = '#088b72';
    ctx.lineWidth = 3;
    ctx.setLineDash([9,6]);
    ctx.strokeRect(x,y,r-x,b-y);
    ctx.setLineDash([]);
    if (current.target) {
      ctx.beginPath();
      ctx.arc(...current.target,14,0,Math.PI*2);
      ctx.fillStyle = '#088b72';
      ctx.fill();
      ctx.strokeStyle = 'white';
      ctx.stroke();
    }
  }

  function select(index) {
    state.index = index;
    part.value = String(index);
    words.value = state.items[index].text;
    showStyle(state.items[index].style);
    paint(state);
  }

  function fields(s) {
    const data = new FormData();
    if (s.items) data.set('items',JSON.stringify(s.items.map(item => ({
      text:item.text, pos:item.rect.slice(0,2), target:item.target, style:item.style
    }))));
    return data;
  }

  // Coalesce pointer moves while the local renderer is drawing a frame.
  async function update(s) {
    save.disabled = true;
    s.pending = true;
    if (s.busy) return;
    s.busy = true;
    while (s.pending && state === s) {
      s.pending = false;
      try {
        const result = await s.request(s.path + '/preview', fields(s));
        const bytes = Uint8Array.from(atob(result.layer), c => c.charCodeAt(0));
        const layer = await createImageBitmap(new Blob([bytes],{type:'image/png'}));
        if (state !== s) { layer.close(); return; }
        s.layer?.close();
        s.layer = layer;
        if (!s.items) {
          part.replaceChildren(...result.items.map((item,i) => new Option((i+1)+' · '+item.label,i)));
          s.items = result.items;
          words.disabled = part.disabled = false;
          select(0);
        }
        if (!s.pending) {
          s.items = result.items;
          status.textContent = '';
          save.disabled = false;
        }
        paint(s);
      } catch (error) {
        if (state === s) status.textContent = error.message;
      }
    }
    s.busy = false;
  }

  async function open(path, original, request, saved) {
    const s = state = {path, request, saved, photo:new Image(), index:0};
    ctx.clearRect(0,0,1024,1024);
    showStyle(null);
    words.value = '';
    part.replaceChildren();
    words.disabled = part.disabled = save.disabled = true;
    cancel.disabled = false;
    status.textContent = 'Opening original…';
    dialog.showModal();
    s.photo.src = original;
    try {
      await s.photo.decode();
      if (state === s) await update(s);
    } catch {
      if (state === s) status.textContent = 'Unable to load the original photograph.';
    }
  }
  document.querySelectorAll('button.edit').forEach(button => button.onclick = () => {
    const path = button.dataset.path;
    return open(path,path+'/original',post,() => {
      button.closest('article').querySelector('img').src = path+'?edited='+Date.now();
    });
  });

  function point(event) {
    const bounds = canvas.getBoundingClientRect();
    return [(event.clientX-bounds.left)*1024/bounds.width,(event.clientY-bounds.top)*1024/bounds.height];
  }
  canvas.onpointerdown = event => {
    const s = state;
    if (!s?.items || s.saving || !event.isPrimary) return;
    const [x,y] = point(event);
    const target = s.items[s.index].target;
    const pointer = target && Math.hypot(target[0]-x,target[1]-y)<24;
    const contains = ({rect:[l,t,r,b]}) => x>=l && x<=r && y>=t && y<=b;
    if (!pointer && !contains(s.items[s.index])) {
      const index = s.items.findLastIndex(contains);
      if (index < 0) return;
      select(index);
    }
    const [left,top] = s.items[s.index].rect;
    s.drag = {pointer,dx:x-left,dy:y-top,id:event.pointerId};
    canvas.setPointerCapture(event.pointerId);
  };
  canvas.onpointermove = event => {
    const s = state;
    if (!s?.drag || s.drag.id!==event.pointerId || s.saving) return;
    moveItem(s.items[s.index],s.drag,...point(event));
    update(s);
  };
  canvas.onlostpointercapture = () => { if (state) state.drag = null; };
  canvas.ondblclick = () => { words.focus(); words.select(); };
  part.onchange = () => select(Number(part.value));
  words.oninput = () => {
    state.items[state.index].text = words.value;
    update(state);
  };
  if (effects) {
    for (const field of [size,angle,color]) field.oninput = () => {
      if (!state?.items || state.saving) return;
      const style = {size:Number(size.value), rotation:Number(angle.value), color:color.value};
      state.items[state.index].style = style;
      showStyle(style);
      update(state);
    };
  }
  cancel.onclick = () => dialog.close();
  dialog.oncancel = event => { if (state?.saving) event.preventDefault(); };
  dialog.onclose = () => { state?.layer?.close(); state = null; };
  save.onclick = async () => {
    const s = state;
    s.saving = true;
    save.disabled = cancel.disabled = part.disabled = words.disabled = true;
    try {
      const result = await s.request(s.path+'/save',fields(s));
      s.saved(result);
      dialog.close();
    } catch (error) {
      s.saving = false;
      save.disabled = cancel.disabled = part.disabled = words.disabled = false;
      status.textContent = error.message;
    }
  };
  return open;
}
const openLetteringEditor = setupEditor(document.querySelector('#editor'));
