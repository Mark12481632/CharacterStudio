'use strict';

async function pdfRequest(path, data) {
  const response = await fetch(path, {method:'POST', headers:{'X-Studio':'1','X-Account':document.body?.dataset.account}, body:data});
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) throw Error(result?.error || 'Unable to update the PDF. Check the server.');
  return result;
}

function reorder(order, from, to) {
  if (from < 0 || to < 0 || from >= order.length || to >= order.length) return;
  order.splice(to, 0, order.splice(from, 1)[0]);
}

function setupPDFs() {
  const warning = document.querySelector('#pdf-error');
  const report = error => {
    warning.textContent = error.message;
    warning.scrollIntoView({block:'nearest'});
  };
  if (warning.textContent) report(Error(warning.textContent));
  for (const button of document.querySelectorAll('.delete-pdf')) {
    button.onclick = async () => {
      if (!confirm('Permanently delete this PDF? Gallery images will remain intact.')) return;
      try {
        await pdfRequest(button.dataset.path);
        location.replace('/pdfs');
      } catch(error) { report(error); }
    };
  }
  const form = document.querySelector('#pdf-plan');
  if (!form) return;
  const list = document.querySelector('#pdf-pages');
  const generate = document.querySelector('#generate-pdf');
  const sources = [...document.querySelectorAll('.pdf-source')];
  const order = list.dataset.order.split(',').filter(Boolean);
  let drag = null;
  function refresh() {
    generate.disabled = !order.length;
    document.querySelector('#page-count').textContent = '(' + order.length + ')';
    const numbers = new Map(order.map((id,index) => [id,index+1]));
    for (const source of sources) {
      const n = numbers.get(source.dataset.id);
      source.setAttribute('aria-pressed', String(Boolean(n)));
      source.querySelector('span').textContent = n || '';
    }
    list.replaceChildren();
    order.forEach((id,index) => {
      const row = document.createElement('li');
      row.draggable = true;
      row.textContent = String(index+1);
      const img = document.createElement('img');
      img.src = '/gallery/' + id;
      img.alt = 'Image ' + id;
      img.draggable = false;
      img.loading = 'lazy';
      row.append(img);
      const control = (label,icon,disabled,action) => {
        const button = document.createElement('button');
        button.type = 'button';
        button.textContent = icon;
        button.setAttribute('aria-label',label + ' page ' + (index+1));
        button.disabled = disabled;
        button.onclick = () => {
          action();
          refresh();
          list.children[order.indexOf(id)]?.scrollIntoView({block:'nearest'});
        };
        row.append(button);
      };
      control('Move up','↑',index===0,()=>reorder(order,index,index-1));
      control('Move down','↓',index===order.length-1,()=>reorder(order,index,index+1));
      control('Remove','×',false,()=>order.splice(index,1));
      row.ondragstart = event => {
        drag = index;
        event.dataTransfer.setData('text/plain', id);
        event.dataTransfer.effectAllowed = 'move';
      };
      row.ondragend = () => { drag = null; };
      row.ondragover = event => { if (drag !== null) event.preventDefault(); };
      row.ondrop = event => {
        event.preventDefault();
        if (drag === null) return;
        reorder(order,drag,index);
        drag = null;
        refresh();
      };
      list.append(row);
    });
  }
  for (const source of sources) source.onclick = () => {
    const id = source.dataset.id;
    if (order.includes(id)) order.splice(order.indexOf(id),1);
    else order.push(id);
    refresh();
  };
  refresh();
  form.onsubmit = async event => {
    event.preventDefault();
    if (!order.length || generate.disabled) return;
    const data = new FormData(form);
    order.forEach(id => data.append('image',id));
    const label = generate.textContent;
    generate.textContent = 'Generating…';
    form.inert = true;
    try {
      const result = await pdfRequest(form.action,data);
      location.replace('/pdfs#pdf-' + result.id);
    } catch(error) {
      form.inert = false;
      generate.textContent = label;
      report(error);
    }
  };
}
setupPDFs();
