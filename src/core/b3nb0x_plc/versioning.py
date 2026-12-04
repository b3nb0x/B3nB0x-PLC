"""Version Control System - v0.8.0 Feature.

Git integration for PLC projects:
- Initialize Git repository for projects
- Commit, push, pull
- View history and diffs
- Branching for experiments
- Tags for releases
- Blame (who changed what)

Uses GitPython or subprocess to git.
"""
from __future__ import annotations

import json
import logging
import os
import subprocess
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Any
from pathlib import Path
from enum import Enum

log = logging.getLogger("b3nb0x_plc.versioning")


class GitStatus(Enum):
    NOT_INITIALIZED = "not_initialized"
    CLEAN = "clean"
    MODIFIED = "modified"
    UNTRACKED = "untracked"
    CONFLICT = "conflict"
    AHEAD = "ahead"
    BEHIND = "behind"
    DIVERGED = "diverged"


@dataclass
class GitCommit:
    """A Git commit."""
    hash: str
    short_hash: str
    author: str
    email: str
    message: str
    timestamp: str
    files_changed: int = 0
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class GitBranch:
    """A Git branch."""
    name: str
    is_current: bool = False
    last_commit: str = ""
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class GitDiff:
    """A diff between commits or working tree."""
    file: str
    additions: int = 0
    deletions: int = 0
    changes: list[str] = field(default_factory=list)  # Changed lines
    
    def to_dict(self) -> dict:
        return asdict(self)


