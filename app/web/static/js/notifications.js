export default class Notifications {
    constructor(containerId = 'toast-container') {
      this.containerId = containerId;
      this._ensureContainer();
    }
  
    _ensureContainer() {
      if (!document.getElementById(this.containerId)) {
        const container = document.createElement('div');
        container.id = this.containerId;
        container.style.position = 'fixed';
        container.style.top = '1rem';
        container.style.right = '1rem';
        container.style.zIndex = '9999';
        document.body.appendChild(container);
      }
    }
  
    show(msg, success = true, duration = 3000) {
      const container = document.getElementById(this.containerId);
      const div = document.createElement('div');
      div.setAttribute('role', 'alert');
      div.className = 'flex items-center gap-3 px-6 py-4 rounded shadow-lg pointer-events-auto mb-2';
      div.style.background = success ? '#16a34a' : '#dc2626';
      div.style.color = '#fff';
      div.textContent = msg;
      container.appendChild(div);
      setTimeout(() => div.remove(), duration);
    }
  
    success(msg, duration) {
      this.show(msg, true, duration);
    }
  
    error(msg, duration) {
      this.show(msg, false, duration);
    }
  }