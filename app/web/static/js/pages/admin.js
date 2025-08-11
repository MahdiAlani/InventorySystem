import { setupFilter } from '../components/filter.js';
// Admin page tabs and inline panel handling

function updateActiveTab(targetTab) {
  const tabs = document.querySelectorAll('[data-tab]');
  const tabContents = document.querySelectorAll('[data-tab-content]');

  tabs.forEach(t => {
    t.classList.remove('bg-[#11485B]', 'text-white', 'border-[#11485B]');
    t.classList.add('text-gray-500');
    t.setAttribute('aria-selected', 'false');
    t.tabIndex = -1;
  });

  const active = document.querySelector(`[data-tab="${targetTab}"]`);
  if (active) {
    active.classList.add('bg-[#11485B]', 'text-white', 'border-[#11485B]');
    active.classList.remove('text-gray-500');
    active.setAttribute('aria-selected', 'true');
    active.tabIndex = 0;
  }

  tabContents.forEach(content => {
    const match = content.getAttribute('data-tab-content') === targetTab;
    content.classList.toggle('hidden', !match);
  });
}

document.addEventListener('DOMContentLoaded', () => {
  const tabs = document.querySelectorAll('[data-tab]');

  tabs.forEach(tab => {
    tab.addEventListener('click', () => {
      const targetTab = tab.getAttribute('data-tab');
      updateActiveTab(targetTab);
      history.replaceState(null, '', `#${targetTab}`);
    });
  });

  // Initialize by URL hash or default to first tab
  const initial = location.hash ? location.hash.substring(1) : (tabs[0]?.getAttribute('data-tab'));
  if (initial) updateActiveTab(initial);

  // Inline editing functionality (stock page pattern)
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.caret-toggle');
    if (!btn) return;

    const type = btn.dataset.type;
    const id = btn.dataset.id;
    const row = document.getElementById(`${type}-${id}`);
    if (!row) return;

    const next = row.nextElementSibling;
    if (next && next.id === `panel-${type}-${id}`) {
      next.remove();
      return;
    }

    // Load the edit panel
    htmx.ajax('GET', `/admin/${type}s/${id}/panel`, { target: row, swap: 'afterend' });
  });

  // Per-tab filters
  // No toggle: inputs always visible

  // Users
  setupFilter({
    container: document.getElementById('users-table'),
    searchInput: document.querySelector('[data-search-scope="users"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="user-"]',
    predicate: (tr, q) => {
      const cells = tr.querySelectorAll('td');
      const text = Array.from(cells).map(td => td.textContent.toLowerCase()).join(' ');
      return !q || text.includes(q);
    },
  });

  // Products
  setupFilter({
    container: document.getElementById('products-table'),
    searchInput: document.querySelector('[data-search-scope="products"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="product-"]',
    predicate: (tr, q) => {
      const name = tr.children[0]?.textContent.toLowerCase() || '';
      const sku = tr.children[1]?.textContent.toLowerCase() || '';
      const supplier = tr.children[2]?.textContent.toLowerCase() || '';
      return !q || name.includes(q) || sku.includes(q) || supplier.includes(q);
    },
  });

  // Categories
  setupFilter({
    container: document.getElementById('categories-table'),
    searchInput: document.querySelector('[data-search-scope="categories"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="category-"]',
    predicate: (tr, q) => {
      const name = tr.children[0]?.textContent.toLowerCase() || '';
      const emails = tr.children[1]?.textContent.toLowerCase() || '';
      return !q || name.includes(q) || emails.includes(q);
    },
  });

  // Locations
  setupFilter({
    container: document.getElementById('locations-table'),
    searchInput: document.querySelector('[data-search-scope="locations"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="location-"]',
    predicate: (tr, q) => {
      const name = tr.children[0]?.textContent.toLowerCase() || '';
      const desc = tr.children[1]?.textContent.toLowerCase() || '';
      return !q || name.includes(q) || desc.includes(q);
    },
  });

  // UOMs
  setupFilter({
    container: document.getElementById('uoms-table'),
    searchInput: document.querySelector('[data-search-scope="uoms"] input[data-search-input]'),
    rowSelector: 'tbody tr[id^="uom-"]',
    predicate: (tr, q) => {
      const label = tr.children[0]?.textContent.toLowerCase() || '';
      return !q || label.includes(q);
    },
  });
});