class GitManager:
    """Git integration for B3nB0x-PLC projects.
    
    Features:
    - Initialize repository
    - Stage, commit, push, pull
    - Branch management
    - History viewing
    - Diff visualization
    """
    
    def __init__(self, project_path: str):
        self.project_path = os.path.abspath(project_path)
        self.git_dir = os.path.join(self.project_path, ".git")
        
        # Ensure git is available
        self._git_available = self._check_git()
    
    def _check_git(self) -> bool:
        """Check if git is available."""
        try:
            result = subprocess.run(
                ["git", "--version"],
                capture_output=True,
                text=True
            )
            return result.returncode == 0
        except FileNotFoundError:
            return False
    
    def _run_git(self, *args, cwd: str = None) -> tuple[int, str, str]:
        """Run a git command."""
        if not self._git_available:
            return 1, "", "Git not installed"
        
        cmd = ["git"] + list(args)
        result = subprocess.run(
            cmd,
            cwd=cwd or self.project_path,
            capture_output=True,
            text=True
        )
        return result.returncode, result.stdout, result.stderr
    
    def is_initialized(self) -> bool:
        """Check if project is a git repository."""
        return os.path.exists(self.git_dir)
    
    def init(self, initial_commit: bool = True) -> bool:
        """Initialize git repository."""
        if self.is_initialized():
            return True
        
        # Create .gitignore
        gitignore = """# B3nB0x-PLC
*.pyc
__pycache__/
*.log
.idea/
.vscode/
*.swp
.DS_Store

# Build artifacts
dist/
build/
*.egg-info/
"""
        with open(os.path.join(self.project_path, ".gitignore"), "w") as fh:
            fh.write(gitignore)
        
        code, out, err = self._run_git("init")
        if code != 0:
            log.error("Git init failed: %s", err)
            return False
        
        if initial_commit:
            self.commit("Initial commit", "B3nB0x-PLC")
        
        return True
    
    def status(self) -> dict:
        """Get repository status."""
        if not self.is_initialized():
            return {"status": "not_initialized"}
        
        code, out, err = self._run_git("status", "--porcelain")
        
        modified = []
        untracked = []
        added = []
        
        for line in out.strip().split("\n"):
            if not line:
                continue
            status = line[:2]
            file = line[3:]
            
            if "M" in status:
                modified.append(file)
            elif "?" in status:
                untracked.append(file)
            elif "A" in status:
                added.append(file)
        
        # Get branch info
        code, branch_out, _ = self._run_git("branch", "--show-current")
        branch = branch_out.strip() or "main"
        
        # Check ahead/behind
        ahead_behind = "clean"
        code, ab_out, _ = self._run_git("status", "-sb")
        if "ahead" in ab_out:
            ahead_behind = "ahead"
        elif "behind" in ab_out:
            ahead_behind = "behind"
        elif "ahead" in ab_out and "behind" in ab_out:
            ahead_behind = "diverged"
        
        return {
            "status": "clean" if not (modified or untracked) else "modified",
            "branch": branch,
            "modified": modified,
            "untracked": untracked,
            "added": added,
            "ahead_behind": ahead_behind,
        }
    
    def add(self, files: list[str] = None) -> bool:
        """Stage files."""
        if files is None:
            files = ["."]
        
        code, out, err = self._run_git("add", *files)
        return code == 0
    
    def commit(self, message: str, author: str = None) -> Optional[str]:
        """Create a commit."""
        # Configure author if provided
        if author:
            self._run_git("config", "user.name", author)
        
        self.add()
        
        code, out, err = self._run_git("commit", "-m", message)
        if code != 0:
            log.error("Commit failed: %s", err)
            return None
        
        # Get commit hash
        code, hash_out, _ = self._run_git("rev-parse", "HEAD")
        return hash_out.strip()
    
    def log(self, max_count: int = 20) -> list[GitCommit]:
        """Get commit history."""
        if not self.is_initialized():
            return []
        
        code, out, err = self._run_git(
            "log",
            f"--max-count={max_count}",
            "--pretty=format:%H|%h|%an|%ae|%ai|%s",
            "--stat"
        )
        
        commits = []
        current = None
        
        for line in out.split("\n"):
            if "|" in line and not line.startswith(" "):
                # New commit line
                if current:
                    commits.append(current)
                parts = line.split("|")
                if len(parts) >= 6:
                    current = GitCommit(
                        hash=parts[0],
                        short_hash=parts[1],
                        author=parts[2],
                        email=parts[3],
                        timestamp=parts[4],
                        message="|".join(parts[5:]),
                    )
            elif line.strip() and current:
                # File change line
                parts = line.strip().split("|")
                if len(parts) >= 2:
                    current.files_changed += 1
        
        if current:
            commits.append(current)
        
        return commits
    
    def diff(self, file: str = None, commit1: str = None, commit2: str = None) -> list[GitDiff]:
        """Get diff."""
        args = ["diff", "--stat"]
        if commit1 and commit2:
            args.append(f"{commit1}..{commit2}")
        elif file:
            args.append("--", file)
        
        code, out, err = self._run_git(*args)
        
        diffs = []
        for line in out.split("\n"):
            if "|" in line:
                parts = line.split("|")
                file_name = parts[0].strip()
                stats = parts[1].strip() if len(parts) > 1 else ""
                
                # Parse additions/deletions
                add_del = stats.split(" ")[0] if stats else "0"
                
                diffs.append(GitDiff(
                    file=file_name,
                    changes=[stats],
                ))
        
        return diffs
    
    def branches(self) -> list[GitBranch]:
        """List branches."""
        code, out, err = self._run_git("branch", "-v")
        
        branches = []
        current = ""
        code, cur_out, _ = self._run_git("branch", "--show-current")
        current = cur_out.strip()
        
        for line in out.strip().split("\n"):
            if not line:
                continue
            is_current = line.startswith("*")
            parts = line.lstrip("* ").split()
            if parts:
                branches.append(GitBranch(
                    name=parts[0],
                    is_current=is_current,
                    last_commit=parts[1] if len(parts) > 1 else "",
                ))
        
        return branches
    
    def create_branch(self, name: str) -> bool:
        """Create a new branch."""
        code, out, err = self._run_git("branch", name)
        return code == 0
    
    def checkout(self, branch: str) -> bool:
        """Checkout a branch."""
        code, out, err = self._run_git("checkout", branch)
        return code == 0
    
    def merge(self, branch: str) -> tuple[bool, str]:
        """Merge a branch."""
        code, out, err = self._run_git("merge", branch)
        return code == 0, err or out
    
    def push(self, remote: str = "origin", branch: str = None) -> tuple[bool, str]:
        """Push to remote."""
        args = ["push", remote]
        if branch:
            args.append(branch)
        else:
            code, cur_out, _ = self._run_git("branch", "--show-current")
            args.append(cur_out.strip())
        
        code, out, err = self._run_git(*args)
        return code == 0, err or out
    
    def pull(self, remote: str = "origin", branch: str = None) -> tuple[bool, str]:
        """Pull from remote."""
        args = ["pull", remote]
        if branch:
            args.append(branch)
        
        code, out, err = self._run_git(*args)
        return code == 0, err or out
    
    def add_remote(self, name: str, url: str) -> bool:
        """Add a remote."""
        code, out, err = self._run_git("remote", "add", name, url)
        return code == 0
    
    def tag(self, name: str, message: str = None) -> bool:
        """Create a tag."""
        args = ["tag"]
        if message:
            args.extend(["-a", name, "-m", message])
        else:
            args.append(name)
        
        code, out, err = self._run_git(*args)
        return code == 0


