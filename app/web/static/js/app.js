import Notifications from './notifications.js';

const notifier = new Notifications();
window.notifier = notifier;

// Helper for client-side code to trigger toasts in the same unified way
window.toast = function (message, success = true, redirect = null) {
  document.body.dispatchEvent(
    new CustomEvent('toast', {
      detail: { message, success, redirect },
      bubbles: false,
    })
  );
};

document.body.addEventListener('toast', (e) => {
  const { message, success, redirect } = e.detail;
  // Deduplicate identical messages fired twice quickly
  if (window.__lastToastMsg === message && Date.now() - (window.__lastToastTime || 0) < 250) {
    return;
  }
  window.__lastToastMsg = message;
  window.__lastToastTime = Date.now();
  notifier.show(message, success);
  if (redirect) {
    setTimeout(() => (window.location.href = redirect), 2000);
  }
});

// HTMX already fires a custom 'toast' event from HX-Trigger headers.
// We only need the 'toast' listener above; no duplicate parsing here.