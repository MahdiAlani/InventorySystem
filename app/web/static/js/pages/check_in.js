// Dynamic line management for Check In page
(function () {
  const body = document.getElementById('lines-body');
  const tmpl = document.getElementById('line-template');
  const addBtn = document.getElementById('add-line');
  const form = document.getElementById('checkin-form');
  const printBtn = document.getElementById('print-btn');
  const cancelBtn = document.getElementById('cancel-btn');
  const printUrl = '/check-in/print';

  // inline actions row buttons
  const finishBtn = document.getElementById('finish-checkin');
  const startNewBtn = document.getElementById('start-new');
  const batchInput = document.getElementById('batch-id');

  let printedOnce = false;
  // Track currently open combobox for global behaviors
  let currentOpen = null;

  // retry icon (inline SVG)
  const retryIcon =
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24"' +
    ' fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"' +
    ' class="w-4 h-4" aria-hidden="true">' +
    '  <path d="M3 12a9 9 0 1 0 3-6.708"/>' +
    '  <path d="M3 4v4h4"/>' +
    '</svg>';

  function setPrintLabel() {
    printBtn.textContent = 'Print labels';
  }

  function setReprintLabel() {
    printBtn.innerHTML = retryIcon + '<span>Reprint labels</span>';
  }

  function freezeForm() {
    // Disable every control inside the form except the ones we still need
    const controls = form.querySelectorAll('input, select, textarea, button');
    controls.forEach(el => {
      if (el === printBtn) return;
      if (el === finishBtn) return;
      if (el === startNewBtn) return;
      if (el === batchInput) return; // must stay enabled so it posts on reprints
      el.disabled = true;
      // light visual cue for disabled fields
      if (el.tagName === 'SELECT' || el.tagName === 'INPUT' || el.tagName === 'TEXTAREA') {
        el.classList.add('bg-gray-100');
      }
    });
    // Also stop add/remove interactions
    addBtn?.setAttribute('disabled', 'true');
  }

  function thawForm() {
    const controls = form.querySelectorAll('input, select, textarea, button');
    controls.forEach(el => {
      el.disabled = false;
      el.classList.remove('bg-gray-100');
    });
    addBtn?.removeAttribute('disabled');
  }

  function addRow() {
    body.appendChild(tmpl.content.cloneNode(true));
    // Apply initial expiration enable/disable based on selected product (none -> keep enabled)
    const tr = body.lastElementChild;
    const expInput = tr.querySelector('input[name="expiration"]');
    // Initialize combobox for product selection
    initRowCombobox(tr);
    if (expInput) {
      const apply = () => {
        // Read from selected hidden value in combobox list
        const hidden = tr.querySelector('input[name="product_id"][data-combobox-value]');
        let allow = true;
        if (hidden && hidden.value) {
          const opt = tr.querySelector(`[data-combobox-list] [role="option"][data-id="${hidden.value}"]`);
          allow = opt ? opt.getAttribute('data-allow-exp') === '1' : true;
        }
        // Always keep the field enabled; only toggle required based on allow_expiration
        expInput.required = !!allow;
        expInput.classList.remove('bg-gray-100', 'text-gray-400');
        updateExpirationHeaderStar();
        // Re-check validity when expiration requirement toggles
        checkFormValidity();
      };
      // Hook into combobox selection change
      tr.addEventListener('change', function (e) {
        if (e.target && e.target.matches('input[name="product_id"][data-combobox-value]')) apply();
      });
      // Ensure typing a date triggers validity re-evaluation
      expInput.addEventListener('input', checkFormValidity);
      expInput.addEventListener('change', checkFormValidity);
      apply();
    }
    checkFormValidity();
  }

  // Combobox utilities (parity with Check Out page)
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
      // Notify change for expiration requirement and validity
      dispatchChange(row);
      checkFormValidity();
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
    const event = new Event('change', { bubbles: true });
    selectProxy.dispatchEvent(event);
  }

  function checkFormValidity() {
    // After first print we do not gate the reprint button on validity
    if (printedOnce) {
      printBtn.disabled = false;
      printBtn.className =
        'inline-flex items-center gap-2 rounded-md bg-[#11485B] px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-[#0d3849] cursor-pointer border border-[#11485B]';
      return;
    }

    const rows = body.querySelectorAll('tr');
    let allValid = rows.length > 0;

    rows.forEach(row => {
      const productHidden = row.querySelector('input[name="product_id"][data-combobox-value]');
      const quantityInput = row.querySelector('input[name="quantity"]');
      const locationSelect = row.querySelector('select[name="storage_location_id"]');
      const expInput = row.querySelector('input[name="expiration"]');
      let requiresExp = false;
      if (productHidden && productHidden.value) {
        const opt = row.querySelector(`[data-combobox-list] [role="option"][data-id="${productHidden.value}"]`);
        requiresExp = opt ? opt.getAttribute('data-allow-exp') === '1' : false;
      }
      if (
        !productHidden?.value ||
        !quantityInput?.value ||
        !locationSelect?.value ||
        (requiresExp && (!expInput || !expInput.value))
      ) {
        allValid = false;
      }
    });

    const enabledCls =
      'inline-flex items-center gap-2 rounded-md bg-[#11485B] px-3 py-2 text-sm font-semibold text-white shadow-sm hover:bg-[#0d3849] cursor-pointer border border-[#11485B]';
    const disabledCls =
      'inline-flex items-center gap-2 rounded-md bg-[#11485B] px-3 py-2 text-sm font-semibold text-white shadow-sm cursor-not-allowed border border-[#11485B]';

    if (allValid) {
      printBtn.disabled = false;
      printBtn.className = enabledCls;
    } else {
      printBtn.disabled = true;
      printBtn.className = disabledCls;
    }
  }

  // initial row
  addRow();

  addBtn.addEventListener('click', () => {
    if (printedOnce) return; // frozen
    addRow();
  });

  document.addEventListener('click', function (e) {
    if (printedOnce) return; // frozen
    if (e.target.closest('.remove-line')) {
      const tr = e.target.closest('tr');
      tr.remove();
      if (body.children.length === 0) addRow();
      checkFormValidity();
    }
  });

  document.addEventListener('change', function (e) {
    if (printedOnce) return; // frozen
    if (
      e.target.matches(
        'input[name="product_id"][data-combobox-value], input[name="quantity"], select[name="storage_location_id"], input[name="expiration"]'
      )
    ) {
      // When product changes, toggle expiration input per row
      if (e.target.name === 'product_id') {
        const tr = e.target.closest('tr');
        const expInput = tr?.querySelector('input[name="expiration"]');
        if (expInput) {
          const hidden = tr.querySelector('input[name="product_id"][data-combobox-value]');
          let allow = true;
          if (hidden && hidden.value) {
            const opt = tr.querySelector(`[data-combobox-list] [role="option"][data-id="${hidden.value}"]`);
            allow = opt ? opt.getAttribute('data-allow-exp') === '1' : true;
          }
          // Keep enabled; toggle required only
          expInput.required = !!allow;
          expInput.classList.remove('bg-gray-100', 'text-gray-400');
        }
        updateExpirationHeaderStar();
      }
      checkFormValidity();
    }
  });

  document.addEventListener('input', function (e) {
    if (printedOnce) return; // frozen
    if (e.target.matches('input[name="quantity"], input[name="expiration"]')) {
      checkFormValidity();
    }
  });

  // Initialize any pre-rendered rows (safety) and set up global click-away to close open combobox
  Array.from(body.querySelectorAll('tr')).forEach(initRowCombobox);
  document.addEventListener('click', (e) => {
    if (!currentOpen) return;
    const { input, list, close } = currentOpen;
    if (input.contains(e.target) || list.contains(e.target)) return;
    close && close();
  });

  function updateExpirationHeaderStar() {
    // Show header star only if any row currently requires expiration
    const headerStar = document.querySelector('.exp-header-star');
    if (!headerStar) return;
    const rows = body.querySelectorAll('tr');
    let anyRequires = false;
    rows.forEach(row => {
      const hidden = row.querySelector('input[name="product_id"][data-combobox-value]');
      const exp = row.querySelector('input[name="expiration"]');
      if (!hidden || !exp) return;
      const opt = row.querySelector(`[data-combobox-list] [role="option"][data-id="${hidden.value}"]`);
      const allow = opt ? opt.getAttribute('data-allow-exp') === '1' : false;
      if (allow) anyRequires = true;
    });
    headerStar.classList.toggle('hidden', !anyRequires);
  }

  // submit handler
  form.addEventListener('submit', async function (e) {
    if (!form.checkValidity()) return;

    const rows = body.querySelectorAll('tr');
    if (rows.length === 0) {
      e.preventDefault();
      addRow();
      window.toast('Please add at least one item to check in.', false);
      return;
    }

    e.preventDefault();

    // prevent double submissions
    const prevDisabled = printBtn.disabled;
    printBtn.disabled = true;

    try {
      const res = await fetch(printUrl, { method: 'POST', body: new FormData(form) });
      if (!res.ok) {
        window.toast('Check in failed', false);
        return;
      }

      // open PDF in a new tab and try to keep focus here
      const blob = await res.blob();
      const url = URL.createObjectURL(blob);
      const newTab = window.open(url, '_blank', 'noopener');
      try { newTab?.blur(); window.focus(); } catch {}

      // use batch id so reprints do not create new records
      const batchId = res.headers.get('X-Batch-Id');
      if (batchId && batchInput) batchInput.value = batchId;

      // Freeze the form so users cannot change anything
      freezeForm();

      // after first successful print:
      cancelBtn?.classList.add('hidden');              // hide Cancel
      finishBtn?.classList.remove('hidden');           // show Return to dashboard
      startNewBtn?.classList.remove('hidden');         // show Start another
      if (finishBtn) finishBtn.disabled = false;

      if (!printedOnce) setReprintLabel();             // set Reprint with icon
      printedOnce = true;

      window.toast('Labels opened in a new tab.', true);
    } catch {
      window.toast('Network error. Try again.', false);
    } finally {
      // re-enable print according to current validity
      if (prevDisabled) {
        checkFormValidity();
      } else {
        printBtn.disabled = false;
      }
    }
  });

  // finish and go home
  finishBtn?.addEventListener('click', () => {
    window.toast('Check in complete.', true, '/');
  });

  // start a fresh check in without leaving the page
  startNewBtn?.addEventListener('click', () => {
    // Unfreeze and reset
    thawForm();
    form.reset();
    body.innerHTML = '';
    addRow();
    checkFormValidity();

    // show Cancel again, hide Finish and Start New
    cancelBtn?.classList.remove('hidden');
    finishBtn?.classList.add('hidden');
    startNewBtn?.classList.add('hidden');
    if (finishBtn) finishBtn.disabled = true;

    printedOnce = false;
    setPrintLabel();
    if (batchInput) batchInput.value = '';
    window.toast('Ready for a new check in.', true);
  });
})();