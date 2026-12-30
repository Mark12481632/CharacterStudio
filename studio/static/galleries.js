'use strict';

function removalMessage(selected) {
  const last = selected.filter(item => item.dataset.refs === '1');
  let message = 'Remove ' + selected.length + ' selected from this gallery?';
  if (last.length) {
    message += '\n\nThis permanently deletes ' + last.length +
      ' image(s), including their saved prompts and originals. Existing PDFs containing them will become read-only. This cannot be undone.';
  } else {
    message += ' They will remain in their other galleries.';
  }
  return {message, last};
}

function setupGalleries() {
  const feedback = document.querySelector('#feedback');
  if (!feedback) return;
  feedback.textContent = sessionStorage.getItem('gallery-feedback') || '';
  sessionStorage.removeItem('gallery-feedback');
  const switcher = document.querySelector('#switch-album');
  if (switcher) switcher.onchange = () => location.assign('/?album=' + switcher.value + '#gallery');
  const bulk = document.querySelector('#bulk');
  const boxes = [...document.querySelectorAll('.pick input')];
  const picked = () => boxes.filter(box => box.checked);
  if (bulk) {
    const all = document.querySelector('#select-page');
    const refresh = () => {
      const count = picked().length;
      const create = document.querySelector('#create-pdf');
      if (create) {
        const url = new URL(create.href);
        url.searchParams.delete('image');
        picked().forEach(box => url.searchParams.append('image',box.value));
        create.href = url.href;
      }
      all.checked = count === boxes.length;
      all.indeterminate = count > 0 && !all.checked;
      document.querySelector('#selected-total').textContent = count + ' selected';
      bulk.querySelectorAll('button').forEach(button => button.disabled = !count);
    };
    boxes.forEach(box => box.onchange = refresh);
    all.onchange = () => {
      boxes.forEach(box => box.checked = all.checked);
      refresh();
    };
    refresh();
  }

  let working = false;
  for (const form of document.querySelectorAll('form[data-organise]')) {
    form.onsubmit = async event => {
      event.preventDefault();
      if (working || !event.submitter) return;
      const button = event.submitter;
      const action = button.value;
      const data = new FormData(form);
      data.set('action', action);
      const managing = !form.dataset.page;
      if (action === 'delete') {
        if (managing) {
          if (!confirm('Delete “' + button.dataset.name + '”? Images found only here will return to Gallery.')) return;
        } else {
          const {message,last} = removalMessage(form === bulk ? picked() : [button]);
          if (!confirm(message)) return;
          last.forEach(item => data.append('permanent', item.dataset.image || item.value));
        }
      }
      working = true;
      button.disabled = true;
      try {
        const response = await fetch(form.getAttribute('action'), {method:'POST',headers:{'X-Studio':'1','X-Account':document.body?.dataset.account},body:data});
        const result = await response.json();
        if (!response.ok) throw Error(result.error || 'Unable to update gallery.');
        const messages = {
          create:'Gallery created.', rename:'Gallery renamed.',
          delete: managing ? 'Gallery deleted. Returned to Gallery: ' + result.returned + '.' :
            'Removed: ' + result.removed + '. Permanently deleted: ' + result.deleted + '.',
          move:'Moved: ' + result.removed + '.',
          copy:'Added: ' + result.added + '. Already there: ' + (data.getAll('image').length - result.added) + '.'
        };
        sessionStorage.setItem('gallery-feedback',messages[action]);
        if (managing) location.reload();
        else location.replace('/?album='+data.get('album')+'&page='+form.dataset.page+'&updated='+Date.now()+'#gallery');
      } catch(error) {
        feedback.textContent = error.message;
        feedback.scrollIntoView({block:'nearest'});
        working = false;
        button.disabled = false;
      }
    };
  }
}
setupGalleries();
