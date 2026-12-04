"""Modern Web UI for B3nB0x-PLC - Dashboard & Module Management.

BASE MODULE - Always running!
All other UIs are accessible through this single port (8090) via:
- Direct routes (embedded pages)
- Reverse proxy (for external services)

Features:
- Modern, responsive design (Dark/Light mode)
- Module management (enable/disable/restart)
- Live status monitoring
- Reverse proxy to all sub-UIs (HMI, Engineering, REST API, Simulator)
- Real-time updates via WebSocket
- Self-explanatory, intuitive interface

Routes (ALL on port 8090):
    /                   - Dashboard (module overview)
    /modules            - Module management
    /modules/<id>       - Module detail & configuration
    /projects           - Project management
    /hardware           - Hardware configurator
    /lad                - LAD Editor
    /fbd                - FBD Editor
    /sfc                - SFC Editor
    /online             - Online diagnostics
    /simulator          - Simulator control
    /trace              - Trace/Record
    /libraries          - Library manager
    /versioning         - Git version control
    /multiuser          - Teamwork
    /deployment         - Deployment
    /hmi                - HMI Dashboard (PROXY to :8088)
    /engineering        - Engineering Editor (PROXY to :8080)
    /api/*              - REST API (PROXY to :8089)
    /simulator-web/*    - Simulator Webserver (PROXY to :8080)
"""
from __future__ import annotations

import json
import logging
import os
import threading
import urllib.request
import urllib.error
from http.server import HTTPServer, BaseHTTPRequestHandler
from typing import Optional
from urllib.parse import urlparse, parse_qs

log = logging.getLogger("b3nb0x_plc.web_ui")


# Reverse Proxy Configuration
# Maps URL paths to backend services
PROXY_ROUTES = {
    "/hmi": {"host": "127.0.0.1", "port": 8088, "strip_prefix": True},
    "/engineering": {"host": "127.0.0.1", "port": 8080, "strip_prefix": True},
    "/api/rest": {"host": "127.0.0.1", "port": 8089, "strip_prefix": False, "target_prefix": "/api"},
    "/simulator-web": {"host": "127.0.0.1", "port": 8080, "strip_prefix": True},
}


def proxy_request(handler, route_config: dict, path: str, method: str, body: bytes = None):
    """Forward a request to a backend service (reverse proxy)."""
    host = route_config["host"]
    port = route_config["port"]
    strip = route_config.get("strip_prefix", True)
    target_prefix = route_config.get("target_prefix", "")
    
    # Build target URL
    if strip:
        # Remove the route prefix (e.g., /hmi/foo -> /foo)
        prefix = path.split("?")[0]
        for route_path in PROXY_ROUTES:
            if prefix.startswith(route_path):
                path = prefix[len(route_path):] or "/"
                if "?" in path:
                    path = path + "?" + path.split("?")[1]
                break
    
    target_path = target_prefix + path
    if "?" in target_path:
        pass  # Keep query string
    
    url = f"http://{host}:{port}{target_path}"
    log.debug(f"Proxy: {method} {handler.path} -> {url}")
    
    try:
        # Build request
        req = urllib.request.Request(url, method=method)
        
        # Copy headers (except Host)
        for key, value in handler.headers.items():
            if key.lower() not in ("host", "content-length"):
                req.add_header(key, value)
        
        # Add body for POST/PUT
        data = body
        if data is None and method in ("POST", "PUT", "PATCH"):
            content_length = int(handler.headers.get("Content-Length", 0))
            if content_length > 0:
                data = handler.rfile.read(content_length)
        
        # Make request
        with urllib.request.urlopen(req, data=data, timeout=30) as response:
            response_body = response.read()
            response_headers = dict(response.headers)
            status = response.status
            
            # Send response back to client
            handler.send_response(status)
            for key, value in response_headers.items():
                if key.lower() not in ("transfer-encoding", "connection", "content-length"):
                    handler.send_header(key, value)
            handler.send_header("Content-Length", str(len(response_body)))
            handler.end_headers()
            handler.wfile.write(response_body)
            
    except urllib.error.HTTPError as e:
        # Forward error response
        error_body = e.read()
        handler.send_response(e.code)
        handler.send_header("Content-Type", e.headers.get("Content-Type", "text/plain"))
        handler.send_header("Content-Length", str(len(error_body)))
        handler.end_headers()
        handler.wfile.write(error_body)
        
    except Exception as e:
        log.error(f"Proxy error: {e}")
        error_msg = f"Proxy error: Backend service not available ({e})".encode()
        handler.send_response(502)
        handler.send_header("Content-Type", "text/plain")
        handler.send_header("Content-Length", str(len(error_msg)))
        handler.end_headers()
        handler.wfile.write(error_msg)


