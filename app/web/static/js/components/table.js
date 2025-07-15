// Transaction table expand/collapse logic
function toggleDetails(id) {
  const row = document.getElementById('details-' + id);
  const icon = document.getElementById('icon-' + id);
  if (!row) return;
  row.classList.toggle('hidden');
  if (icon) {
    icon.classList.toggle('rotate-180');
  }
}

// Attach global listener once DOM is ready
if (document.readyState === 'loading') {
  document.addEventListener('DOMContentLoaded', setupToggle); 
} else {
  setupToggle();
}

function setupToggle() {
  document.addEventListener('click', (e) => {
    const btn = e.target.closest('.toggle-details');
    if (!btn) return;
    toggleDetails(btn.dataset.transactionId);
  });
} 