# Global version manager cache
_managers: dict[str, GitManager] = {}


def get_git_manager(project_path: str) -> GitManager:
    """Get or create a Git manager for a project."""
    abs_path = os.path.abspath(project_path)
    if abs_path not in _managers:
        _managers[abs_path] = GitManager(abs_path)
    return _managers[abs_path]


# ============================================================================
# Version Control Web UI
# ============================================================================

def get_versioning_html(project_path: str = None) -> str:
    """Generate the version control page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    
    if project_path:
        gm = get_git_manager(project_path)
        initialized = gm.is_initialized()
        status = gm.status() if initialized else {}
        commits = gm.log(10) if initialized else []
        branches = gm.branches() if initialized else []
    else:
        initialized = False
        status = {}
        commits = []
        branches = []
    
    # Commits HTML
    commits_html = ""
    for c in commits:
        commits_html += f"""
        <div class="card" style="margin-bottom: 0.75rem; padding: 1rem;">
            <div style="display: flex; justify-content: space-between; align-items: center;">
                <div>
                    <code style="background: var(--bg-tertiary); padding: 0.25rem 0.5rem; border-radius: 4px;">{c.short_hash}</code>
                    <strong style="margin-left: 0.5rem;">{c.message}</strong>
                </div>
                <span style="font-size: 0.75rem; color: var(--text-muted);">{c.timestamp[:10]}</span>
            </div>
            <div style="font-size: 0.75rem; color: var(--text-muted); margin-top: 0.5rem;">
                👤 {c.author} | 📁 {c.files_changed} Dateien
            </div>
        </div>
        """
    
    if not commits_html:
        commits_html = '<p style="color: var(--text-muted);">Keine Commits</p>'
    
    # Branches HTML
    branches_html = ""
    for b in branches:
        active = "🟢" if b.is_current else "⚪"
        branches_html += f"""
        <div style="display: flex; align-items: center; gap: 0.5rem; padding: 0.5rem; 
                    background: {"var(--accent-primary)" if b.is_current else "var(--bg-tertiary)"};
                    border-radius: var(--radius-md); margin-bottom: 0.375rem;">
            <span>{active}</span>
            <span style="font-weight: 500;">{b.name}</span>
            <code style="font-size: 0.75rem; color: var(--text-muted);">{b.last_commit[:8]}</code>
        </div>
        """
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <title>Versionierung - B3nB0x-PLC</title>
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
                    <div class="nav-section-title">Entwicklung</div>
                    <a href="/libraries" class="nav-item">
                        <span class="icon">📚</span>
                        <span>Bibliotheken</span>
                    </a>
                    <a href="/versioning" class="nav-item active">
                        <span class="icon">🔀</span>
                        <span>Versionierung</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>🔀 Versionskontrolle (Git)</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    {f'<span class="badge-modified">Branch: {status.get("branch", "main")}</span>' if initialized else ''}
                </div>
            </div>
            
            {"" if initialized else '''
            <div class="card" style="text-align: center; padding: 3rem;">
                <div style="font-size: 3rem; margin-bottom: 1rem;">📦</div>
                <h2>Kein Git Repository</h2>
                <p style="color: var(--text-muted); margin-bottom: 1.5rem;">
                    Initialisiere Git für dieses Projekt um Versionskontrolle zu nutzen.
                </p>
                <button class="btn btn-primary" onclick="initGit()">🚀 Git initialisieren</button>
            </div>
            '''}
            
            {f'''
            <div style="display: grid; grid-template-columns: 250px 1fr; gap: 1.5rem;">
                <!-- Sidebar -->
                <div>
                    <div class="card" style="margin-bottom: 1rem;">
                        <h3 style="margin-bottom: 1rem;">🌿 Branches</h3>
                        {branches_html}
                        <button class="btn btn-secondary btn-sm" style="width: 100%; margin-top: 0.5rem;" onclick="newBranch()">➕ Neuer Branch</button>
                    </div>
                    
                    <div class="card">
                        <h3 style="margin-bottom: 1rem;">⚡ Aktionen</h3>
                        <div style="display: flex; flex-direction: column; gap: 0.5rem;">
                            <button class="btn btn-success btn-sm" onclick="commit()">💾 Commit</button>
                            <button class="btn btn-primary btn-sm" onclick="push()">⬆️ Push</button>
                            <button class="btn btn-secondary btn-sm" onclick="pull()">⬇️ Pull</button>
                            <button class="btn btn-secondary btn-sm" onclick="addRemote()">🔗 Remote hinzufügen</button>
                        </div>
                    </div>
                </div>
                
                <!-- Main -->
                <div>
                    <div class="card" style="margin-bottom: 1rem;">
                        <h3 style="margin-bottom: 1rem;">📊 Status</h3>
                        <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 1rem;">
                            <div style="text-align: center;">
                                <div style="font-size: 1.5rem; font-weight: 700; color: var(--accent-primary);">{len(status.get("modified", []))}</div>
                                <div style="font-size: 0.75rem; color: var(--text-muted);">Geändert</div>
                            </div>
                            <div style="text-align: center;">
                                <div style="font-size: 1.5rem; font-weight: 700; color: var(--success);">{len(status.get("added", []))}</div>
                                <div style="font-size: 0.75rem; color: var(--text-muted);">Hinzugefügt</div>
                            </div>
                            <div style="text-align: center;">
                                <div style="font-size: 1.5rem; font-weight: 700; color: var(--warning);">{len(status.get("untracked", []))}</div>
                                <div style="font-size: 0.75rem; color: var(--text-muted);">Untracked</div>
                            </div>
                            <div style="text-align: center;">
                                <div style="font-size: 1.5rem; font-weight: 700;">{status.get("ahead_behind", "clean")}</div>
                                <div style="font-size: 0.75rem; color: var(--text-muted);">Sync</div>
                            </div>
                        </div>
                    </div>
                    
                    <div class="card">
                        <h3 style="margin-bottom: 1rem;">📜 Historie</h3>
                        {commits_html}
                    </div>
                </div>
            </div>
            ''' if initialized else ''}
        </main>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    async function initGit() {{
        await fetch('/api/git/init', {{ method: 'POST' }});
        location.reload();
    }}
    async function commit() {{
        const msg = prompt('Commit-Nachricht:', 'Update');
        if (!msg) return;
        await fetch('/api/git/commit', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ message: msg }})
        }});
        showToast('Committed!', 'success');
        location.reload();
    }}
    async function push() {{ await fetch('/api/git/push', {{ method: 'POST' }}); showToast('Push!', 'success'); }}
    async function pull() {{ await fetch('/api/git/pull', {{ method: 'POST' }}); showToast('Pull!', 'success'); location.reload(); }}
    function newBranch() {{ const name = prompt('Branch-Name:'); if(name) showToast('Branch: ' + name, 'success'); }}
    function addRemote() {{ showToast('Remote hinzufügen - Feature in Entwicklung', 'success'); }}
    </script>
</body>
</html>"""


