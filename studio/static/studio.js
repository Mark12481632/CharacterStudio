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
const draft = 'studio-draft';
promptBox.value = sessionStorage.getItem(draft) || '';

async function post(url, data, signal) {
  const response = await fetch(url, {method:'POST', headers:{'X-Studio':'1'}, body:data, signal});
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
      const {names} = await post('/matches', new FormData(scene));
      if (current === version) refs.textContent = names.length ? 'Attaching: ' + names.join(', ') : 'No photos attached. Mention a character by name.';
    } catch {
      if (current === version) refs.textContent = 'Reference preview unavailable.';
    }
  }, 180);
}
promptBox.oninput = preview;
preview();
document.querySelectorAll('.insert').forEach(button => button.onclick = () => {
  const space = /\S$/.test(promptBox.value.slice(0,promptBox.selectionStart)) ? ' ' : '';
  promptBox.setRangeText(space + button.textContent + ' ', promptBox.selectionStart, promptBox.selectionEnd, 'end');
  promptBox.focus();
  preview();
});
for (const form of document.forms) form.onsubmit = async event => {
  event.preventDefault();
  if (form.action.includes('/remove/') && !confirm('Remove this reference photo?')) return;
  const galleryPage = form.dataset.page;
  if (galleryPage && !confirm('Permanently delete this gallery image and its saved prompt? This cannot be undone.')) return;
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
    if (form === scene && /\b(?:caption|says|thinks)[ \t]*:/i.test(promptBox.value)) {
      const check = await post('/matches', data, controller.signal);
      if (!check.localLettering) throw Error('Restart CharacterStudio and refresh this page to enable local lettering.');
    }
    await post(form.action, data, controller.signal);
    if (galleryPage) {
      location.replace('/?page=' + galleryPage + '&updated=' + Date.now() + '#gallery');
      return;
    }
    if (form === scene) sessionStorage.removeItem(draft);
    location.replace(form === scene ? '/?new=' + Date.now() + '#gallery' : '/?updated=' + Date.now());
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

document.querySelectorAll('.aim').forEach(select => {
  const img = select.closest('article').querySelector('img');
  select.onchange = () => img.classList.toggle('aiming', select.value !== '');
  img.parentElement.onclick = async event => {
    if (!select.value) return;
    event.preventDefault();
    if (select.disabled) return;
    const bounds = img.getBoundingClientRect();
    const data = new FormData();
    data.set('index', select.value);
    data.set('x', Math.floor(1024 * (event.clientX - bounds.left) / bounds.width));
    data.set('y', Math.floor(1024 * (event.clientY - bounds.top) / bounds.height));
    select.disabled = true;
    try {
      await post(select.dataset.url, data);
      img.src = img.parentElement.href + '?aim=' + Date.now();
      select.value = '';
      select.onchange();
      notice.textContent = '';
    } catch (error) {
      notice.textContent = error.message;
    } finally {
      select.disabled = false;
    }
  };
});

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
