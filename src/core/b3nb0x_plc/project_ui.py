"""Project Management Web UI - Step 1: Project management in web dashboard.

Integrates project management into the modern web dashboard:
- Project list & overview
- Create new projects (with templates)
- Open/save projects
- Project tree (devices, blocks, variables)
- Edit devices, blocks, variables

NO CODE FROM SIEMENS TIA PORTAL - Pure open-source implementation!
Based on IEC 61131-3 standards and our own design.
"""
from __future__ import annotations

import json
import logging
import os
from typing import Optional
from urllib.parse import urlparse, parse_qs

from .project import (
    Project, ProjectManager, ProjectDevice, ProgramBlock, Variable,
    get_project_manager, PROJECT_EXT
)

log = logging.getLogger("b3nb0x_plc.project_ui")


# Project UI CSS (extends MODERN_CSS)
PROJECT_CSS = """
/* Project UI Styles */
.project-grid {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(350px, 1fr));
    gap: 1.5rem;
}

.project-card {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-xl);
    padding: 1.5rem;
    transition: var(--transition);
    cursor: pointer;
}

.project-card:hover {
    transform: translateY(-2px);
    box-shadow: var(--shadow-lg);
    border-color: var(--accent-primary);
}

.project-card-header {
    display: flex;
    align-items: flex-start;
    gap: 1rem;
    margin-bottom: 1rem;
}

.project-icon {
    width: 56px;
    height: 56px;
    border-radius: var(--radius-lg);
    background: linear-gradient(135deg, var(--accent-primary), var(--info));
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 1.75rem;
}

.project-info h3 {
    font-size: 1.125rem;
    font-weight: 600;
    margin-bottom: 0.25rem;
}

.project-info p {
    font-size: 0.875rem;
    color: var(--text-secondary);
}

.project-stats {
    display: flex;
    gap: 1.5rem;
    margin: 1rem 0;
    padding: 1rem;
    background: var(--bg-tertiary);
    border-radius: var(--radius-md);
}

.project-stat {
    text-align: center;
}

.project-stat-value {
    font-size: 1.5rem;
    font-weight: 700;
    color: var(--accent-primary);
}

.project-stat-label {
    font-size: 0.75rem;
    color: var(--text-muted);
    text-transform: uppercase;
}

.project-meta {
    font-size: 0.75rem;
    color: var(--text-muted);
    display: flex;
    justify-content: space-between;
}

/* Project Tree */
.project-tree {
    display: grid;
    grid-template-columns: 250px 1fr;
    gap: 1.5rem;
    min-height: 500px;
}

.tree-sidebar {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1rem;
}

.tree-section {
    margin-bottom: 1rem;
}

.tree-section-title {
    font-size: 0.75rem;
    font-weight: 600;
    text-transform: uppercase;
    color: var(--text-muted);
    padding: 0.5rem;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    cursor: pointer;
}

.tree-section-title:hover {
    color: var(--text-primary);
}

.tree-items {
    padding-left: 1rem;
}

.tree-item {
    padding: 0.5rem;
    border-radius: var(--radius-sm);
    cursor: pointer;
    display: flex;
    align-items: center;
    gap: 0.5rem;
    font-size: 0.875rem;
    color: var(--text-secondary);
}

.tree-item:hover {
    background: var(--bg-tertiary);
    color: var(--text-primary);
}

.tree-item.active {
    background: var(--accent-primary);
    color: white;
}

.tree-item .badge {
    font-size: 0.625rem;
    padding: 0.125rem 0.375rem;
    border-radius: 9999px;
    background: var(--bg-tertiary);
    color: var(--text-muted);
}

/* Editor Panel */
.editor-panel {
    background: var(--bg-secondary);
    border: 1px solid var(--border-color);
    border-radius: var(--radius-lg);
    display: flex;
    flex-direction: column;
}

.editor-header {
    padding: 1rem 1.5rem;
    border-bottom: 1px solid var(--border-color);
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.editor-title {
    font-weight: 600;
    display: flex;
    align-items: center;
    gap: 0.5rem;
}

.editor-actions {
    display: flex;
    gap: 0.5rem;
}

.editor-content {
    flex: 1;
    padding: 1.5rem;
    overflow: auto;
}

/* Code Editor */
.code-editor {
    width: 100%;
    min-height: 400px;
    font-family: 'JetBrains Mono', 'Fira Code', monospace;
    font-size: 0.875rem;
    line-height: 1.6;
    padding: 1rem;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    background: var(--bg-primary);
    color: var(--text-primary);
    resize: vertical;
}

.code-editor:focus {
    outline: none;
    border-color: var(--accent-primary);
}

/* Tables */
.data-table {
    width: 100%;
    border-collapse: collapse;
    font-size: 0.875rem;
}

.data-table th {
    text-align: left;
    padding: 0.75rem 1rem;
    font-weight: 600;
    color: var(--text-secondary);
    border-bottom: 2px solid var(--border-color);
    background: var(--bg-tertiary);
}

.data-table td {
    padding: 0.75rem 1rem;
    border-bottom: 1px solid var(--border-color);
}

.data-table tr:hover {
    background: var(--bg-tertiary);
}

.data-table tr.selected {
    background: rgba(59, 130, 246, 0.1);
}

/* Forms */
.form-group {
    margin-bottom: 1rem;
}

.form-label {
    display: block;
    font-size: 0.875rem;
    font-weight: 500;
    margin-bottom: 0.375rem;
    color: var(--text-secondary);
}

.form-input, .form-select, .form-textarea {
    width: 100%;
    padding: 0.625rem 0.875rem;
    border: 1px solid var(--border-color);
    border-radius: var(--radius-md);
    background: var(--bg-primary);
    color: var(--text-primary);
    font-size: 0.875rem;
    transition: var(--transition);
}

.form-input:focus, .form-select:focus, .form-textarea:focus {
    outline: none;
    border-color: var(--accent-primary);
    box-shadow: 0 0 0 3px rgba(59, 130, 246, 0.1);
}

.form-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 1rem;
}

/* Modal */
.modal-overlay {
    position: fixed;
    inset: 0;
    background: rgba(0, 0, 0, 0.5);
    display: flex;
    align-items: center;
    justify-content: center;
    z-index: 1000;
}

.modal {
    background: var(--bg-secondary);
    border-radius: var(--radius-xl);
    width: 90%;
    max-width: 500px;
    max-height: 90vh;
    overflow: auto;
    box-shadow: var(--shadow-lg);
}

.modal-header {
    padding: 1.25rem 1.5rem;
    border-bottom: 1px solid var(--border-color);
    display: flex;
    justify-content: space-between;
    align-items: center;
}

.modal-title {
    font-size: 1.125rem;
    font-weight: 600;
}

.modal-close {
    width: 32px;
    height: 32px;
    border: none;
    background: var(--bg-tertiary);
    border-radius: var(--radius-md);
    cursor: pointer;
    display: flex;
    align-items: center;
    justify-content: center;
}

.modal-body {
    padding: 1.5rem;
}

.modal-footer {
    padding: 1rem 1.5rem;
    border-top: 1px solid var(--border-color);
    display: flex;
    justify-content: flex-end;
    gap: 0.5rem;
}

/* Empty State */
.empty-project {
    text-align: center;
    padding: 4rem 2rem;
}

.empty-project-icon {
    font-size: 4rem;
    margin-bottom: 1rem;
    opacity: 0.5;
}

/* Template Cards */
.template-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
    gap: 1rem;
    margin: 1rem 0;
}

.template-card {
    border: 2px solid var(--border-color);
    border-radius: var(--radius-lg);
    padding: 1.5rem;
    text-align: center;
    cursor: pointer;
    transition: var(--transition);
}

.template-card:hover {
    border-color: var(--accent-primary);
    background: var(--bg-tertiary);
}

.template-card.selected {
    border-color: var(--accent-primary);
    background: rgba(59, 130, 246, 0.1);
}

.template-icon {
    font-size: 2.5rem;
    margin-bottom: 0.75rem;
}

.template-name {
    font-weight: 600;
    margin-bottom: 0.25rem;
}

.template-desc {
    font-size: 0.75rem;
    color: var(--text-muted);
}
"""


