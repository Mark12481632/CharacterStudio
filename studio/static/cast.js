'use strict';
const form = document.querySelector('#cast-form');
const statusLine = document.querySelector('#status');
const refs = [...form.querySelectorAll('[name=ref]')];
const select = form.elements.namedItem('default');
const candidate = document.querySelector('#candidate');
const generate = document.querySelector('#generate');
const save = document.querySelector('#save');
let generated = null;
let dirty = false;
let busy = false;

function refreshOptions() {
  const current = select.value || select.dataset.first;
  const checked = refs.filter(input => input.checked);
  select.replaceChildren(...checked.map(input => new Option(input.parentElement.textContent.trim(), input.value)));
  if (checked.some(input => input.value === current)) select.value = current;
  document.querySelector('#default-label').hidden = !checked.length;
}
if (select) {
  refreshOptions();
  refs.forEach(input => input.onchange = refreshOptions);
  document.querySelector('#find').oninput = event => {
    const filter = event.target.value.toLowerCase().trim();
    refs.forEach(input => input.parentElement.hidden = !input.parentElement.textContent.toLowerCase().includes(filter));
  };
}
form.oninput = event => { if (event.target.name) dirty = true; };
window.addEventListener('beforeunload', event => {
  if (dirty || busy) { event.preventDefault(); event.returnValue = true; }
});

async function send(data, preview = false) {
  if (busy) return;
  busy = true;
  form.inert = true;
  statusLine.textContent = preview ? 'Generating one portrait… Keep this tab open.' : 'Saving…';
  try {
    const response = await fetch(location.pathname + (preview ? '/preview' : ''), {
      method:'POST', body:data, headers:{'X-Studio':'1','X-Account':document.body.dataset.account}
    });
    if (!response.ok) throw Error((await response.json().catch(() => null))?.error || 'Check your login and reopen the story.');
    if (preview) {
      if (response.headers.get('Content-Type') !== 'image/png') throw Error('Expected a portrait. Check your session.');
      generated = await response.blob();
      candidate.querySelector('img').src = URL.createObjectURL(generated);
      candidate.hidden = false;
      generate.hidden = true;
      dirty = true;
      save.textContent = 'Accept portrait and save character';
      statusLine.textContent = 'Review the portrait before saving.';
    } else {
      const result = await response.json();
      dirty = false;
      location.replace(location.pathname + (result.person ? '?person=' + result.person : ''));
    }
  } catch (error) {
    statusLine.textContent = error.message + (preview ? ' Check usage before retrying.' : '');
  } finally {
    busy = false;
    form.inert = false;
  }
}
if (generate) {
  generate.onclick = () => {
    const data = new FormData(form);
    if (!form.reportValidity()) return;
    const hasDetails = data.get('description').trim() || [...form.querySelectorAll('.physical-profile input')].some(input => input.value.trim());
    if (!hasDetails || !data.get('portrait').trim()) {
      statusLine.textContent = 'Enter an appearance description and a new image name first.';
      return;
    }
    if (!confirm('Send this description to OpenAI for one paid portrait? Estimated US$0.03 plus prompt costs.')) return;
    data.set('approve','yes');
    send(data,true);
  };
  document.querySelector('#discard').onclick = () => {
    const image = candidate.querySelector('img');
    URL.revokeObjectURL(image.src);
    image.removeAttribute('src');
    candidate.hidden = true;
    generate.hidden = false;
    generated = null;
    save.textContent = 'Save character';
    statusLine.textContent = 'Preview discarded.';
  };
}
form.onsubmit = event => {
  event.preventDefault();
  const data = new FormData(form);
  if (generated) data.set('generated',generated,'portrait.png');
  send(data);
};
const remove = document.querySelector('#remove');
if (remove) remove.onclick = () => {
  if (!confirm('Remove this character from the story? Library portraits will remain.')) return;
  const data = new FormData(form);
  data.set('action','remove');
  send(data);
};
