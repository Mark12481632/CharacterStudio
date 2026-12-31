'use strict';

const byId = id => document.getElementById(id);
const statusLine = byId('status');
let busy = false;
let dirty = false;

async function run(operation, progress = 'Working…') {
  if (busy) return;
  busy = true;
  const panel = document.querySelector('dialog[open] form') || document.querySelector('main');
  const notice = panel === document.querySelector('main') ? statusLine : panel.querySelector('[role=alert]');
  notice.textContent = progress;
  panel.inert = true;
  try {
    notice.textContent = (await operation()) || 'Saved';
  } catch (error) {
    notice.textContent = error.message;
  } finally {
    panel.inert = false;
    busy = false;
  }
}

async function post(path, data) {
  const response = await fetch(path, {
    method: 'POST',
    headers: {'Content-Type': 'application/json', 'X-Studio': '1', 'X-Account': document.body.dataset.account},
    body: JSON.stringify(data)
  });
  const result = await response.json().catch(() => null);
  if (!response.ok || !result) throw Error(result?.error || 'Request failed. Check your session and reopen the library.');
  return result;
}

function library() {
  const books = byId('books');
  const form = byId('create').querySelector('form');
  byId('new').onclick = () => byId('create').showModal();
  byId('cancel').onclick = () => byId('create').close();
  form.onsubmit = event => {
    event.preventDefault();
    run(async () => {
      const result = await post('/stories', Object.fromEntries(new FormData(form)));
      location.assign('/stories/' + result.id + '?new=1');
    });
  };
  const title = book => book.querySelector('a').textContent;
  function filter() {
    const key = byId('sort').value;
    const term = byId('search').value.trim().toLocaleLowerCase();
    const stage = byId('stage').value;
    const cards = Array.from(books.children);
    cards.sort((a,b) => key === 'title' ? title(a).localeCompare(title(b)) :
      b.dataset[key].localeCompare(a.dataset[key]));
    for (const card of cards) {
      card.hidden = card.dataset.archived !== byId('shelf').value ||
        (stage && stage !== card.dataset.stage) ||
        !card.querySelector('.description').textContent.toLocaleLowerCase().includes(term);
      books.append(card);
    }
    byId('empty').hidden = cards.some(card => !card.hidden);
  }
  document.querySelector('.filters').oninput = filter;
  byId('view').onclick = event => {
    event.target.textContent = books.classList.toggle('list') ? 'Grid view' : 'List view';
  };
  books.onclick = event => {
    const action = event.target.dataset.action;
    if (!action) return;
    const card = event.target.closest('section');
    const {id, revision, count, turns} = card.dataset;
    const data = {action, revision: Number(revision)};
    if (action === 'rename') {
      data.title = prompt('Story title', title(card));
      if (!data.title) return;
    }
    if (action === 'delete') {
      if (!confirm('Permanently delete “' + title(card) + '”, its brief, ' + count +
        ' chapter(s), all prose, approvals and ' + turns +
        ' conversation turn(s) including proposals? No illustrations or PDFs are attached. This cannot be undone.')) return;
      data.confirm = id;
    }
    run(async () => {
      await post('/stories/' + id, data);
      location.reload();
    });
  };
  filter();
}

