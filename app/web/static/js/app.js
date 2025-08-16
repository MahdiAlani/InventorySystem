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
    // Refresh immediately to show updated state
    window.location.href = redirect;
  }
});

// HTMX already fires a custom 'toast' event from HX-Trigger headers.
// We only need the 'toast' listener above; no duplicate parsing here.

// Global helper: prevent submitting inline edit panels if nothing changed.
// Expects the form to include a data-initial JSON of name->initialValue pairs.
window.__preventNoopPanelSubmit = function (evt) {
  const form = evt.target;
  try {
    const init = JSON.parse(form.getAttribute('data-initial') || '{}');
    const getValue = (name) => {
      const el = form.querySelector(`[name="${name}"]`);
      if (!el) return undefined;
      if (el.type === 'checkbox') return el.checked;
      return (el.value || '').trim();
    };
    const normalize = (v) => {
      if (typeof v === 'boolean') return v;
      if (v === null || v === undefined) return '';
      const n = Number(v);
      return Number.isFinite(n) && String(v).trim() !== '' ? n : String(v).trim();
    };
    let changed = false;
    for (const key of Object.keys(init)) {
      if (normalize(init[key]) !== normalize(getValue(key))) {
        changed = true;
        break;
      }
    }
    if (!changed) {
      // Close nearest open panel row (dropdown)
      const panelRow = form.closest('tr[id^="panel-"]');
      if (panelRow) panelRow.remove();
      evt.preventDefault();
      return false;
    }
  } catch (e) {
    // If parsing fails, allow submit
  }
  return true;
};