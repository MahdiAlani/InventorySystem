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

// Listen for the custom 'open-package-pdf' event triggered by HX-Trigger
document.body.addEventListener('open-package-pdf', (e) => {
  const pdfUrl = e.detail.value; // HX-Trigger sends data in e.detail.value
  if (pdfUrl) {
    window.open(pdfUrl, '_blank', 'noopener noreferrer');
  }
});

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
}

// Avoid banner flash on load: attach dismissal timestamps to the /banners HTMX request
document.body.addEventListener('htmx:configRequest', (evt) => {
  const elt = evt.detail?.elt;
  // Only attach for the banners container fetch
  if (!(elt && elt.id === 'global-banners-container')) return;
  try {
    // Only expiring-soon banner is dismissible; expired is never dismissible
    const expSoonTs = localStorage.getItem('dismiss_expiring_banner');
    const stabTs = localStorage.getItem('dismiss_stability_banner');
    if (!evt.detail.headers) evt.detail.headers = {};
    if (expSoonTs) evt.detail.headers['X-Dismiss-Expiring-TS'] = expSoonTs;
    if (stabTs) evt.detail.headers['X-Dismiss-Stability-TS'] = stabTs;
  } catch (_) {
    // no-op if storage unavailable
  }
});