def handle_git_api(path: str, method: str, body: dict, project_path: str = None) -> tuple[int, dict]:
    """Handle Git API requests."""
    if not project_path:
        return 400, {"success": False, "error": "No project path"}
    
    gm = get_git_manager(project_path)
    
    if path == "/api/git/init" and method == "POST":
        success = gm.init()
        return 200 if success else 500, {"success": success}
    
    if path == "/api/git/status" and method == "GET":
        return 200, {"success": True, **gm.status()}
    
    if path == "/api/git/log" and method == "GET":
        commits = gm.log(50)
        return 200, {"success": True, "commits": [c.to_dict() for c in commits]}
    
    if path == "/api/git/commit" and method == "POST":
        msg = body.get("message", "Update")
        hash = gm.commit(msg)
        return 200 if hash else 500, {"success": bool(hash), "hash": hash}
    
    if path == "/api/git/push" and method == "POST":
        success, msg = gm.push()
        return 200 if success else 500, {"success": success, "message": msg}
    
    if path == "/api/git/pull" and method == "POST":
        success, msg = gm.pull()
        return 200 if success else 500, {"success": success, "message": msg}
    
    if path == "/api/git/branches" and method == "GET":
        branches = gm.branches()
        return 200, {"success": True, "branches": [b.to_dict() for b in branches]}
    
    return 404, {"success": False, "error": "Not found"}
