'use strict';

const receipt = document.querySelector('dialog');
receipt.querySelector('button').onclick = () => receipt.close();
receipt.onclose = () => {
  receipt.querySelector('code').textContent = '';
  location.reload();
};
for (const form of document.forms) {
  const error = document.createElement('p');
  error.className = 'warning';
  error.setAttribute('role', 'alert');
  form.append(error);
  form.onsubmit = async event => {
    event.preventDefault();
    const button = event.submitter;
    if (button?.value === 'reset' && !confirm('Invalidate the current password and issue a temporary one?')) return;
    const body = new FormData(form, button);
    if (button) button.disabled = true;
    error.textContent = '';
    try {
      const response = await fetch(form.action, {
        method:'POST', body, headers:{'X-Studio':'1','X-Account':document.body.dataset.account}
      });
      const data = await response.json().catch(() => null);
      if (!response.ok || !data) throw Error(data?.error || 'Request failed. Refresh and log in again.');
      form.reset();
      if (data.temporary) {
        receipt.querySelector('b').textContent = data.username;
        receipt.querySelector('code').textContent = data.temporary;
        receipt.showModal();
      } else {
        if (data.url !== '/accounts') {
          sessionStorage.clear();
          accountChanges?.postMessage('changed');
        }
        location.replace(data.url);
      }
    } catch (problem) {
      error.textContent = problem.message;
    } finally {
      if (button) button.disabled = false;
    }
  };
}
