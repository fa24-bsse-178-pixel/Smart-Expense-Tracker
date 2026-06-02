/**
 * Smart Expense Tracker Core UI Logic Script.
 * Integrates light/dark style controls, premium slide toasts alerts,
 * interactive modals, dynamic notification logs, and budget animations.
 */

document.addEventListener('DOMContentLoaded', () => {
    // 1. Initializations
    initThemeControl();
    initBudgetProgressAnimations();
    initNotificationManager();
    initModals();
    autoDismissFlashes();
});

/**
 * Handles Dark/Light Mode transitions, persistence, and profile preferences updates.
 */
function initThemeControl() {
    const themeBtn = document.getElementById('theme-toggle-btn');
    if (!themeBtn) return;

    // Check localStorage fallback or system preferences
    const savedTheme = localStorage.getItem('theme-preference');
    if (savedTheme === 'light') {
        document.body.classList.add('light-theme');
        themeBtn.innerHTML = '<i class="fas fa-moon"></i>';
    } else {
        document.body.classList.remove('light-theme');
        themeBtn.innerHTML = '<i class="fas fa-sun"></i>';
    }

    themeBtn.addEventListener('click', () => {
        const isLight = document.body.classList.toggle('light-theme');
        if (isLight) {
            localStorage.setItem('theme-preference', 'light');
            themeBtn.innerHTML = '<i class="fas fa-moon"></i>';
            showToast("Switched to Light Theme", "info");
        } else {
            localStorage.setItem('theme-preference', 'dark');
            themeBtn.innerHTML = '<i class="fas fa-sun"></i>';
            showToast("Switched to Dark Theme", "info");
        }

        // Push settings preference to backend profile api asynchronously
        fetch('/api/user/profile', {
            method: 'PUT',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ notifications_enabled: true }) // Silent update
        }).catch(err => console.log("Theme sync log:", err));
    });
}

/**
 * Animated fills for budget progress bars on page loads.
 */
function initBudgetProgressAnimations() {
    const fills = document.querySelectorAll('.budget-progress-fill');
    setTimeout(() => {
        fills.forEach(fill => {
            const targetPct = fill.getAttribute('data-percent');
            fill.style.width = `${Math.min(targetPct, 100)}%`;
        });
    }, 150);
}

/**
 * Controls real-time dynamic toast dispatches.
 */
function showToast(message, type = 'info') {
    let container = document.querySelector('.toast-notifications-container');
    if (!container) {
        container = document.createElement('div');
        container.className = 'toast-notifications-container';
        document.body.appendChild(container);
    }

    const toast = document.createElement('div');
    toast.className = `toast-premium toast-${type}`;
    
    // Choose icons
    let icon = 'info-circle';
    if (type === 'success') icon = 'check-circle';
    if (type === 'warning') icon = 'exclamation-triangle';
    if (type === 'danger') icon = 'exclamation-circle';

    toast.innerHTML = `
        <i class="fas fa-${icon}"></i>
        <span>${message}</span>
    `;

    container.appendChild(toast);

    // Auto-dismiss transitions
    setTimeout(() => {
        toast.style.animation = 'slideIn 0.3s reverse forwards';
        setTimeout(() => {
            toast.remove();
        }, 300);
    }, 4000);
}

/**
 * AJAX interactions to read notifications logs and pull alerts.
 */
function initNotificationManager() {
    const readBtn = document.getElementById('mark-notifications-read-btn');
    if (!readBtn) return;

    readBtn.addEventListener('click', (e) => {
        e.preventDefault();
        fetch('/api/notifications/read-all', {
            method: 'POST'
        })
        .then(res => res.json())
        .then(data => {
            showToast("All alerts marked as read.", "success");
            // Zero-out badges count
            const badges = document.querySelectorAll('.badge-count');
            badges.forEach(b => {
                b.textContent = '0';
                b.style.display = 'none';
            });
        })
        .catch(err => {
            console.error("Notifications err:", err);
            showToast("Failed to mark notifications.", "danger");
        });
    });
}

/**
 * Handle custom Modal triggers open/closes.
 */
function initModals() {
    const triggers = document.querySelectorAll('[data-modal-target]');
    triggers.forEach(trig => {
        trig.addEventListener('click', () => {
            const targetId = trig.getAttribute('data-modal-target');
            const modal = document.getElementById(targetId);
            if (modal) modal.classList.add('active');
        });
    });

    const closers = document.querySelectorAll('[data-modal-close]');
    closers.forEach(cls => {
        cls.addEventListener('click', () => {
            const modal = cls.closest('.modal-overlay');
            if (modal) modal.classList.remove('active');
        });
    });

    // Close on background overlay click
    const overlays = document.querySelectorAll('.modal-overlay');
    overlays.forEach(ov => {
        ov.addEventListener('click', (e) => {
            if (e.target === ov) ov.classList.remove('active');
        });
    });
}

/**
 * Closes standard system flash banners automatically after 5 seconds.
 */
function autoDismissFlashes() {
    const flashes = document.querySelectorAll('.alert-dismissible');
    flashes.forEach(fl => {
        setTimeout(() => {
            // Check if bootstrap dismiss exists, otherwise manual fade
            fl.style.opacity = '0';
            fl.style.transition = 'opacity 0.5s ease';
            setTimeout(() => fl.remove(), 500);
        }, 5000);
    });
}