# Modern CSS Design System
MODERN_CSS = """
:root {
    /* Light Mode Colors */
    --bg-primary: #f8fafc;
    --bg-secondary: #ffffff;
    --bg-tertiary: #f1f5f9;
    --text-primary: #0f172a;
    --text-secondary: #475569;
    --text-muted: #94a3b8;
    --border-color: #e2e8f0;
    --accent-primary: #3b82f6;
    --accent-hover: #2563eb;
    --success: #22c55e;
    --warning: #f59e0b;
    --error: #ef4444;
    --info: #06b6d4;
    
    /* Shadows */
    --shadow-sm: 0 1px 2px 0 rgb(0 0 0 / 0.05);
    --shadow-md: 0 4px 6px -1px rgb(0 0 0 / 0.1);
    --shadow-lg: 0 10px 15px -3px rgb(0 0 0 / 0.1);
    
    /* Border Radius */
    --radius-sm: 0.375rem;
    --radius-md: 0.5rem;
    --radius-lg: 0.75rem;
    --radius-xl: 1rem;
    
    /* Transitions */
    --transition: all 0.2s ease;
}

[data-theme="dark"] {
    --bg-primary: #0f172a;
    --bg-secondary: #1e293b;
    --bg-tertiary: #334155;
    --text-primary: #f8fafc;
    --text-secondary: #cbd5e1;
    --text-muted: #64748b;
    --border-color: #334155;
    --accent-primary: #60a5fa;
    --accent-hover: #3b82f6;
    --success: #4ade80;
    --warning: #fbbf24;
    --error: #f87171;
    --info: #22d3ee;
}

* {
    margin: 0;
    padding: 0;
    box-sizing: border-box;
}

body {
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, 'Helvetica Neue', Arial, sans-serif;
    background: var(--bg-primary);
    color: var(--text-primary);
    line-height: 1.6;
    transition: var(--transition);
}

/* Layout */
.app {
    display: flex;
    min-height: 100vh;
}

.sidebar {
    width: 260px;
    background: var(--bg-secondary);
    border-right: 1px solid var(--border-color);
    padding: 1.5rem;
    display: flex;
    flex-direction: column;
    position: fixed;
    height: 100vh;
    overflow-y: auto;
}

.main-content {
    flex: 1;
    margin-left: 260px;
    padding: 2rem;
    min-height: 100vh;
}

/* Header */
.header {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 2rem;
}

.header h1 {
    font-size: 1.875rem;
    font-weight: 700;
}

.header-actions {
    display: flex;
    gap: 0.75rem;
    align-items: center;
}

/* Logo */
.logo {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    margin-bottom: 2rem;
    padding-bottom: 1.5rem;
    border-bottom: 1px solid var(--border-color);
}

.logo-icon {
    width: 40px;
    height: 40px;
    background: linear-gradient(135deg, var(--accent-primary), var(--info));
    border-radius: var(--radius-lg);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.5rem;
}

.logo-text {
    font-size: 1.25rem;
    font-weight: 700;
}

.logo-text span {
    color: var(--accent-primary);
}

/* Navigation */
.nav {
    flex: 1;
}

.nav-section {
    margin-bottom: 1.5rem;
}

.nav-section-title {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.05em;
    color: var(--text-muted);
    margin-bottom: 0.5rem;
    padding: 0 0.75rem;
}

.nav-item {
    display: flex;
    align-items: center;
    gap: 0.75rem;
    padding: 0.625rem 0.75rem;
    border-radius: var(--radius-md);
    color: var(--text-secondary);
    text-decoration: none;
    transition: var(--transition);
    font-size: 0.875rem;
    font-weight: 500;
}

.nav-item:hover {
    background: var(--bg-tertiary);
    color: var(--text-primary);
}

.nav-item.active {
    background: var(--accent-primary);
    color: white;
}

.nav-item .icon {
    font-size: 1.25rem;
    width: 24px;
    text-align: center;
}

/* Cards */
.card {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    box-shadow: var(--shadow-sm);
    transition: var(--transition);
}

.card:hover {
    box-shadow: var(--shadow-md);
}

.card-header {
    display: flex;
    justify-content: space-between;
    align-items: flex-start;
    margin-bottom: 1rem;
}

.card-title {
    font-size: 1rem;
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.card-description {
    font-size: 0.875rem;
    color: var(--text-secondary);
    margin-top: 0.25rem;
}

/* Module Grid */
.modules-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
    gap: 1.5rem;
}

.module-card {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-xl);
    padding: 1.5rem;
    transition: var(--transition);
    position: relative;
    overflow: hidden;
}

.module-card:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-lg);
}

.module-card::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 4px;
    background: var(--border-color);
    transition: var(--transition);
}

.module-card.enabled::before {
    background: linear-gradient(90deg, var(--success), var(--info));
}

.module-card.error::before {
    background: var(--error);
}

.module-header {
    display: flex;
    align-items: flex-start;
    gap: 1rem;
    margin-bottom: 1rem;
}

.module-icon {
    width: 48px;
    height: 48px;
    border-radius: var(--radius-lg);
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.5rem;
    background: var(--bg-tertiary);
}

.module-card.enabled .module-icon {
    background: linear-gradient(135deg, var(--accent-primary), var(--info));
}

.module-info {
    flex: 1;
}

.module-name {
    font-size: 1.125rem;
    font-weight: 600;
    margin-bottom: 0.25rem;
}

.module-desc {
    font-size: 0.875rem;
    color: var(--text-secondary);
    line-height: 1.5;
}

.module-status {
    display: flex;
    align-items: center;
    gap: 0.5rem;
    margin-bottom: 1rem;
}

.status-badge {
    display: inline-flex;
    align-items: center;
    gap: 0.375rem;
    padding: 0.25rem 0.75rem;
    border-radius: 9999px;
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.025em;
}

.status-badge::before {
    content: '';
    width: 8px;
    height: 8px;
    border-radius: 50%;
}

.status-running {
    background: rgba(34, 197, 94, 0.1);
    color: var(--success);
}

.status-running::before {
    background: var(--success);
    box-shadow: 0 0 8px var(--success);
}

.status-stopped {
    background: rgba(148, 163, 184, 0.1);
    color: var(--text-muted);
}

.status-stopped::before {
    background: var(--text-muted);
}

.status-error {
    background: rgba(239, 68, 68, 0.1);
    color: var(--error);
}

.status-error::before {
    background: var(--error);
}

.module-meta {
    display: flex;
    gap: 1rem;
    font-size: 0.75rem;
    color: var(--text-muted);
    margin-bottom: 1rem;
}

.module-meta span {
    display: flex;
    align-items: center;
    gap: 0.25rem;
}

.module-actions {
    display: flex;
    gap: 0.5rem;
}

/* Buttons */
.btn {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 0.5rem;
    padding: 0.625rem 1.25rem;
    border-radius: var(--radius-md);
    font-size: 0.875rem;
    font-weight: 500;
    border: none;
    cursor: pointer;
    transition: var(--transition);
    text-decoration: none;
}

.btn-primary {
    background: var(--accent-primary);
    color: white;
}

.btn-primary:hover {
    background: var(--accent-hover);
}

.btn-secondary {
    background: var(--bg-tertiary);
    color: var(--text-primary);
}

.btn-secondary:hover {
    background: var(--border-color);
}

.btn-success {
    background: var(--success);
    color: white;
}

.btn-danger {
    background: var(--error);
    color: white;
}

.btn-sm {
    padding: 0.375rem 0.75rem;
    font-size: 0.75rem;
}

.btn-icon {
    padding: 0.5rem;
    width: 36px;
    height: 36px;
}

/* Toggle Switch */
.toggle {
    position: relative;
    width: 48px;
    height: 26px;
    background: var(--bg-tertiary);
    border-radius: 9999px;
    cursor: pointer;
    transition: var(--transition);
    border: 2px solid var(--border-color);
}

.toggle::after {
    content: '';
    position: absolute;
    top: 2px;
    left: 2px;
    width: 18px;
    height: 18px;
    background: white;
    border-radius: 50%;
    transition: var(--transition);
    box-shadow: var(--shadow-sm);
}

.toggle.active {
    background: var(--success);
    border-color: var(--success);
}

.toggle.active::after {
    left: 24px;
}

/* Stats */
.stats-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1.5rem;
    margin-bottom: 2rem;
}

.stat-card {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1.25rem;
}

.stat-value {
    font-size: 2rem;
    font-weight: 700;
    line-height: 1;
    margin-bottom: 0.5rem;
}

.stat-label {
    font-size: 0.875rem;
    color: var(--text-secondary);
}

.stat-icon {
    float: right;
    font-size: 2rem;
    opacity: 0.5;
}

/* Theme Toggle */
.theme-toggle {
    width: 40px;
    height: 40px;
    border-radius: var(--radius-md);
    background: var(--bg-tertiary);
    border: none;
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.25rem;
    transition: var(--transition);
}

.theme-toggle:hover {
    background: var(--border-color);
}

/* Search */
.search-box {
    position: relative;
    margin-bottom: 1.5rem;
}

.search-box input {
    width: 100%;
    padding: 0.75rem 1rem 0.75rem 2.75rem;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    background: var(--bg-secondary);
    color: var(--text-primary);
    font-size: 0.875rem;
    transition: var(--transition);
}

.search-box input:focus {
    outline: none;
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.search-box::before {
    content: '🔍';
    position: absolute;
    left: 1rem;
    top: 50%;
    transform: translateY(-50%);
    font-size: 0.875rem;
}

/* Category Filter */
.category-filters {
    display: flex;
    gap: 0.5rem;
    margin-bottom: 1.5rem;
    flex-wrap: wrap;
}

.category-btn {
    padding: 0.5rem 1rem;
    border-radius: 9999px;
    border: 1px solid var(--border-color);
    background: var(--bg-secondary);
    color: var(--text-secondary);
    font-size: 0.875rem;
    cursor: pointer;
    transition: var(--transition);
}

.category-btn:hover {
    background: var(--bg-tertiary);
}

.category-btn.active {
    background: var(--accent-primary);
    color: white;
    border-color: var(--accent-primary);
}

/* Loading */
.loading {
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 3rem;
}

.spinner {
    width: 40px;
    height: 40px;
    border: 3px solid var(--border-color);
    border-top-color: var(--accent-primary);
    border-radius: 50%;
    animation: spin 1s linear infinite;
}

@keyframes spin {
    to { transform: rotate(360deg); }
}

/* Toast Notifications */
.toast-container {
    position: fixed;
    bottom: 1.5rem;
    right: 1.5rem;
    display: flex;
    flex-direction: column;
    gap: 0.5rem;
    z-index: 1000;
}

.toast {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem 1.25rem;
    box-shadow: var(--shadow-lg);
    display: flex;
    align-items: center;
    gap: 0.75rem;
    min-width: 300px;
    animation: slideIn 0.3s ease;
}

@keyframes slideIn {
    from {
        transform: translateX(100%);
        opacity: 0;
    }
    to {
        transform: translateX(0);
        opacity: 1;
    }
}

.toast.success {
    border-left: 4px solid var(--success);
}

.toast.error {
    border-left: 4px solid var(--error);
}

/* Empty State */
.empty-state {
    text-align: center;
    padding: 4rem 2rem;
    color: var(--text-muted);
}

.empty-state-icon {
    font-size: 4rem;
    margin-bottom: 1rem;
    opacity: 0.5;
}

/* Responsive */
@media (max-width: 768px) {
    .sidebar {
        transform: translateX(-100%);
        z-index: 100;
    }
    
    .sidebar.open {
        transform: translateX(0);
    }
    
    .main-content {
        margin-left: 0;
    }
    
    .modules-grid {
        grid-template-columns: 1fr;
    }
}

/* Utility */
.text-success { color: var(--success); }
.text-error { color: var(--error); }
.text-warning { color: var(--warning); }
.text-muted { color: var(--text-muted); }

.hidden { display: none !important; }
"""


