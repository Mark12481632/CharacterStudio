'use strict';

// Safari can restore a complete page from history, even after logout.
window.addEventListener('pageshow', event => {
  if (event.persisted) location.reload();
});
const accountChanges = 'BroadcastChannel' in window ? new BroadcastChannel('studio-login') : null;
if (accountChanges) accountChanges.onmessage = () => {
  sessionStorage.clear();
  location.replace('/');
};