function workspace(root) {
  let story = JSON.parse(root.dataset.story);
  let revision = Number(root.dataset.revision);
  let selected = story.chapters[0].id;
  const prose = byId('prose');
  const reply = byId('reply');
  const message = byId('message');
  const chapters = byId('chapter');
  const current = () => story.chapters.find(c => c.id === selected);
  const log = byId('history');
  const taskNames = {opening: 'Opening suggestion', interpret: 'Genre review', summary: 'Summary', division: 'Suggested break', chat: 'AI'};
  function element(tag, text) {
    const node = document.createElement(tag);
    node.textContent = text;
    return node;
  }
  function showTurn(turn, index) {
    const entry = element('div', '');
    const name = story.chapters.find(c => c.id === turn.chapter)?.title || turn.former;
    if (turn.message) entry.append(element('b', 'You'), element('p', turn.message));
    entry.append(element('b', taskNames[turn.task] + (name ? ' · ' + name : '')), element('p', turn.discussion));
    if (turn.proposal) {
      entry.append(element('b', 'Proposed prose · ' + turn.decision));
      if (turn.decision === 'pending' && turn.chapter === selected) {
        const edit = element('textarea', turn.draft ?? turn.proposal);
        edit.dataset.turn = index;
        edit.setAttribute('aria-label', 'Edit proposed prose before accepting');
        entry.append(edit);
        for (const [action, label] of [['accept','Accept and append'], ['reject','Reject']]) {
          const button = element('button', label);
          button.onclick = () => submit(action, {turn:index, passage:edit.value});
          entry.append(button);
        }
      } else {
        entry.append(element('blockquote', turn.proposal));
        if (turn.accepted && turn.accepted !== turn.proposal)
          entry.append(element('b', 'Accepted revision'), element('blockquote', turn.accepted));
      }
    }
    log.append(entry);
  }
  function briefControls() {
    const pending = reply.value.trim().length > 0;
    const ready = Boolean(story.interpretation);
    byId('start').hidden = !ready;
    byId('start').disabled = pending;
    byId('send-reply').disabled = !pending && story.history.length > 0;
    byId('send-reply').textContent = pending || story.history.length ? 'Send' : 'Discuss my idea';
    byId('guide').textContent = pending ? 'Send your reply to update the brief.' :
      ready ? 'Does this match your idea? Save the brief to start writing, or reply with changes.' :
      story.history.length ? 'Reply below. You can also ask the AI to finish the brief with the details it has.' :
      'Discuss your idea with the AI to prepare a brief.';
  }
  function renderBrief() {
    const earlier = byId('brief-history');
    const latest = byId('latest');
    earlier.replaceChildren();
    latest.replaceChildren();
    byId('earlier').hidden = story.history.length < 2;
    story.history.forEach((turn, index) => {
      const last = index === story.history.length - 1;
      const target = last ? latest : earlier;
      if (turn.message) target.append(element('b', 'You'), element('p', turn.message));
      target.append(element('b', 'AI'), element('p', turn.discussion));
      if (!last && turn.brief) target.append(element('p', turn.brief));
    });
    byId('draft').hidden = !story.interpretation ||
      story.history.at(-1)?.discussion === story.interpretation;
    byId('draft-text').textContent = story.interpretation;
    briefControls();
  }
  function render() {
    byId('review').hidden = story.confirmed;
    byId('brief').open = !story.confirmed;
    byId('meaning').textContent = story.confirmed ? story.interpretation : '';
    if (!story.confirmed) renderBrief();
    byId('conversation').hidden = byId('writing').hidden = byId('composer').hidden = !story.confirmed;
    chapters.replaceChildren(...story.chapters.map((c,i) =>
      new Option((i+1) + '. ' + c.title + (c.approved ? ' ✓' : ''), c.id)));
    chapters.value = selected;
    byId('board-link').href = location.pathname + '/storyboard?chapter=' + encodeURIComponent(selected);
    prose.value = current().prose;
    const approved = current().approved;
    byId('approval').dataset.action = approved ? 'draft' : 'approve';
    byId('approval').textContent = approved ? 'Return to draft' : 'Approve chapter';
    byId('state').textContent = approved ? 'Approved' : 'Draft';
    const last = chapters.selectedIndex === story.chapters.length - 1;
    for (const [action, disabled] of Object.entries({up: !chapters.selectedIndex, down:last, merge:last, remove:story.chapters.length===1}))
      root.querySelector('[data-action='+action+']').disabled = disabled;
    log.replaceChildren();
    story.history.forEach(showTurn);
    log.scrollTop = log.scrollHeight;
    dirty = false;
  }
  async function update(action, extra) {
    const edits = {};
    for (const edit of log.querySelectorAll('textarea')) {
      const turn = edit.dataset.turn;
      if (edit.value !== (story.history[turn].draft ?? story.history[turn].proposal)) edits[turn] = edit.value;
    }
    const data = {action, revision, chapter:selected, prose:prose.value, edits, ...extra};
    const result = await post(location.pathname, data);
    story = result.story;
    revision = result.revision;
    const index = story.chapters.findIndex(c => c.id === selected);
    if (index < 0) selected = story.chapters[0].id;
    else if (['add','split'].includes(action)) selected = story.chapters[index+1].id;
    if (action === 'chat') message.value = '';
    if (action === 'interpret') reply.value = '';
    render();
  }
  function submit(action, extra = {}) {
    if (['add','name','split'].includes(action)) {
      extra.offset = prose.selectionStart;
      extra.title = prompt('Chapter title', action === 'name' ? current().title : '');
      if (!extra.title) return;
    }
    if (action === 'remove') {
      if (!confirm('Permanently delete “' + current().title + '” and its prose and storyboard? Conversation will remain.')) return;
      extra.confirm = selected;
    }
    if (action === 'merge' && !confirm('Combine these chapters? The next chapter’s storyboard will be removed.')) return;
    if (action === 'confirm' && (reply.value.trim() || !story.interpretation)) return;
    if (action === 'interpret') extra.message = reply.value.trim();
    if (action === 'chat') extra.message = message.value;
    run(async () => {
      await update(action, extra);
      if (action === 'interpret') {
        byId('latest').scrollIntoView?.({block:'start'});
        return story.interpretation ? 'Review your proposed brief below.' : 'The AI has replied below.';
      }
      if (action === 'confirm') {
        statusLine.textContent = 'Brief saved. Preparing the opening…';
        await update('opening', {});
      }
    }, action === 'interpret' ? 'Waiting for the AI…' : 'Working…');
  }
  root.onclick = event => {
    if (event.target.dataset.action) submit(event.target.dataset.action);
  };
  chapters.onchange = () => {
    const next = chapters.value;
    chapters.value = selected;
    byId('board-link').href = location.pathname + '/storyboard?chapter=' + encodeURIComponent(selected);
    if (dirty && !confirm('Discard unsaved edits and change chapters? Choose Cancel to save first.')) return;
    selected = next;
    render();
  };
  root.oninput = event => {
    if (event.target === reply) {
      briefControls();
      dirty = Boolean(reply.value.trim());
      statusLine.textContent = dirty ? 'Reply not sent yet' : '';
    } else if (event.target === prose || event.target.dataset.turn !== undefined) {
      dirty = true;
      statusLine.textContent = 'Unsaved edits';
    }
  };
  window.addEventListener('beforeunload', event => {
    if (dirty || busy) {
      event.preventDefault();
      event.returnValue = true;
    }
  });
  render();
  if (location.search === '?new=1') {
    history.replaceState(null, '', location.pathname);
    if (!story.history.length && !story.confirmed) submit('interpret');
  }
}

if (byId('books')) library();
else workspace(byId('workspace'));