# JavaScript for interactivity
MODERN_JS = """
// Theme Management
const themeToggle = document.getElementById('theme-toggle');
const savedTheme = localStorage.getItem('theme') || 'light';
document.documentElement.setAttribute('data-theme', savedTheme);
updateThemeIcon(savedTheme);

themeToggle?.addEventListener('click', () => {
    const current = document.documentElement.getAttribute('data-theme');
    const next = current === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    localStorage.setItem('theme', next);
    updateThemeIcon(next);
});

function updateThemeIcon(theme) {
    if (themeToggle) {
        themeToggle.textContent = theme === 'dark' ? '☀️' : '🌙';
    }
}

// Module Management
async function toggleModule(moduleId, enabled) {
    const action = enabled ? 'disable' : 'enable';
    try {
        const response = await fetch(`/api/modules/${moduleId}/${action}`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
        });
        const data = await response.json();
        if (data.success) {
            showToast(`${enabled ? 'Disabled' : 'Enabled'} module`, 'success');
            setTimeout(() => location.reload(), 500);
        } else {
            showToast(data.error || 'Failed to toggle module', 'error');
        }
    } catch (err) {
        showToast('Network error', 'error');
    }
}

async function restartModule(moduleId) {
    try {
        const response = await fetch(`/api/modules/${moduleId}/restart`, {
            method: 'POST',
        });
        const data = await response.json();
        if (data.success) {
            showToast('Module restarted', 'success');
            setTimeout(() => location.reload(), 500);
        } else {
            showToast(data.error || 'Failed to restart', 'error');
        }
    } catch (err) {
        showToast('Network error', 'error');
    }
}

// Toast Notifications
function showToast(message, type = 'success') {
    const container = document.getElementById('toast-container') || createToastContainer();
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `
        <span>${type === 'success' ? '✅' : '❌'}</span>
        <span>${message}</span>
    `;
    container.appendChild(toast);
    setTimeout(() => toast.remove(), 3000);
}

function createToastContainer() {
    const container = document.createElement('div');
    container.id = 'toast-container';
    container.className = 'toast-container';
    document.body.appendChild(container);
    return container;
}

// Category Filter
function filterCategory(category) {
    document.querySelectorAll('.category-btn').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.category === category);
    });
    document.querySelectorAll('.module-card').forEach(card => {
        if (category === 'all' || card.dataset.category === category) {
            card.classList.remove('hidden');
        } else {
            card.classList.add('hidden');
        }
    });
}

// Search Filter
function searchModules(query) {
    query = query.toLowerCase();
    document.querySelectorAll('.module-card').forEach(card => {
        const text = card.textContent.toLowerCase();
        card.classList.toggle('hidden', !text.includes(query));
    });
}

// Auto-refresh status
setInterval(async () => {
    try {
        const response = await fetch('/api/status');
        const data = await response.json();
        updateStats(data);
    } catch (err) {
        console.error('Status refresh failed:', err);
    }
}, 5000);

function updateStats(data) {
    // Update stat cards if they exist
    const stats = {
        'stat-modules': data.enabled + '/' + data.total,
        'stat-running': data.running,
        'stat-errors': data.errors,
    };
    Object.entries(stats).forEach(([id, value]) => {
        const el = document.getElementById(id);
        if (el) el.textContent = value;
    });
}

// Mobile menu toggle
function toggleSidebar() {
    document.querySelector('.sidebar')?.classList.toggle('open');
}

// ============================================================================
// All links are RELATIVE - no rewriting needed!
// Everything runs on the same port (8090) via reverse proxy
// ============================================================================
// No JavaScript URL rewriting required anymore!
// All links like /hmi, /engineering, /api/rest work automatically
"""