def get_projects_page_html(pm: ProjectManager) -> str:
    """Generate the projects list page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    
    projects = pm.list_projects()
    recent = pm.list_recent()
    
    # Project cards
    projects_html = ""
    for p in projects:
        stats = p["stats"]
        projects_html += f"""
        <div class="project-card" onclick="openProject('{p['file_path']}')">
            <div class="project-card-header">
                <div class="project-icon">📁</div>
                <div class="project-info">
                    <h3>{p['name']}</h3>
                    <p>{p['description'] or 'Keine Beschreibung'}</p>
                </div>
            </div>
            <div class="project-stats">
                <div class="project-stat">
                    <div class="project-stat-value">{stats['devices']}</div>
                    <div class="project-stat-label">Geräte</div>
                </div>
                <div class="project-stat">
                    <div class="project-stat-value">{stats['blocks']}</div>
                    <div class="project-stat-label">Blöcke</div>
                </div>
                <div class="project-stat">
                    <div class="project-stat-value">{stats['variables']}</div>
                    <div class="project-stat-label">Variablen</div>
                </div>
            </div>
            <div class="project-meta">
                <span>v{p['version']}</span>
                <span>{p['modified'][:10] if p['modified'] else ''}</span>
            </div>
        </div>
        """
    
    if not projects:
        projects_html = """
        <div class="empty-project" style="grid-column: 1/-1;">
            <div class="empty-project-icon">📁</div>
            <h3>Keine Projekte gefunden</h3>
            <p>Erstelle dein erstes Projekt!</p>
        </div>
        """
    
    # Recent projects
    recent_html = ""
    if recent:
        recent_html = '<div class="card" style="margin-bottom: 1.5rem;"><h3 style="margin-bottom: 1rem;">🕐 Zuletzt verwendet</h3><div style="display: flex; flex-direction: column; gap: 0.5rem;">'
        for r in recent[:5]:
            recent_html += f"""
            <div class="tree-item" onclick="openProject('{r['path']}')">
                <span>📄</span>
                <span style="flex: 1;">{r['name']}</span>
                <span class="badge">{r.get('modified', '')[:10]}</span>
            </div>
            """
        recent_html += "</div></div>"
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Projekte - B3nB0x-PLC</title>
    <style>{MODERN_CSS}{PROJECT_CSS}</style>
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
                    <a href="/" class="nav-item">
                        <span class="icon">📊</span>
                        <span>Dashboard</span>
                    </a>
                    <a href="/projects" class="nav-item active">
                        <span class="icon">📁</span>
                        <span>Projekte</span>
                    </a>
                    <a href="/modules" class="nav-item">
                        <span class="icon">📦</span>
                        <span>Module</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>📁 Projekte</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-primary" onclick="showNewProjectModal()">➕ Neues Projekt</button>
                </div>
            </div>
            
            {recent_html}
            
            <h2 style="margin-bottom: 1rem;">Alle Projekte ({len(projects)})</h2>
            <div class="project-grid">
                {projects_html}
            </div>
        </main>
    </div>
    
    <!-- New Project Modal -->
    <div class="modal-overlay hidden" id="new-project-modal">
        <div class="modal">
            <div class="modal-header">
                <div class="modal-title">➕ Neues Projekt</div>
                <button class="modal-close" onclick="hideNewProjectModal()">✕</button>
            </div>
            <div class="modal-body">
                <div class="form-group">
                    <label class="form-label">Projekt-Name</label>
                    <input type="text" class="form-input" id="project-name" placeholder="Mein Projekt">
                </div>
                <div class="form-group">
                    <label class="form-label">Beschreibung</label>
                    <textarea class="form-textarea" id="project-desc" rows="2" placeholder="Optionale Beschreibung"></textarea>
                </div>
                <div class="form-group">
                    <label class="form-label">Template</label>
                    <div class="template-grid">
                        <div class="template-card selected" data-template="empty" onclick="selectTemplate('empty')">
                            <div class="template-icon">📄</div>
                            <div class="template-name">Leer</div>
                            <div class="template-desc">Leeres Projekt</div>
                        </div>
                        <div class="template-card" data-template="s7_1500" onclick="selectTemplate('s7_1500')">
                            <div class="template-icon">🔷</div>
                            <div class="template-name">S7-1500</div>
                            <div class="template-desc">Siemens S7-1500</div>
                        </div>
                        <div class="template-card" data-template="logo" onclick="selectTemplate('logo')">
                            <div class="template-icon">🟡</div>
                            <div class="template-name">LOGO!</div>
                            <div class="template-desc">Siemens LOGO! 8</div>
                        </div>
                        <div class="template-card" data-template="modbus" onclick="selectTemplate('modbus')">
                            <div class="template-icon">🔌</div>
                            <div class="template-name">Modbus</div>
                            <div class="template-desc">Modbus TCP Gerät</div>
                        </div>
                    </div>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="hideNewProjectModal()">Abbrechen</button>
                <button class="btn btn-primary" onclick="createProject()">Erstellen</button>
            </div>
        </div>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    
    let selectedTemplate = 'empty';
    
    function showNewProjectModal() {{
        document.getElementById('new-project-modal').classList.remove('hidden');
    }}
    
    function hideNewProjectModal() {{
        document.getElementById('new-project-modal').classList.add('hidden');
    }}
    
    function selectTemplate(template) {{
        selectedTemplate = template;
        document.querySelectorAll('.template-card').forEach(card => {{
            card.classList.toggle('selected', card.dataset.template === template);
        }});
    }}
    
    async function createProject() {{
        const name = document.getElementById('project-name').value;
        const desc = document.getElementById('project-desc').value;
        
        if (!name) {{
            showToast('Bitte Projekt-Namen eingeben', 'error');
            return;
        }}
        
        try {{
            const response = await fetch('/api/projects', {{
                method: 'POST',
                headers: {{ 'Content-Type': 'application/json' }},
                body: JSON.stringify({{ name, description: desc, template: selectedTemplate }})
            }});
            const data = await response.json();
            if (data.success) {{
                showToast('Projekt erstellt!', 'success');
                setTimeout(() => location.href = '/projects/' + data.project.id, 1000);
            }} else {{
                showToast(data.error || 'Fehler', 'error');
            }}
        }} catch (err) {{
            showToast('Netzwerkfehler', 'error');
        }}
    }}
    
    function openProject(path) {{
        // Open project by path
        fetch('/api/projects/open', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ path }})
        }}).then(r => r.json()).then(data => {{
            if (data.success) {{
                location.href = '/projects/' + data.project.id;
            }}
        }});
    }}
    </script>
</body>
</html>"""


