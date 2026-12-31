const scene = document.querySelector('#scene');
const promptBox = document.querySelector('#prompt');
const refs = document.querySelector('#refs');
const notice = document.querySelector('output');
// A running server can still have the previous template cached after an update.
let rejection = document.querySelector('#rejection');
if (!rejection) {
  rejection = document.createElement('div');
  rejection.id = 'rejection';
  rejection.hidden = true;
  rejection.setAttribute('role', 'alert');
  scene.querySelector('button').before(rejection);
}
const quality = document.querySelector('#quality');
if (quality && sessionStorage.getItem('studio-quality') === 'low') quality.value = 'low';
if (quality) quality.onchange = () => sessionStorage.setItem('studio-quality', quality.value);
const storyId = scene.elements?.namedItem?.('story')?.value;
const draft = 'studio-draft-' + document.body?.dataset.scope + (storyId ? '-' + storyId : '');
promptBox.value = sessionStorage.getItem(draft) || '';

async function post(url, data, signal) {
  const response = await fetch(url, {method:'POST', headers:{'X-Studio':'1','X-Account':document.body?.dataset.account}, body:data, signal});
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) throw Error(result?.error || 'Request failed. Check the server and upload size.');
  return result;
}

let version = 0;
function preview() {
  sessionStorage.setItem(draft, promptBox.value);
  const current = ++version;
  refs.textContent = 'Checking references…';
  setTimeout(async () => {
    if (current !== version) return;
    try {
      const {names, missing} = await post('/matches', new FormData(scene));
      if (current === version && missing?.length) {
        refs.textContent = 'Choose or generate a portrait in Manage characters for ' + missing.join(', ') + '.';
        return;
      }
      if (current === version) refs.textContent = names.length ? 'Attaching: ' + names.map((name,i) => 'Image ' + (i+1) + ' = ' + name).join(' · ') : 'No photos attached. Mention a character by name.';
    } catch {
      if (current === version) refs.textContent = 'Reference preview unavailable.';
    }
  }, 180);
}
document.querySelectorAll('.appearance').forEach(select => select.onchange = () => {
  const face = document.getElementById(select.dataset.face);
  face.hidden = !select.value;
  if (select.value) face.src = '/characters/' + select.value;
  preview();
});
promptBox.oninput = preview;
preview();
document.querySelectorAll('.insert').forEach(button => button.onclick = () => {
  const space = /\S$/.test(promptBox.value.slice(0,promptBox.selectionStart)) ? ' ' : '';
  promptBox.setRangeText(space + button.textContent + ' ', promptBox.selectionStart, promptBox.selectionEnd, 'end');
  promptBox.focus();
  preview();
});
for (const form of document.forms) if (form.dataset.organise === undefined) form.onsubmit = async event => {
  event.preventDefault();
  if (form.action.includes('/remove/') && !confirm('Remove this reference photo?')) return;
  const data = new FormData(form);
  const controls = document.querySelectorAll('form :enabled, button.insert, button.reuse');
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(), 330000);
  const start = Date.now();
  let timer;
  try {
    controls.forEach(el => el.disabled = true);
    if (form === scene) {
      rejection.hidden = true;
      const tick = () => {
        const seconds = Math.floor((Date.now() - start) / 1000);
        notice.textContent = 'Generating… ' + Math.floor(seconds / 60) + ':' +
          String(seconds % 60).padStart(2, '0') + ' · Keep this tab open.';
      };
      tick();
      timer = setInterval(tick, 1000);
    } else {
      notice.textContent = 'Saving…';
    }
    if (form === scene && /\b(?:caption|says|thinks|sfx|bell)[ \t]*:/i.test(promptBox.value)) {
      const check = await post('/matches', data, controller.signal);
      if (!check.localLettering || (/\b(?:sfx|bell)[ \t]*:/i.test(promptBox.value) && !check.localSfx)) throw Error('Restart CharacterStudio and refresh this page to enable local lettering.');
    }
    await post(form.action, data, controller.signal);
    if (form === scene) sessionStorage.removeItem(draft);
    location.replace(form === scene ? '/?' + (storyId ? 'story=' + encodeURIComponent(storyId) + '&' : '') + 'new=' + Date.now() + '#gallery' : '/?updated=' + Date.now());
  } catch (error) {
    const message = controller.signal.aborted
      ? 'The browser stopped waiting. Check the gallery before retrying. The server may still finish.'
      : error.message;
    if (form === scene) {
      notice.textContent = '';
      rejection.hidden = false;
      rejection.textContent = message;
      rejection.scrollIntoView({block:'nearest'});
    } else {
      notice.textContent = message;
    }
  } finally {
    clearTimeout(deadline);
    clearInterval(timer);
    controls.forEach(el => el.disabled = false);
  }
};

document.querySelectorAll('.reuse').forEach(button => button.onclick = () => {
  const saved = button.closest('article').querySelector('.saved-prompt').textContent;
  if (promptBox.value && promptBox.value !== saved && !confirm('Replace the current draft?')) return;
  promptBox.value = saved;
  document.querySelector('#mode').value = button.dataset.mode;
  quality.value = 'high';
  quality.onchange();
  preview();
  promptBox.focus();
  scene.scrollIntoView({block:'start'});
});
