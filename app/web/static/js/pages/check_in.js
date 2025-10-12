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
    const productSelect = tr.querySelector('select[name="product_id"]');
    const expInput = tr.querySelector('input[name="expiration"]');
    if (productSelect && expInput) {
      const apply = () => {
        const opt = productSelect.options[productSelect.selectedIndex];
        const allow = opt ? opt.getAttribute('data-allow-exp') === '1' : true;
        if (!allow) {
          expInput.value = '';
          expInput.disabled = true;
          expInput.required = false;
          expInput.classList.add('bg-gray-100', 'text-gray-400');
        } else {
          expInput.disabled = false;
          expInput.required = true;
          expInput.classList.remove('bg-gray-100', 'text-gray-400');
        }
        updateExpirationHeaderStar();
        // Re-check validity when expiration requirement toggles
        checkFormValidity();
      };
      productSelect.addEventListener('change', apply);
      // Ensure typing a date triggers validity re-evaluation
      expInput.addEventListener('input', checkFormValidity);
      expInput.addEventListener('change', checkFormValidity);
      apply();
    }
    checkFormValidity();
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
      const productSelect = row.querySelector('select[name="product_id"]');
      const quantityInput = row.querySelector('input[name="quantity"]');
      const locationSelect = row.querySelector('select[name="storage_location_id"]');
      const expInput = row.querySelector('input[name="expiration"]');
      let requiresExp = false;
      if (productSelect && productSelect.value) {
        const opt = productSelect.options[productSelect.selectedIndex];
        requiresExp = opt ? opt.getAttribute('data-allow-exp') === '1' : false;
      }
      if (
        !productSelect?.value ||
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
        'select[name="product_id"], input[name="quantity"], select[name="storage_location_id"], input[name="expiration"]'
      )
    ) {
      // When product changes, toggle expiration input per row
      if (e.target.name === 'product_id') {
        const tr = e.target.closest('tr');
        const expInput = tr?.querySelector('input[name="expiration"]');
        if (expInput) {
          const opt = e.target.options[e.target.selectedIndex];
          const allow = opt ? opt.getAttribute('data-allow-exp') === '1' : true;
          if (!allow) {
            expInput.value = '';
            expInput.disabled = true;
            expInput.required = false;
            expInput.classList.add('bg-gray-100', 'text-gray-400');
          } else {
            expInput.disabled = false;
            expInput.required = true;
            expInput.classList.remove('bg-gray-100', 'text-gray-400');
          }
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

  function updateExpirationHeaderStar() {
    // Show header star only if any row currently requires expiration
    const headerStar = document.querySelector('.exp-header-star');
    if (!headerStar) return;
    const rows = body.querySelectorAll('tr');
    let anyRequires = false;
    rows.forEach(row => {
      const sel = row.querySelector('select[name="product_id"]');
      const exp = row.querySelector('input[name="expiration"]');
      if (!sel || !exp) return;
      const opt = sel.options[sel.selectedIndex];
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