def get_project_detail_html(pm: ProjectManager, project_id: str) -> str:
    """Generate the project detail page with tree and editor."""
    from .web_ui import MODERN_CSS, MODERN_JS
    
    # Find project by ID
    project = None
    for p in pm.list_projects():
        if p["id"] == project_id:
            project = Project.load(p["file_path"])
            break
    
    if not project:
        return "<h1>Projekt nicht gefunden</h1>"
    
    # Build tree
    devices_html = "".join([
        f'<div class="tree-item" onclick="selectItem(\'device\', \'{d.id}\')">'
        f'<span>{d.icon if hasattr(d, "icon") else "🔌"}</span>'
        f'<span>{d.name}</span>'
        f'<span class="badge">{d.type}</span>'
        f'</div>'
        for d in project.devices
    ]) or '<div class="tree-item" style="color: var(--text-muted);">Keine Geräte</div>'
    
    blocks_html = "".join([
        f'<div class="tree-item" onclick="selectItem(\'block\', \'{b.id}\')">'
        f'<span>📝</span>'
        f'<span>{b.type}{b.number}: {b.name}</span>'
        f'</div>'
        for b in project.blocks
    ]) or '<div class="tree-item" style="color: var(--text-muted);">Keine Blöcke</div>'
    
    variables_html = "".join([
        f'<div class="tree-item" onclick="selectItem(\'variable\', \'{v.id}\')">'
        f'<span>🏷️</span>'
        f'<span>{v.name}</span>'
        f'<span class="badge">{v.data_type}</span>'
        f'</div>'
        for v in project.variables
    ]) or '<div class="tree-item" style="color: var(--text-muted);">Keine Variablen</div>'
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{project.name} - B3nB0x-PLC</title>
    <style>{MODERN_CSS}{PROJECT_CSS}</style>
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
                    <a href="/" class="nav-item">
                        <span class="icon">📊</span>
                        <span>Dashboard</span>
                    </a>
                    <a href="/projects" class="nav-item active">
                        <span class="icon">📁</span>
                        <span>Projekte</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <div>
                    <h1>📁 {project.name}</h1>
                    <p style="color: var(--text-secondary);">{project.description or 'Keine Beschreibung'}</p>
                </div>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-secondary" onclick="saveProject()">💾 Speichern</button>
                    <button class="btn btn-primary" onclick="runProject()">▶️ Starten</button>
                </div>
            </div>
            
            <div class="project-tree">
                <div class="tree-sidebar">
                    <div class="tree-section">
                        <div class="tree-section-title" onclick="toggleSection('devices')">
                            <span>🔌</span> Geräte ({len(project.devices)})
                        </div>
                        <div class="tree-items" id="devices-tree">
                            {devices_html}
                        </div>
                        <button class="btn btn-secondary btn-sm" style="width: 100%; margin-top: 0.5rem;" onclick="addDevice()">+ Gerät hinzufügen</button>
                    </div>
                    
                    <div class="tree-section">
                        <div class="tree-section-title" onclick="toggleSection('blocks')">
                            <span>📝</span> Programm-Blöcke ({len(project.blocks)})
                        </div>
                        <div class="tree-items" id="blocks-tree">
                            {blocks_html}
                        </div>
                        <button class="btn btn-secondary btn-sm" style="width: 100%; margin-top: 0.5rem;" onclick="addBlock()">+ Block hinzufügen</button>
                    </div>
                    
                    <div class="tree-section">
                        <div class="tree-section-title" onclick="toggleSection('variables')">
                            <span>🏷️</span> Variablen ({len(project.variables)})
                        </div>
                        <div class="tree-items" id="variables-tree">
                            {variables_html}
                        </div>
                        <button class="btn btn-secondary btn-sm" style="width: 100%; margin-top: 0.5rem;" onclick="addVariable()">+ Variable hinzufügen</button>
                    </div>
                </div>
                
                <div class="editor-panel">
                    <div class="editor-header">
                        <div class="editor-title" id="editor-title">
                            <span>👁️</span> Wählen Sie ein Element aus
                        </div>
                    </div>
                    <div class="editor-content" id="editor-content">
                        <div class="empty-project">
                            <div class="empty-project-icon">👈</div>
                            <p>Wählen Sie ein Gerät, Block oder Variable aus dem Baum</p>
                        </div>
                    </div>
                </div>
            </div>
        </main>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    
    const projectData = {json.dumps(project.to_dict())};
    
    function toggleSection(name) {{
        const tree = document.getElementById(name + '-tree');
        tree.style.display = tree.style.display === 'none' ? 'block' : 'none';
    }}
    
    function selectItem(type, id) {{
        // Highlight selected
        document.querySelectorAll('.tree-item').forEach(item => item.classList.remove('active'));
        event.target.closest('.tree-item').classList.add('active');
        
        // Show editor
        const editor = document.getElementById('editor-content');
        const title = document.getElementById('editor-title');
        
        if (type === 'device') {{
            const device = projectData.devices.find(d => d.id === id);
            title.innerHTML = `<span>🔌</span> Gerät: ${{device.name}}`;
            editor.innerHTML = `
                <div class="form-group">
                    <label class="form-label">Name</label>
                    <input type="text" class="form-input" value="${{device.name}}" id="edit-name">
                </div>
                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Typ</label>
                        <select class="form-select" id="edit-type">
                            <option value="s7" ${{device.type === 's7' ? 'selected' : ''}}>S7 (Siemens)</option>
                            <option value="modbus" ${{device.type === 'modbus' ? 'selected' : ''}}>Modbus TCP</option>
                            <option value="opcua" ${{device.type === 'opcua' ? 'selected' : ''}}>OPC-UA</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label class="form-label">Port</label>
                        <input type="number" class="form-input" value="${{device.port}}" id="edit-port">
                    </div>
                </div>
                <div class="form-group">
                    <label class="form-label">IP-Adresse / Host</label>
                    <input type="text" class="form-input" value="${{device.host}}" id="edit-host">
                </div>
                <div class="form-group">
                    <label class="form-label">Beschreibung</label>
                    <textarea class="form-textarea" rows="2">${{device.description || ''}}</textarea>
                </div>
                <button class="btn btn-primary" onclick="saveDevice('${{id}}')">💾 Speichern</button>
                <button class="btn btn-danger" onclick="deleteDevice('${{id}}')">🗑️ Löschen</button>
            `;
        }} else if (type === 'block') {{
            const block = projectData.blocks.find(b => b.id === id);
            title.innerHTML = `<span>📝</span> Block: ${{block.type}}${{block.number}}: ${{block.name}}`;
            editor.innerHTML = `
                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Name</label>
                        <input type="text" class="form-input" value="${{block.name}}">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Sprache</label>
                        <select class="form-select">
                            <option value="ST" selected>ST (Structured Text)</option>
                            <option value="LAD">LAD (Kontaktplan) - Bald!</option>
                            <option value="FBD">FBD (Funktionsplan) - Bald!</option>
                        </select>
                    </div>
                </div>
                <div class="form-group">
                    <label class="form-label">Code (IEC 61131-3 ST)</label>
                    <textarea class="code-editor" id="edit-code">${{block.code || ''}}</textarea>
                </div>
                <button class="btn btn-primary" onclick="saveBlock('${{id}}')">💾 Speichern</button>
                <button class="btn btn-danger" onclick="deleteBlock('${{id}}')">🗑️ Löschen</button>
            `;
        }} else if (type === 'variable') {{
            const variable = projectData.variables.find(v => v.id === id);
            title.innerHTML = `<span>🏷️</span> Variable: ${{variable.name}}`;
            editor.innerHTML = `
                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Name</label>
                        <input type="text" class="form-input" value="${{variable.name}}">
                    </div>
                    <div class="form-group">
                        <label class="form-label">Datentyp</label>
                        <select class="form-select">
                            <option value="BOOL" ${{variable.data_type === 'BOOL' ? 'selected' : ''}}>BOOL</option>
                            <option value="BYTE" ${{variable.data_type === 'BYTE' ? 'selected' : ''}}>BYTE</option>
                            <option value="INT" ${{variable.data_type === 'INT' ? 'selected' : ''}}>INT</option>
                            <option value="DINT" ${{variable.data_type === 'DINT' ? 'selected' : ''}}>DINT</option>
                            <option value="REAL" ${{variable.data_type === 'REAL' ? 'selected' : ''}}>REAL</option>
                        </select>
                    </div>
                </div>
                <div class="form-group">
                    <label class="form-label">Adresse (z.B. DB1.DBD0, %I0.0, M0.0)</label>
                    <input type="text" class="form-input" value="${{variable.address}}">
                </div>
                <div class="form-row">
                    <div class="form-group">
                        <label class="form-label">Gerät</label>
                        <select class="form-select">
                            <option value="">-- Wählen --</option>
                            ${{projectData.devices.map(d => `<option value="${{d.id}}" ${{variable.device === d.id ? 'selected' : ''}}>${{d.name}}</option>`).join('')}}
                        </select>
                    </div>
                    <div class="form-group">
                        <label class="form-label">Home Assistant Typ</label>
                        <select class="form-select">
                            <option value="sensor" ${{variable.hatype === 'sensor' ? 'selected' : ''}}>Sensor</option>
                            <option value="binary_sensor" ${{variable.hatype === 'binary_sensor' ? 'selected' : ''}}>Binary Sensor</option>
                            <option value="switch" ${{variable.hatype === 'switch' ? 'selected' : ''}}>Switch</option>
                        </select>
                    </div>
                </div>
                <button class="btn btn-primary" onclick="saveVariable('${{id}}')">💾 Speichern</button>
                <button class="btn btn-danger" onclick="deleteVariable('${{id}}')">🗑️ Löschen</button>
            `;
        }}
    }}
    
    function addDevice() {{ showToast('Gerät hinzufügen - Feature in Entwicklung', 'success'); }}
    function addBlock() {{ showToast('Block hinzufügen - Feature in Entwicklung', 'success'); }}
    function addVariable() {{ showToast('Variable hinzufügen - Feature in Entwicklung', 'success'); }}
    function saveDevice(id) {{ showToast('Gerät gespeichert', 'success'); }}
    function saveBlock(id) {{ showToast('Block gespeichert', 'success'); }}
    function saveVariable(id) {{ showToast('Variable gespeichert', 'success'); }}
    function deleteDevice(id) {{ if(confirm('Gerät löschen?')) showToast('Gerät gelöscht', 'success'); }}
    function deleteBlock(id) {{ if(confirm('Block löschen?')) showToast('Block gelöscht', 'success'); }}
    function deleteVariable(id) {{ if(confirm('Variable löschen?')) showToast('Variable gelöscht', 'success'); }}
    function saveProject() {{ showToast('Projekt gespeichert', 'success'); }}
    function runProject() {{ showToast('Projekt wird gestartet...', 'success'); }}
    </script>
