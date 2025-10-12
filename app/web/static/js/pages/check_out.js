// Dynamic line management for Check Out page
(function() {
  const body = document.getElementById('lines-body');
  const tmpl = document.getElementById('line-template');
  const addBtn = document.getElementById('add-line');
  const form = document.getElementById('checkout-form');
  const nextBtn = document.getElementById('next-btn');

  function addRow() {
    body.appendChild(tmpl.content.cloneNode(true));
    checkFormValidity();
  }

  function checkFormValidity() {
    const rows = body.querySelectorAll('tr');
    let allValid = rows.length > 0;
    
    // Check each row for required fields
    rows.forEach(row => {
      const productSelect = row.querySelector('select[name="product_id"]');
      const quantityInput = row.querySelector('input[name="quantity"]');
      
      if (!productSelect?.value || !quantityInput?.value) {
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
    if (e.target.matches('select[name="product_id"], input[name="quantity"]')) {
      checkFormValidity();
    }
    // On product selection, fetch in-use status and show inline warning
    if (e.target.matches('select[name="product_id"]')) {
      const select = e.target;
      const tr = select.closest('tr');
      const pid = parseInt(select.value || '0', 10);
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
    // Let browser validate required fields first
    if (!form.checkValidity()) {
      return; // Let browser show validation popups
    }
    
    const rows = body.querySelectorAll('tr');
    if (rows.length === 0) {
      e.preventDefault();
      addRow();
      window.toast('Please add at least one item to check out.', false);
    }
  });
})(); 