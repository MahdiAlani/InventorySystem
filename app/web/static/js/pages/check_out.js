// Dynamic line management for Check Out page
(function() {
  const body = document.getElementById('lines-body');
  const tmpl = document.getElementById('line-template');
  const addBtn = document.getElementById('add-line');
  const form = document.getElementById('checkout-form');
  const nextBtn = document.getElementById('next-btn');
  // Track currently open combobox for global behaviors
  let currentOpen = null;

  function addRow() {
    body.appendChild(tmpl.content.cloneNode(true));
    // Initialize combobox on the newly added row
    const lastRow = body.lastElementChild;
    if (lastRow) initRowCombobox(lastRow);
    checkFormValidity();
  }

  function checkFormValidity() {
    const rows = body.querySelectorAll('tr');
    let allValid = rows.length > 0;
    
    // Check each row for required fields
    rows.forEach(row => {
      const productHidden = row.querySelector('input[name="product_id"][data-combobox-value]');
      const quantityInput = row.querySelector('input[name="quantity"]');
      
      if (!productHidden?.value || !quantityInput?.value) {
        allValid = false;
      }
    });
    
    // Update button state
    if (allValid) {
      nextBtn.disabled = false;
      nextBtn.className = 'rounded-md bg-[#11485B] px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-[#0d3849] cursor-pointer border border-[#11485B]';
    } else {
      nextBtn.disabled = true;
      nextBtn.className = 'rounded-md bg-[#11485B] px-3 py-2 text-sm font-semibold text-white shadow-sm cursor-not-allowed border border-[#11485B]';
    }
  }

  // initial row
  addRow();

  addBtn.addEventListener('click', addRow);

  document.addEventListener('click', function(e) {
    if (e.target.closest('.remove-line')) {
      const tr = e.target.closest('tr');
      tr.remove();
      if (body.children.length === 0) {
        addRow();
      }
      checkFormValidity();
    }
  });

  // Check validity when inputs change
  document.addEventListener('change', function(e) {
    if (e.target.matches('input[name="product_id"][data-combobox-value], input[name="quantity"]')) {
      checkFormValidity();
    }
    // On product selection, fetch in-use status and show inline warning
    if (e.target.matches('input[name="product_id"][data-combobox-value]')) {
      const field = e.target;
      const tr = field.closest('tr');
      const pid = parseInt(field.value || '0', 10);
      const panel = tr.querySelector('[data-inuse-warning]');
      const detail = tr.querySelector('[data-inuse-detail]');
      if (!panel) return;
      if (!pid) {
        panel.classList.add('hidden');
        if (detail) detail.textContent = '';
        return;
      }
      fetch(`/api/products/${pid}/in-use`)
        .then(res => res.ok ? res.json() : { ok: false })
        .then(data => {
          if (!data || data.ok === false) {
            panel.classList.add('hidden');
            if (detail) detail.textContent = '';
            return;
          }
          if (data.in_use) {
            panel.classList.remove('hidden');
            if (detail) {
              const count = parseInt(data.count || 0, 10);
              detail.textContent = count > 0 ? `${count} opened package${count === 1 ? '' : 's'} detected.` : '';
            }
          } else {
            panel.classList.add('hidden');
            if (detail) detail.textContent = '';
          }
        })
        .catch(() => {
          panel.classList.add('hidden');
          if (detail) detail.textContent = '';
        });
    }
  });

  document.addEventListener('input', function(e) {
    if (e.target.matches('input[name="quantity"]')) {
      checkFormValidity();
    }
  });

  // Ensure at least one row exists before submitting
  form.addEventListener('submit', function(e) {
    // Let browser validate built-in constraints first (quantity etc.)
    if (!form.checkValidity()) {
      return; // Browser will surface messages
    }

    const rows = Array.from(body.querySelectorAll('tr'));
    if (rows.length === 0) {
      e.preventDefault();
      addRow();
      window.toast && window.toast('Please add at least one item to check out.', false);
      return;
    }

    // Enforce combobox selection exists for each row
    for (const row of rows) {
      const hidden = row.querySelector('input[name="product_id"][data-combobox-value]');
      const input = row.querySelector('[data-combobox-input]');
      const qty = row.querySelector('input[name="quantity"]');
      const missingProduct = !hidden || !hidden.value;
      const invalidQty = !qty || !qty.value || Number(qty.value) <= 0;
      if (missingProduct || invalidQty) {
        e.preventDefault();
        if (missingProduct && input) {
          input.focus();
          input.select();
          window.toast && window.toast('Please select a product for each line.', false);
        } else if (invalidQty && qty) {
          qty.focus();
          window.toast && window.toast('Please enter a valid quantity.', false);
        }
        return;
      }
    }
  });

  // Combobox utilities
  function initRowCombobox(row) {
    const root = row.querySelector('[data-combobox-root]');
    if (!root) return;
    const input = root.querySelector('[data-combobox-input]');
    const hidden = root.querySelector('[data-combobox-value]');
    const list = root.querySelector('[data-combobox-list]');
    if (!input || !hidden || !list) return;

    let activeIndex = -1;
    const items = Array.from(list.querySelectorAll('[role="option"]'));
    // Remember original parent; we will portal the list to <body> when open
    const originalParent = list.parentElement;

    const positionList = () => {
      const rect = input.getBoundingClientRect();
      Object.assign(list.style, {
        position: 'fixed',
        left: `${Math.max(0, rect.left)}px`,
        top: `${rect.bottom}px`,
        width: `${rect.width}px`,
        maxHeight: '15rem',
        overflow: 'auto',
        zIndex: '9999',
      });
    };
    const openList = () => {
      // Close any other open combobox
      if (currentOpen && currentOpen.close && currentOpen.input !== input) currentOpen.close();
      // Portal to body for overlap
      if (list.parentElement !== document.body) {
        document.body.appendChild(list);
      }
      positionList();
      list.classList.remove('hidden');
      input.setAttribute('aria-expanded', 'true');
      currentOpen = { root, input, list, close: closeList };
    };
    const closeList = () => {
      list.classList.add('hidden');
      input.setAttribute('aria-expanded', 'false');
      activeIndex = -1;
      updateActive();
      // Move back into original parent to keep DOM tidy
      if (list.parentElement === document.body && originalParent) {
        originalParent.appendChild(list);
        // Clear inline positioning when docked
        list.style.position = '';
        list.style.left = '';
        list.style.top = '';
        list.style.width = '';
        list.style.maxHeight = '';
        list.style.overflow = '';
        list.style.zIndex = '';
      }
      if (currentOpen && currentOpen.input === input) currentOpen = null;
    };
    const updateActive = () => {
      items.forEach((el, i) => {
        el.classList.toggle('bg-gray-100', i === activeIndex);
        el.setAttribute('aria-selected', i === activeIndex ? 'true' : 'false');
      });
      if (activeIndex >= 0 && items[activeIndex]) {
        items[activeIndex].scrollIntoView({ block: 'nearest' });
      }
    };

    const applyFilter = () => {
      const q = (input.value || '').toLowerCase();
      let anyVisible = false;
      items.forEach((el) => {
        const label = el.getAttribute('data-label') || '';
        const show = !q || label.includes(q);
        el.style.display = show ? '' : 'none';
        if (show) anyVisible = true;
      });
      if (anyVisible) openList(); else closeList();
      activeIndex = -1;
      updateActive();
      // If the current hidden value no longer matches the typed text, clear selection
      if (hidden.value) {
        const selected = items.find(el => el.dataset.id === hidden.value);
        if (selected) {
          const matches = (selected.getAttribute('data-label') || '').includes((input.value || '').toLowerCase());
          if (!matches) {
            hidden.value = '';
            input.dataset.selectedId = '';
            // Trigger change for downstream listeners
            dispatchChange(row);
          }
        }
      }
    };

    const pick = (el) => {
      if (!el) return;
      hidden.value = el.dataset.id || '';
      input.value = (el.textContent || '').trim();
      input.dataset.selectedId = hidden.value;
      closeList();
      // Notify change for in-use panel and validity
      dispatchChange(row);
    };

    const move = (dir) => {
      // dir = +1 or -1, skipping hidden items
      const visible = items.filter(el => el.style.display !== 'none');
      if (visible.length === 0) return;
      const current = activeIndex >= 0 && items[activeIndex].style.display !== 'none' ? items[activeIndex] : null;
      let idx = current ? visible.indexOf(current) : -1;
      idx = (idx + dir + visible.length) % visible.length;
      activeIndex = items.indexOf(visible[idx]);
      updateActive();
    };

    // Events
    // Do not auto-open on focus; open on click or typing instead
    input.addEventListener('click', () => {
      applyFilter();
      openList();
    });
    input.addEventListener('input', () => {
      hidden.value = '';
      input.dataset.selectedId = '';
      applyFilter();
      openList();
      checkFormValidity();
    });
    input.addEventListener('keydown', (e) => {
      if (list.classList.contains('hidden')) {
        if (e.key === 'ArrowDown') { applyFilter(); openList(); e.preventDefault(); }
        return;
      }
      if (e.key === 'ArrowDown') { move(+1); e.preventDefault(); }
      else if (e.key === 'ArrowUp') { move(-1); e.preventDefault(); }
      else if (e.key === 'Enter') { if (activeIndex >= 0) { pick(items[activeIndex]); e.preventDefault(); } }
      else if (e.key === 'Escape') { closeList(); }
    });
    list.addEventListener('mousedown', (e) => {
      const li = e.target.closest('[role="option"]');
      if (!li) return;
      e.preventDefault(); // keep focus on input
      pick(li);
    });

    // Keep dropdown anchored on scroll/resize
    const relayout = () => { if (!list.classList.contains('hidden')) positionList(); };
    window.addEventListener('scroll', relayout, true);
    window.addEventListener('resize', relayout);
  }

  function dispatchChange(row) {
    const selectProxy = row.querySelector('input[name="product_id"][data-combobox-value]');
    if (!selectProxy) return;
    // Reuse existing change handler logic by triggering a synthetic event the listener responds to
    const event = new Event('change', { bubbles: true });
    // The existing code listens on select[name="product_id"], so we trigger a custom path:
    // Extend the change handler below to also react to this hidden input.
    selectProxy.dispatchEvent(event);
  }

  // Initialize existing row if present (after initial addRow)
  Array.from(body.querySelectorAll('tr')).forEach(initRowCombobox);

  // Global click-away handler: close currently open combobox if clicking outside both input and list
  document.addEventListener('click', (e) => {
    if (!currentOpen) return;
    const { input, list, close } = currentOpen;
    if (input.contains(e.target) || list.contains(e.target)) return;
    close && close();
  });
})(); 