def get_dashboard_html(manager) -> str:
    """Generate the main dashboard HTML."""
    status = manager.get_status()
    modules = manager.list_modules()
    
    # Stats
    stats_html = f"""
    <div class="stats-grid">
        <div class="stat-card">
            <div class="stat-icon">📦</div>
            <div class="stat-value" id="stat-modules">{status['enabled']}/{status['total']}</div>
            <div class="stat-label">Active Modules</div>
        </div>
        <div class="stat-card">
            <div class="stat-icon">▶️</div>
            <div class="stat-value" id="stat-running">{status['running']}</div>
            <div class="stat-label">Running</div>
        </div>
        <div class="stat-card">
            <div class="stat-icon">❌</div>
            <div class="stat-value" id="stat-errors">{status['errors']}</div>
            <div class="stat-label">Errors</div>
        </div>
        <div class="stat-card">
            <div class="stat-icon">⚡</div>
            <div class="stat-value">v0.3.0</div>
            <div class="stat-label">B3nB0x-PLC Version</div>
        </div>
    </div>
    """
    
    # Categories
    categories = {}
    for m in modules:
        if m.category not in categories:
            categories[m.category] = []
        categories[m.category].append(m)
    
    category_names = {
        'core': '⚙️ Core',
        'connectivity': '🔌 Connectivity',
        'ui': '🖥️ User Interface',
        'integration': '🔗 Integrations',
        'tools': '🛠️ Tools',
    }
    
    category_filters = '<button class="category-btn active" data-category="all" onclick="filterCategory(\'all\')">All</button>'
    for cat in categories.keys():
        category_filters += f'<button class="category-btn" data-category="{cat}" onclick="filterCategory(\'{cat}\')">{category_names.get(cat, cat)}</button>'
    
    # Module cards
    modules_html = ""
    for m in modules:
        state_class = "running" if m.state.value == "running" else ("error" if m.state.value == "error" else "stopped")
        enabled_class = "enabled" if m.enabled else ""
        error_class = "error" if m.state.value == "error" else ""
        
        # Quick links - ALL via Web Dashboard (port 8090)
        # No more external ports shown!
        links_html = ""
        # built outside the f-string: backslashes in f-string expressions need Python >= 3.12
        restart_html = ""
        if m.enabled and m.id not in ('core', 'web-ui'):
            restart_html = f'<button class="btn btn-secondary btn-sm" onclick="restartModule(\'{m.id}\')">🔄 Restart</button>'
        if m.url and m.enabled and m.id not in ("core", "web-ui"):
            # URL is a path on the Web Dashboard (e.g., /hmi, /engineering, /api/rest)
            links_html = f'<a href="{m.url}" target="_blank" class="btn btn-primary btn-sm">Open →</a>'
        
        # Show access path instead of port
        if m.url and m.id not in ("core", "web-ui"):
            access_info = f'<span>🔗 {m.url}</span>'
        elif m.id == "web-ui":
            access_info = '<span>🏠 Basis-Modul (immer aktiv)</span>'
        elif m.id == "core":
            access_info = '<span>⚙️ System-Kern</span>'
        else:
            access_info = f'<span>🔌 Port {m.port} (intern)</span>' if m.port else ''
        
        modules_html += f"""
        <div class="module-card {enabled_class} {error_class}" data-category="{m.category}">
            <div class="module-header">
                <div class="module-icon">{m.icon}</div>
                <div class="module-info">
                    <div class="module-name">{m.name}</div>
                    <div class="module-desc">{m.description}</div>
                </div>
            </div>
            <div class="module-status">
                <span class="status-badge status-{state_class}">{m.state.value}</span>
            </div>
            <div class="module-meta">
                {access_info}
                <span>📦 v{m.version}</span>
            </div>
            <div class="module-actions">
                <div class="toggle {'active' if m.enabled else ''}" 
                     onclick="toggleModule('{m.id}', {str(m.enabled).lower()})" 
                     title="{'Disable' if m.enabled else 'Enable'} module">
                </div>
                {restart_html}
                {links_html}
            </div>
        </div>
        """
    
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>B3nB0x-PLC Dashboard</title>
    <style>{MODERN_CSS}</style>
