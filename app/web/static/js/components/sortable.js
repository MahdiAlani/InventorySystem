// Generic client-side sorting for tables.
// Usage: add data-sort="<key>" to <th> (or a child button/a) and optional data-type="text|number|date".
// Keeps inline panels (rows whose id starts with "panel-") attached to their parent row when sorting.

function getTbody(table) {
  return table.querySelector('tbody');
}

function getHeaderCells(table) {
  return Array.from(table.querySelectorAll('thead th'));
}

function getSortableTarget(el) {
  if (!el) return null;
  const withAttr = el.closest('[data-sort]');
  return withAttr || null;
}

function getBaseRows(tbody) {
  const all = Array.from(tbody.querySelectorAll('tr'));
  return all.filter(tr => !(tr.id && tr.id.startsWith('panel-')));
}

function getCellIndexFromHeader(th) {
  const tr = th.closest('tr');
  const cells = Array.from(tr.children);
  return cells.indexOf(th);
}

function parseValue(raw, type) {
  const text = (raw || '').trim().toLowerCase();
  if (type === 'number') {
    const n = parseFloat(text.replace(/,/g, ''));
    if (!Number.isNaN(n)) return n;
  }
  if (type === 'date') {
    const d = Date.parse(raw);
    if (!Number.isNaN(d)) return d;
  }
  // fallback to text
  return text;
}

function setActiveHeader(th, dir) {
  // Clear others in the same thead row
  const row = th.closest('tr');
  row.querySelectorAll('[data-sort]').forEach(other => {
    if (other !== th) {
      other.dataset.dir = '';
      const svg = other.querySelector('svg');
      if (svg) {
        svg.classList.remove('-rotate-180');
        svg.classList.add('rotate-0');
        svg.classList.remove('text-\\[\\#11485B\\]');
        svg.classList.add('text-gray-400');
      }
    }
  });

  th.dataset.dir = dir;
  const svg = th.querySelector('svg');
  if (svg) {
    if (dir === 'asc') {
      svg.classList.add('-rotate-180');
      svg.classList.remove('rotate-0');
    } else {
      svg.classList.remove('-rotate-180');
      svg.classList.add('rotate-0');
    }
    svg.classList.remove('text-gray-400');
    svg.classList.add('text-[#11485B]');
  }
}

function sortTableByHeader(th) {
  const table = th.closest('table');
  const tbody = getTbody(table);
  if (!tbody) return;
  const colIdx = getCellIndexFromHeader(th);
  if (colIdx < 0) return;
  const type = th.dataset.type || 'text';
  const currentDir = th.dataset.dir === 'asc' ? 'asc' : (th.dataset.dir === 'desc' ? 'desc' : null);
  const nextDir = currentDir === 'asc' ? 'desc' : 'asc';

  // Build groups [row, panel?]
  const baseRows = getBaseRows(tbody);
  const groups = baseRows.map(row => {
    const panel = row.nextElementSibling && row.nextElementSibling.id && row.nextElementSibling.id.startsWith('panel-')
      ? row.nextElementSibling
      : null;
    const cell = row.children[colIdx];
    const raw = cell ? cell.textContent || '' : '';
    const val = parseValue(raw, type);
    return { row, panel, val };
  });

  groups.sort((a, b) => {
    if (a.val < b.val) return nextDir === 'asc' ? -1 : 1;
    if (a.val > b.val) return nextDir === 'asc' ? 1 : -1;
    return 0;
  });

  // Rebuild tbody
  const frag = document.createDocumentFragment();
  groups.forEach(g => {
    frag.appendChild(g.row);
    if (g.panel) frag.appendChild(g.panel);
  });
  tbody.appendChild(frag);

  setActiveHeader(th, nextDir);

  // Notify pagination to reapply
  const evt = new CustomEvent('table:sorted', { bubbles: true });
  table.dispatchEvent(evt);
}

function onClick(e) {
  const target = getSortableTarget(e.target);
  if (!target) return;
  // Only react to header clicks
  const th = target.tagName === 'TH' ? target : target.closest('th');
  if (!th) return;
  e.preventDefault();
  sortTableByHeader(th);
}

function init() {
  document.addEventListener('click', onClick);
}

if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', init);
} else {
  init();
}


