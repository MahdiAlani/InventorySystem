// Generic table filtering utility
// Usage: setupFilter({ container, searchInput, select, rowSelector, predicate })

export function setupFilter({ container, searchInput, select = null, rowSelector, predicate }) {
  if (!container || !searchInput) return;
  const rows = () => Array.from(container.querySelectorAll(rowSelector));

  const apply = () => {
    const q = searchInput.value.trim().toLowerCase();
    const val = select ? (select.value || 'all') : 'all';
    rows().forEach(tr => {
      const visible = predicate(tr, q, val);
      tr.style.display = visible ? '' : 'none';
      // Mark filter visibility state for pagination to read independently of style
      tr.dataset.filterHidden = visible ? 'false' : 'true';
      // hide expanded panel if any
      const next = tr.nextElementSibling;
      if (next && next.id && next.id.startsWith('panel-')) {
        next.style.display = visible ? '' : 'none';
      }
    });
    // Notify pagination to re-apply after filtering
    const evt = new CustomEvent('table:filter-applied', { bubbles: true });
    container.dispatchEvent(evt);
  };

  searchInput.addEventListener('input', apply);
  if (select) select.addEventListener('change', apply);
  apply();
}

// Small search icon that toggles a search input (hidden by default)
export function setupSearchToggle({ scope }) {
  const root = document.querySelector(`[data-search-scope="${scope}"]`);
  if (!root) return;
  const btn = root.querySelector('[data-search-toggle]');
  const wrapper = root.querySelector('[data-search-wrapper]');
  const input = root.querySelector('input[data-search-input]');
  if (!btn || !wrapper || !input) return;

  const show = () => {
    wrapper.classList.remove('hidden');
    input.focus();
    input.select();
  };
  const hide = () => {
    wrapper.classList.add('hidden');
  };

  btn.addEventListener('click', (e) => {
    e.preventDefault();
    if (input.classList.contains('hidden')) show(); else hide();
  });

  input.addEventListener('keydown', (e) => {
    if (e.key === 'Escape') hide();
  });
}