</head>
<body>
    <div class="app">
        <aside class="sidebar">
            <div class="logo">
                <div class="logo-icon">🔌</div>
                <div class="logo-text">PLC<span>Bridge</span></div>
            </div>
            <nav class="nav">
                <div class="nav-section">
                    <div class="nav-section-title">Main</div>
                    <a href="/" class="nav-item active">
                        <span class="icon">📊</span>
                        <span>Dashboard</span>
                    </a>
                    <a href="/modules" class="nav-item">
                        <span class="icon">📦</span>
                        <span>Modules</span>
                    </a>
                </div>
                <div class="nav-section">
                    <div class="nav-section-title">Interfaces (alle über Port 8090)</div>
                    <a href="/hmi" target="_blank" class="nav-item">
                        <span class="icon">📊</span>
                        <span>HMI Dashboard</span>
                    </a>
                    <a href="/engineering" target="_blank" class="nav-item">
                        <span class="icon">💻</span>
                        <span>Engineering</span>
                    </a>
                    <a href="/api/rest" target="_blank" class="nav-item">
                        <span class="icon">🌐</span>
                        <span>REST API</span>
                    </a>
                </div>
                <div class="nav-section">
                    <div class="nav-section-title">Tools (integriert)</div>
                    <a href="/online" class="nav-item">
                        <span class="icon">🔍</span>
                        <span>Online Diagnose</span>
                    </a>
                    <a href="/simulator" class="nav-item">
                        <span class="icon">🎮</span>
                        <span>Simulator</span>
                    </a>
                    <a href="/trace" class="nav-item">
                        <span class="icon">📈</span>
                        <span>Trace/Record</span>
                    </a>
                    <a href="/lad" class="nav-item">
                        <span class="icon">⚡</span>
                        <span>LAD Editor</span>
                    </a>
                    <a href="/fbd" class="nav-item">
                        <span class="icon">🔲</span>
                        <span>FBD Editor</span>
                    </a>
                    <a href="/sfc" class="nav-item">
                        <span class="icon">🔄</span>
                        <span>SFC Editor</span>
                    </a>
                </div>
                <div class="nav-section">
                    <div class="nav-section-title">System</div>
                    <a href="/api/status" target="_blank" class="nav-item">
                        <span class="icon">ℹ️</span>
                        <span>Status API</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>Dashboard</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle" title="Toggle theme">🌙</button>
                    <button class="btn btn-primary" onclick="location.reload()">🔄 Refresh</button>
                </div>
            </div>
            
            {stats_html}
            
            <div class="search-box">
                <input type="text" placeholder="Search modules..." oninput="searchModules(this.value)">
            </div>
            
            <div class="category-filters">
                {category_filters}
            </div>
            
            <div class="modules-grid">
                {modules_html}
            </div>
        </main>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>{MODERN_JS}</script>