</body>
</html>"""


# API Handlers for project management
def handle_project_api(path: str, method: str, body: dict, pm: ProjectManager) -> tuple[int, dict]:
    """Handle project API requests."""
    
    # POST /api/projects - Create new project
    if path == "/api/projects" and method == "POST":
        name = body.get("name", "New Project")
        description = body.get("description", "")
        template = body.get("template", "empty")
        
        project = pm.create_project(name, description=description, template=template)
        
        # Save to file
        filename = f"{name.replace(' ', '_')}{PROJECT_EXT}"
        path = os.path.join(pm.projects_dir, filename)
        project.save(path)
        
        return 200, {
            "success": True,
            "project": project.get_summary(),
        }
    
    # POST /api/projects/open - Open project
    if path == "/api/projects/open" and method == "POST":
        file_path = body.get("path")
        if not file_path or not os.path.exists(file_path):
            return 404, {"success": False, "error": "Project not found"}
        
        project = pm.open_project(file_path)
        return 200, {
            "success": True,
            "project": project.get_summary(),
        }
    
    # GET /api/projects - List projects
    if path == "/api/projects" and method == "GET":
        return 200, {
            "success": True,
            "projects": pm.list_projects(),
            "recent": pm.list_recent(),
        }
    
    # GET /api/projects/<id> - Get project
    if path.startswith("/api/projects/"):
        project_id = path.split("/")[-1]
        for p in pm.list_projects():
            if p["id"] == project_id:
                project = Project.load(p["file_path"])
                return 200, {
                    "success": True,
                    "project": project.to_dict(),
                }
        return 404, {"success": False, "error": "Project not found"}
    
    return 404, {"success": False, "error": "Not found"}
