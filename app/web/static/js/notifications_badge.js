/**
 * Notification Badge Component
 * Handles fetching, displaying, and interacting with notifications in the navbar
 */

class NotificationBadge {
  constructor() {
    this.badge = document.getElementById('notification-badge');
    this.icon = document.getElementById('notification-icon');
    this.countBadge = document.getElementById('notification-count');
    this.dropdown = document.getElementById('notification-dropdown');
    this.list = document.getElementById('notification-list');
    
    if (!this.badge || !this.dropdown) {
      return; // Not on an authenticated page
    }
    
    this.isOpen = false;
    this.currentPriority = 'none';
    
    this.init();
  }
  
  init() {
    // Toggle dropdown on badge click
    this.badge.addEventListener('click', (e) => {
      e.stopPropagation();
      this.toggleDropdown();
    });
    
    // Close dropdown when clicking outside
    document.addEventListener('click', (e) => {
      if (this.isOpen && !this.dropdown.contains(e.target) && !this.badge.contains(e.target)) {
        this.closeDropdown();
      }
    });
    
    // Fetch notifications on load
    this.fetchNotifications();
    
    // Refresh notifications every 30 seconds
    setInterval(() => this.fetchNotifications(), 30000);
  }
  
  toggleDropdown() {
    if (this.isOpen) {
      this.closeDropdown();
    } else {
      this.openDropdown();
    }
  }
  
  openDropdown() {
    this.isOpen = true;
    this.dropdown.classList.remove('hidden');
    // Refresh notifications when opening
    this.fetchNotifications();
  }
  
  closeDropdown() {
    this.isOpen = false;
    this.dropdown.classList.add('hidden');
  }
  
  async fetchNotifications() {
    try {
      const response = await fetch('/api/notifications');
      if (!response.ok) {
        throw new Error('Failed to fetch notifications');
      }
      
      const data = await response.json();
      this.updateBadge(data);
      this.renderNotifications(data);
    } catch (error) {
      console.error('Error fetching notifications:', error);
    }
  }
  
  updateBadge(data) {
    const { priority, total_count } = data;
    
    // Update icon based on priority
    const iconPath = '/static/favicon/';
    let iconFile = 'notification_icon.png';
    
    if (priority === 'critical') {
      iconFile = 'notification_icon_red.png';
    } else if (priority === 'warning') {
      iconFile = 'notification_icon_yellow.png';
    }
    
    this.icon.src = iconPath + iconFile;
    this.currentPriority = priority;
    
    // Update count badge
    if (total_count > 0) {
      this.countBadge.textContent = total_count > 9 ? '9+' : total_count;
      this.countBadge.classList.remove('hidden');
      
      // Change count badge color based on priority
      if (priority === 'critical') {
        this.countBadge.classList.remove('bg-yellow-500');
        this.countBadge.classList.add('bg-red-600');
      } else {
        this.countBadge.classList.remove('bg-red-600');
        this.countBadge.classList.add('bg-yellow-500');
      }
    } else {
      this.countBadge.classList.add('hidden');
    }
  }
  
  renderNotifications(data) {
    const { notifications } = data;
    
    if (!notifications || notifications.length === 0) {
      this.list.innerHTML = `
        <div class="p-8 text-center text-gray-500">
          <div class="mb-2">
            <svg class="mx-auto h-12 w-12 text-gray-400" fill="none" stroke="currentColor" viewBox="0 0 24 24">
              <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 17h5l-1.405-1.405A2.032 2.032 0 0118 14.158V11a6.002 6.002 0 00-4-5.659V5a2 2 0 10-4 0v.341C7.67 6.165 6 8.388 6 11v3.159c0 .538-.214 1.055-.595 1.436L4 17h5m6 0v1a3 3 0 11-6 0v-1m6 0H9" />
            </svg>
          </div>
          <p class="text-sm font-medium">No notifications</p>
          <p class="text-xs mt-1">You're all caught up!</p>
        </div>
      `;
      return;
    }
    
    // Render notification items
    const html = notifications.map(notif => this.renderNotificationItem(notif)).join('');
    this.list.innerHTML = html;
  }
  
  renderNotificationItem(notif) {
    const bgColor = notif.type === 'critical' ? 'bg-red-50' : 'bg-yellow-50';
    const borderColor = notif.type === 'critical' ? 'border-red-200' : 'border-yellow-200';
    const textColor = notif.type === 'critical' ? 'text-red-800' : 'text-yellow-800';
    const titleColor = notif.type === 'critical' ? 'text-red-900' : 'text-yellow-900';
    
    // Handle special case for pending checkouts with cancel button
    const actions = notif.cancel_link 
      ? `
        <div class="flex gap-2 mt-2">
          <a href="${notif.link}" class="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline" onclick="window.notificationBadge?.closeDropdown()">
            ${notif.action_text || 'View'}
          </a>
          <button 
             onclick="window.notificationBadge?.cancelCheckout('${notif.cancel_link}')"
             class="text-xs font-medium text-red-600 hover:text-red-700 hover:underline">
            Cancel
          </button>
        </div>
      `
      : `
        <a href="${notif.link}" class="text-xs font-medium text-blue-600 hover:text-blue-700 hover:underline mt-2 inline-block" onclick="window.notificationBadge?.closeDropdown()">
          View Details →
        </a>
      `;
    
    return `
      <div class="border-b border-gray-100 last:border-b-0">
        <div class="p-4 ${bgColor} border-l-4 ${borderColor} hover:bg-opacity-75 transition-colors">
          <div class="flex-1 min-w-0">
            <p class="text-sm font-semibold ${titleColor}">${notif.title}</p>
            <p class="text-xs ${textColor} mt-1">${notif.message}</p>
            ${actions}
          </div>
        </div>
      </div>
    `;
  }
  
  async cancelCheckout(cancelUrl) {
    try {
      const response = await fetch(cancelUrl);
      if (response.ok) {
        // Show success toast
        if (window.toast) {
          window.toast('Checkout cancelled', true);
        }
        // Refresh notifications
        await this.fetchNotifications();
      } else {
        if (window.toast) {
          window.toast('Failed to cancel checkout', false);
        }
      }
    } catch (error) {
      console.error('Error cancelling checkout:', error);
      if (window.toast) {
        window.toast('Error cancelling checkout', false);
      }
    }
  }
}

export default NotificationBadge;