</body>
</html>"""


class WebUIHandler(BaseHTTPRequestHandler):
    """HTTP handler for the modern Web UI."""

    manager = None  # Set by server

    def log_message(self, format, *args):
        log.debug("%s - %s", self.address_string(), format % args)

    def _send_html(self, html: str, status: int = 200):
        body = html.encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_json(self, data, status: int = 200):
        body = json.dumps(data, default=str).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        self.wfile.write(body)

    def _send_error(self, message: str, status: int = 400):
        self._send_json({"error": message, "success": False}, status)

    def _read_body(self) -> dict:
        content_length = int(self.headers.get("Content-Length", 0))
        if content_length == 0:
            return {}
        body = self.rfile.read(content_length).decode("utf-8")
        try:
            return json.loads(body)
        except json.JSONDecodeError:
            return {}

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        manager = self.manager

        try:
            # Check proxy routes FIRST
            for route_path, route_config in PROXY_ROUTES.items():
                if path == route_path or path.startswith(route_path + "/"):
                    proxy_request(self, route_config, path, "GET")
                    return
            
            # API proxy for REST API (port 8089)
            if path.startswith("/api/rest/"):
                # Rewrite /api/rest/xxx to /api/xxx on backend
                backend_path = "/api/" + path[len("/api/rest/"):]
                proxy_request(self, {"host": "127.0.0.1", "port": 8089, "strip_prefix": False}, backend_path, "GET")
                return
            
            # Dashboard
            if path == "/" or path == "/dashboard":
                self._send_html(get_dashboard_html(manager))
                return

            # Projects page (Step 1: Project Management UI)
            if path == "/projects":
                from .project_ui import get_projects_page_html
                from .project import get_project_manager
                pm = get_project_manager()
                self._send_html(get_projects_page_html(pm))
                return

            # Project detail page
            if path.startswith("/projects/"):
                from .project_ui import get_project_detail_html
                from .project import get_project_manager
                project_id = path.split("/")[-1]
                pm = get_project_manager()
                self._send_html(get_project_detail_html(pm, project_id))
                return
            
            # Hardware Configurator (Step 2)
            if path == "/hardware":
                from .hardware_config import get_hardware_config_html
                self._send_html(get_hardware_config_html())
                return
            
            # LAD Editor (Step 3)
            if path == "/lad":
                from .lad_editor import get_lad_editor_html
                self._send_html(get_lad_editor_html())
                return
            
            # Online Diagnostics (Step 4)
            if path == "/online":
                from .online_diag import get_online_diag_html, get_diagnostics
                diag = get_diagnostics()
                self._send_html(get_online_diag_html(diag))
                return
            
            # FBD Editor (v0.7.0)
            if path == "/fbd":
                from .fbd_editor import get_fbd_editor_html
                self._send_html(get_fbd_editor_html())
                return
            
            # Simulator Pro (v0.7.0)
            if path == "/simulator":
                from .simulator_pro import get_simulator_html
                self._send_html(get_simulator_html())
                return
            
            # Trace/Record (v0.7.0)
            if path == "/trace":
                from .trace_record import get_trace_html
                self._send_html(get_trace_html())
                return
            
            # Libraries (v0.8.0)
            if path == "/libraries":
                from .library import get_library_html
                self._send_html(get_library_html())
                return
            
            # Versioning (v0.8.0)
            if path == "/versioning":
                from .versioning import get_versioning_html
                self._send_html(get_versioning_html())
                return
            
            # Multiuser (v0.8.0)
            if path == "/multiuser":
                from .multiuser import get_multiuser_html
                self._send_html(get_multiuser_html())
                return
            
            # SFC Editor (v1.0.0)
            if path == "/sfc":
                from .sfc_editor import get_sfc_editor_html
                self._send_html(get_sfc_editor_html())
                return
            
            # Deployment (v1.0.0)
            if path == "/deployment":
                from .deployment import get_deployment_html
                self._send_html(get_deployment_html())
                return

            # Modules page (same as dashboard for now)
            if path == "/modules":
                self._send_html(get_dashboard_html(manager))
                return

            # API: Status
            if path == "/api/status":
                manager.update_stats()
                self._send_json(manager.get_status())
                return

            # API: List modules
            if path == "/api/modules":
                category = parse_qs(parsed.query).get("category", [None])[0]
                self._send_json({
                    "success": True,
                    "modules": manager.list_modules_dict(category),
                })
                return
            
            # API: List projects (Step 1)
            if path == "/api/projects":
                from .project import get_project_manager
                pm = get_project_manager()
                self._send_json({
                    "success": True,
                    "projects": pm.list_projects(),
                    "recent": pm.list_recent(),
                })
                return
            
            # API: Get project (Step 1)
            if path.startswith("/api/projects/"):
                from .project import get_project_manager, Project
                project_id = path.split("/")[-1]
                pm = get_project_manager()
                for p in pm.list_projects():
                    if p["id"] == project_id:
                        project = Project.load(p["file_path"])
                        self._send_json({
                            "success": True,
                            "project": project.to_dict(),
                        })
                        return
                self._send_error("Project not found", 404)
                return
            
            # API: Hardware library (Step 2)
            if path == "/api/hardware/library":
                from .hardware_config import handle_hardware_api
                status, data = handle_hardware_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: LAD library (Step 3)
            if path == "/api/lad/library":
                from .lad_editor import handle_lad_api
                status, data = handle_lad_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: Online diagnostics (Step 4)
            if path.startswith("/api/online"):
                from .online_diag import handle_online_api, get_diagnostics
                diag = get_diagnostics()
                status, data = handle_online_api(path, "GET", {}, diag)
                self._send_json(data, status)
                return
            
            # API: FBD library (v0.7.0)
            if path == "/api/fbd/library":
                from .fbd_editor import handle_fbd_api
                status, data = handle_fbd_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: Simulator status (v0.7.0)
            if path == "/api/simulator/status":
                from .simulator_pro import handle_simulator_api
                status, data = handle_simulator_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: Trace sessions (v0.7.0)
            if path.startswith("/api/trace"):
                from .trace_record import handle_trace_api
                status, data = handle_trace_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: Libraries (v0.8.0)
            if path.startswith("/api/libraries"):
                from .library import handle_library_api
                status, data = handle_library_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: Git/Versioning (v0.8.0)
            if path.startswith("/api/git"):
                from .versioning import handle_git_api
                status, data = handle_git_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: Multiuser (v0.8.0)
            if path.startswith("/api/multiuser"):
                from .multiuser import handle_multiuser_api
                status, data = handle_multiuser_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: SFC (v1.0.0)
            if path.startswith("/api/sfc"):
                from .sfc_editor import handle_sfc_api
                status, data = handle_sfc_api(path, "GET", {})
                self._send_json(data, status)
                return
            
            # API: Deployment (v1.0.0)
            if path.startswith("/api/deployment"):
                from .deployment import handle_deployment_api
                status, data = handle_deployment_api(path, "GET", {})
                self._send_json(data, status)
                return

            # API: Module info
            if path.startswith("/api/modules/"):
                parts = path.split("/")
                if len(parts) >= 4:
                    module_id = parts[3]
                    info = manager.get_info(module_id)
                    if info:
                        self._send_json({"success": True, "module": info.to_dict()})
                    else:
                        self._send_error("Module not found", 404)
                    return

            # Static files would go here
            self._send_error("Not found", 404)

        except Exception as e:
            log.exception("GET error")
            self._send_error(str(e), 500)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path
        manager = self.manager

        try:
            # Check proxy routes FIRST
            for route_path, route_config in PROXY_ROUTES.items():
                if path == route_path or path.startswith(route_path + "/"):
                    proxy_request(self, route_config, path, "POST")
                    return
            
            # API proxy for REST API
            if path.startswith("/api/rest/"):
                backend_path = "/api/" + path[len("/api/rest/"):]
                proxy_request(self, {"host": "127.0.0.1", "port": 8089, "strip_prefix": False}, backend_path, "POST")
                return
            
            # Project API (Step 1)
            if path.startswith("/api/projects"):
                from .project_ui import handle_project_api
                from .project import get_project_manager
                pm = get_project_manager()
                body = self._read_body()
                status, data = handle_project_api(path, "POST", body, pm)
                self._send_json(data, status)
                return
            
            # Hardware Config API (Step 2)
            if path.startswith("/api/hardware"):
                from .hardware_config import handle_hardware_api
                body = self._read_body()
                status, data = handle_hardware_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # LAD Editor API (Step 3)
            if path.startswith("/api/lad"):
                from .lad_editor import handle_lad_api
                body = self._read_body()
                status, data = handle_lad_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # Online Diagnostics API (Step 4)
            if path.startswith("/api/online"):
                from .online_diag import handle_online_api, get_diagnostics
                diag = get_diagnostics()
                body = self._read_body()
                status, data = handle_online_api(path, "POST", body, diag)
                self._send_json(data, status)
                return
            
            # FBD Editor API (v0.7.0)
            if path.startswith("/api/fbd"):
                from .fbd_editor import handle_fbd_api
                body = self._read_body()
                status, data = handle_fbd_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # Simulator Pro API (v0.7.0)
            if path.startswith("/api/simulator"):
                from .simulator_pro import handle_simulator_api
                body = self._read_body()
                status, data = handle_simulator_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # Trace/Record API (v0.7.0)
            if path.startswith("/api/trace"):
                from .trace_record import handle_trace_api
                body = self._read_body()
                status, data = handle_trace_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # Library API (v0.8.0)
            if path.startswith("/api/libraries"):
                from .library import handle_library_api
                body = self._read_body()
                status, data = handle_library_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # Git/Versioning API (v0.8.0)
            if path.startswith("/api/git"):
                from .versioning import handle_git_api
                body = self._read_body()
                status, data = handle_git_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # Multiuser API (v0.8.0)
            if path.startswith("/api/multiuser"):
                from .multiuser import handle_multiuser_api
                body = self._read_body()
                status, data = handle_multiuser_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # SFC Editor API (v1.0.0)
            if path.startswith("/api/sfc"):
                from .sfc_editor import handle_sfc_api
                body = self._read_body()
                status, data = handle_sfc_api(path, "POST", body)
                self._send_json(data, status)
                return
            
            # Deployment API (v1.0.0)
            if path.startswith("/api/deployment"):
                from .deployment import handle_deployment_api
                body = self._read_body()
                status, data = handle_deployment_api(path, "POST", body)
                self._send_json(data, status)
                return

            # Enable module
            if path.startswith("/api/modules/") and path.endswith("/enable"):
                module_id = path.split("/")[3]
                body = self._read_body()
                success = manager.enable_module(module_id, body.get("config"))
                self._send_json({
                    "success": success,
                    "module": manager.get_info(module_id).to_dict() if success else None,
                })
                return

            # Disable module
            if path.startswith("/api/modules/") and path.endswith("/disable"):
                module_id = path.split("/")[3]
                success = manager.disable_module(module_id)
                self._send_json({
                    "success": success,
                    "module": manager.get_info(module_id).to_dict() if success else None,
                })
                return

            # Restart module
            if path.startswith("/api/modules/") and path.endswith("/restart"):
                module_id = path.split("/")[3]
                success = manager.restart_module(module_id)
                self._send_json({"success": success})
                return

            # Configure module
            if path.startswith("/api/modules/") and path.endswith("/config"):
                module_id = path.split("/")[3]
                body = self._read_body()
                success = manager.configure_module(module_id, body.get("config", {}))
                self._send_json({"success": success})
                return

            self._send_error("Not found", 404)

        except Exception as e:
            log.exception("POST error")
            self._send_error(str(e), 500)

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type")
        self.end_headers()


def run_web_ui(host: str = "0.0.0.0", port: int = 8090, manager=None, start_modules: bool = True):
    """Run the modern Web UI server.
    
    Args:
        host: Bind host
        port: Port to listen on
        manager: Module manager instance
        start_modules: If True, start all enabled modules (default: True)
                      If False, run standalone (only Web UI, no other modules)
    """
    if manager is None:
        from .modules import get_manager
        manager = get_manager()
        if start_modules:
            # Start all enabled modules
            for info in manager.list_modules():
                if info.enabled and info.id not in ("core", "web-ui"):
                    manager.enable_module(info.id)

    WebUIHandler.manager = manager

    server = HTTPServer((host, port), WebUIHandler)
    
    print(f"\n🖥️  B3nB0x-PLC Web Dashboard")
    print(f"   URL:     http://{host}:{port}")
    print(f"   All UIs accessible via reverse proxy!")
    print(f"   /hmi, /engineering, /api/rest, etc.")
    print("")
    
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nShutting down...")
        server.shutdown()


def run_web_ui_standalone(host: str = "0.0.0.0", port: int = 8090):
    """Run Web UI standalone (without starting other modules).
    
    Use this when other modules run as separate services.
    Creates a minimal module manager that doesn't start any modules.
    """
    from .modules import ModuleManager, ModuleInfo, ModuleState
    
    # Create a minimal manager with NO enabled modules
    # (except core and web-ui which are always "running")
    manager = ModuleManager.__new__(ModuleManager)  # Create without __init__
    manager.config_dir = "/tmp/b3nb0x-plc-web"
    manager.config_file = "/tmp/b3nb0x-plc-web/modules.json"
    manager._modules = {}
    manager._infos = {}
    manager._lock = __import__("threading").Lock()
    manager._running = False
    
    # Register only core and web-ui as "running" (for display)
    from .modules import CoreModule, WebUIModule
    manager._infos["core"] = ModuleInfo(
        id="core", name="Core Daemon", description="Main B3nB0x-PLC daemon",
        icon="⚙️", category="core", enabled=True, state=ModuleState.RUNNING
    )
    manager._infos["web-ui"] = ModuleInfo(
        id="web-ui", name="Web Dashboard", description="This Web Dashboard (BASE)",
        icon="🖥️", category="core", enabled=True, state=ModuleState.RUNNING, port=port, url="/"
    )
    
    # Register other modules as "stopped" (they run separately)
    other_modules = [
        ("mqtt", "MQTT Bridge", "📡", "connectivity"),
        ("rest-api", "REST API", "🌐", "ui"),
        ("hmi", "HMI Dashboard", "📊", "ui"),
        ("engineering", "Engineering Editor", "💻", "ui"),
        ("opcua-server", "OPC-UA Server", "🔷", "connectivity"),
    ]
    for mid, name, icon, cat in other_modules:
        manager._infos[mid] = ModuleInfo(
            id=mid, name=name, description=f"{name} (via separate service)",
            icon=icon, category=cat, enabled=False, state=ModuleState.STOPPED
        )
    
    run_web_ui(host=host, port=port, manager=manager, start_modules=False)


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="B3nB0x-PLC Modern Web UI (BASE MODULE - always running)")
    ap.add_argument("--host", default="0.0.0.0")
    ap.add_argument("--port", "-p", type=int, default=8090)
    ap.add_argument("--with-modules", action="store_true", 
                    help="Start all enabled modules (default: standalone, modules run separately)")
    args = ap.parse_args()
    
    if args.with_modules:
        run_web_ui(args.host, args.port, start_modules=True)
    else:
        run_web_ui_standalone(args.host, args.port)
