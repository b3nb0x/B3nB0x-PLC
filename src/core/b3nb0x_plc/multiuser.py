"""Multiuser / Teamwork System - v0.8.0 Feature.

Enables multiple users to work on the same project simultaneously:
- Central B3nB0x-PLC Server
- Multiple client connections
- Project locking (who is editing what)
- Real-time collaboration
- User management
- Permission system (Read, Write, Admin)
- Chat/Comments
- Activity feed

Architecture:
- Server: Central hub managing projects and users
- Client: Connects to server, edits projects
- WebSocket: Real-time updates
"""
from __future__ import annotations

import json
import logging
import threading
import time
import uuid
from dataclasses import dataclass, field, asdict
from datetime import datetime
from typing import Optional, Any, Callable
from enum import Enum
from http.server import HTTPServer, BaseHTTPRequestHandler

log = logging.getLogger("b3nb0x_plc.multiuser")


class UserRole(Enum):
    """User permission roles."""
    VIEWER = "viewer"      # Read-only
    EDITOR = "editor"      # Can edit
    ADMIN = "admin"        # Full access, user management
    OWNER = "owner"        # Project owner


class UserStatus(Enum):
    """User online status."""
    ONLINE = "online"
    AWAY = "away"
    OFFLINE = "offline"
    BUSY = "busy"


@dataclass
class User:
    """A user in the system."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    username: str = ""
    email: str = ""
    full_name: str = ""
    role: UserRole = UserRole.VIEWER
    status: UserStatus = UserStatus.OFFLINE
    avatar: str = "👤"
    # Session
    session_token: str = ""
    last_seen: float = 0
    connected_at: float = 0
    # Current activity
    current_project: Optional[str] = None
    current_file: Optional[str] = None
    cursor_position: Optional[dict] = None
    
    def to_dict(self) -> dict:
        return {
            **asdict(self),
            "role": self.role.value,
            "status": self.status.value,
        }


@dataclass
class ProjectLock:
    """Lock on a project or file."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    project_id: str = ""
    file_path: Optional[str] = None  # None = whole project locked
    user_id: str = ""
    username: str = ""
    locked_at: float = 0
    expires_at: float = 0  # Auto-release after timeout
    lock_type: str = "edit"  # edit, view
    
    def is_expired(self) -> bool:
        return time.time() > self.expires_at
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ChatMessage:
    """A chat message."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    project_id: str = ""
    user_id: str = ""
    username: str = ""
    message: str = ""
    timestamp: float = 0
    # For code comments
    file_path: Optional[str] = None
    line_number: Optional[int] = None
    
    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class ActivityEvent:
    """An activity event for the feed."""
    id: str = field(default_factory=lambda: str(uuid.uuid4())[:8])
    project_id: str = ""
    user_id: str = ""
    username: str = ""
    action: str = ""  # created, modified, deleted, commented, etc.
    target: str = ""  # file or object
    details: dict = field(default_factory=dict)
    timestamp: float = 0
    
    def to_dict(self) -> dict:
        return asdict(self)


class MultiuserServer:
    """Central server for multiuser collaboration.
    
    Manages:
    - User sessions
    - Project locks
    - Real-time updates
    - Chat/Comments
    - Activity feed
    """
    
    def __init__(self, host: str = "0.0.0.0", port: int = 8091):
        self.host = host
        self.port = port
        self.users: dict[str, User] = {}  # user_id -> User
        self.sessions: dict[str, str] = {}  # token -> user_id
        self.locks: dict[str, ProjectLock] = {}  # lock_id -> Lock
        self.projects: dict[str, dict] = {}  # project_id -> project info
        self.chat: dict[str, list[ChatMessage]] = {}  # project_id -> messages
        self.activities: dict[str, list[ActivityEvent]] = {}  # project_id -> events
        self._lock = threading.Lock()
        self._running = False
        self._server: Optional[HTTPServer] = None
        
        # Callbacks for real-time updates
        self._subscribers: dict[str, list[Callable]] = {}  # project_id -> callbacks
    
    def start(self):
        """Start the multiuser server."""
        server = self
        
        class MultiuserHandler(BaseHTTPRequestHandler):
            def log_message(self, format, *args):
                log.debug("Multiuser: %s", format % args)
            
            def _send_json(self, data, status=200):
                body = json.dumps(data, default=str).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("Access-Control-Allow-Origin", "*")
                self.end_headers()
                self.wfile.write(body)
            
            def do_GET(self):
                if self.path == "/api/multiuser/status":
                    self._send_json(server.get_status())
                elif self.path == "/api/multiuser/users":
                    self._send_json({"users": [u.to_dict() for u in server.users.values()]})
                elif self.path.startswith("/api/multiuser/projects/"):
                    pid = self.path.split("/")[-1]
                    self._send_json(server.get_project_info(pid))
                elif self.path.startswith("/api/multiuser/chat/"):
                    pid = self.path.split("/")[-1]
                    self._send_json({"messages": [m.to_dict() for m in server.get_chat(pid)]})
                elif self.path.startswith("/api/multiuser/activity/"):
                    pid = self.path.split("/")[-1]
                    self._send_json({"activities": [a.to_dict() for a in server.get_activities(pid)]})
                else:
                    self._send_json({"error": "Not found"}, 404)
            
            def do_POST(self):
                length = int(self.headers.get("Content-Length", 0))
                body = json.loads(self.rfile.read(length) or b"{}")
                
                if self.path == "/api/multiuser/login":
                    token = server.login(body.get("username"), body.get("password", ""))
                    self._send_json({"success": bool(token), "token": token})
                elif self.path == "/api/multiuser/logout":
                    server.logout(body.get("token"))
                    self._send_json({"success": True})
                elif self.path == "/api/multiuser/lock":
                    lock = server.acquire_lock(
                        body.get("project_id"),
                        body.get("user_id"),
                        body.get("file_path"),
                    )
                    self._send_json({"success": bool(lock), "lock": lock.to_dict() if lock else None})
                elif self.path == "/api/multiuser/unlock":
                    server.release_lock(body.get("lock_id"), body.get("user_id"))
                    self._send_json({"success": True})
                elif self.path == "/api/multiuser/chat":
                    msg = server.post_message(
                        body.get("project_id"),
                        body.get("user_id"),
                        body.get("message"),
                        body.get("file_path"),
                        body.get("line_number"),
                    )
                    self._send_json({"success": True, "message": msg.to_dict()})
                elif self.path == "/api/multiuser/activity":
                    event = server.log_activity(
                        body.get("project_id"),
                        body.get("user_id"),
                        body.get("action"),
                        body.get("target"),
                        body.get("details", {}),
                    )
                    self._send_json({"success": True, "event": event.to_dict()})
                else:
                    self._send_json({"error": "Not found"}, 404)
        
        self._server = HTTPServer((self.host, self.port), MultiuserHandler)
        self._running = True
        
        thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        thread.start()
        
        log.info("Multiuser server started on %s:%d", self.host, self.port)
        print(f"\n👥 Multiuser Server: http://{self.host}:{self.port}")
        print(f"   Status: http://{self.host}:{self.port}/api/multiuser/status")
    
    def stop(self):
        """Stop the server."""
        self._running = False
        if self._server:
            self._server.shutdown()
    
    def login(self, username: str, password: str = "") -> Optional[str]:
        """User login."""
        with self._lock:
            # Check if user exists
            user = None
            for u in self.users.values():
                if u.username == username:
                    user = u
                    break
            
            # Create user if not exists (simplified - no password check for demo)
            if not user:
                user = User(
                    username=username,
                    full_name=username,
                    role=UserRole.EDITOR,
                )
                self.users[user.id] = user
            
            # Create session
            token = str(uuid.uuid4())
            user.session_token = token
            user.status = UserStatus.ONLINE
            user.connected_at = time.time()
            user.last_seen = time.time()
            self.sessions[token] = user.id
            
            log.info("User logged in: %s", username)
            return token
    
    def logout(self, token: str):
        """User logout."""
        with self._lock:
            user_id = self.sessions.pop(token, None)
            if user_id and user_id in self.users:
                self.users[user_id].status = UserStatus.OFFLINE
                # Release all locks
                for lock in list(self.locks.values()):
                    if lock.user_id == user_id:
                        del self.locks[lock.id]
    
    def acquire_lock(self, project_id: str, user_id: str, 
                     file_path: str = None, timeout: int = 300) -> Optional[ProjectLock]:
        """Acquire a lock on a project or file."""
        with self._lock:
            user = self.users.get(user_id)
            if not user:
                return None
            
            # Check existing locks
            for lock in self.locks.values():
                if lock.project_id == project_id and lock.file_path == file_path:
                    if not lock.is_expired():
                        return None  # Already locked
                    else:
                        del self.locks[lock.id]  # Remove expired
            
            # Create lock
            lock = ProjectLock(
                project_id=project_id,
                file_path=file_path,
                user_id=user_id,
                username=user.username,
                locked_at=time.time(),
                expires_at=time.time() + timeout,
            )
            self.locks[lock.id] = lock
            
            log.info("Lock acquired: %s on %s", user.username, file_path or project_id)
            return lock
    
    def release_lock(self, lock_id: str, user_id: str):
        """Release a lock."""
        with self._lock:
            lock = self.locks.get(lock_id)
            if lock and lock.user_id == user_id:
                del self.locks[lock_id]
                log.info("Lock released: %s", lock_id)
    
    def check_lock(self, project_id: str, file_path: str = None) -> Optional[ProjectLock]:
        """Check if a resource is locked."""
        with self._lock:
            for lock in self.locks.values():
                if lock.project_id == project_id and lock.file_path == file_path:
                    if not lock.is_expired():
                        return lock
            return None
    
    def post_message(self, project_id: str, user_id: str, message: str,
                     file_path: str = None, line_number: int = None) -> ChatMessage:
        """Post a chat message or code comment."""
        with self._lock:
            user = self.users.get(user_id)
            msg = ChatMessage(
                project_id=project_id,
                user_id=user_id,
                username=user.username if user else "Unknown",
                message=message,
                timestamp=time.time(),
                file_path=file_path,
                line_number=line_number,
            )
            
            if project_id not in self.chat:
                self.chat[project_id] = []
            self.chat[project_id].append(msg)
            
            # Keep last 100 messages
            if len(self.chat[project_id]) > 100:
                self.chat[project_id] = self.chat[project_id][-100:]
            
            return msg
    
    def get_chat(self, project_id: str, limit: int = 50) -> list[ChatMessage]:
        """Get chat messages."""
        with self._lock:
            msgs = self.chat.get(project_id, [])
            return msgs[-limit:]
    
    def log_activity(self, project_id: str, user_id: str, action: str,
                     target: str, details: dict = None) -> ActivityEvent:
        """Log an activity."""
        with self._lock:
            user = self.users.get(user_id)
            event = ActivityEvent(
                project_id=project_id,
                user_id=user_id,
                username=user.username if user else "Unknown",
                action=action,
                target=target,
                details=details or {},
                timestamp=time.time(),
            )
            
            if project_id not in self.activities:
                self.activities[project_id] = []
            self.activities[project_id].append(event)
            
            # Keep last 200 events
            if len(self.activities[project_id]) > 200:
                self.activities[project_id] = self.activities[project_id][-200:]
            
            return event
    
    def get_activities(self, project_id: str, limit: int = 50) -> list[ActivityEvent]:
        """Get activity feed."""
        with self._lock:
            events = self.activities.get(project_id, [])
            return events[-limit:]
    
    def get_status(self) -> dict:
        """Get server status."""
        with self._lock:
            online = sum(1 for u in self.users.values() if u.status == UserStatus.ONLINE)
            return {
                "running": self._running,
                "users_total": len(self.users),
                "users_online": online,
                "active_locks": len(self.locks),
                "projects": len(self.projects),
            }
    
    def get_project_info(self, project_id: str) -> dict:
        """Get project info with active users and locks."""
        with self._lock:
            active_users = [
                u.to_dict() for u in self.users.values()
                if u.current_project == project_id and u.status == UserStatus.ONLINE
            ]
            project_locks = [
                l.to_dict() for l in self.locks.values()
                if l.project_id == project_id and not l.is_expired()
            ]
            
            return {
                "project_id": project_id,
                "active_users": active_users,
                "locks": project_locks,
            }
    
    def update_user_activity(self, user_id: str, project_id: str = None,
                             file_path: str = None, cursor: dict = None):
        """Update user's current activity."""
        with self._lock:
            if user_id in self.users:
                user = self.users[user_id]
                user.last_seen = time.time()
                user.current_project = project_id
                user.current_file = file_path
                user.cursor_position = cursor


# Global server instance
_server: Optional[MultiuserServer] = None


def get_multiuser_server() -> MultiuserServer:
    """Get or create the global multiuser server."""
    global _server
    if _server is None:
        _server = MultiuserServer()
    return _server


# ============================================================================
# Multiuser Web UI
# ============================================================================

def get_multiuser_html() -> str:
    """Generate the multiuser/collaboration page."""
    from .web_ui import MODERN_CSS, MODERN_JS
    server = get_multiuser_server()
    status = server.get_status()
    users = [u.to_dict() for u in server.users.values()]
    
    users_html = ""
    for u in users:
        status_color = "#22c55e" if u["status"] == "online" else "#64748b"
        role_badge = {
            "owner": "👑",
            "admin": "🛡️",
            "editor": "✏️",
            "viewer": "👁️",
        }.get(u["role"], "👤")
        
        users_html += f"""
        <div class="card" style="display: flex; align-items: center; gap: 1rem; padding: 1rem;">
            <div style="position: relative;">
                <div style="font-size: 2rem;">{u['avatar']}</div>
                <div style="position: absolute; bottom: 0; right: 0; width: 12px; height: 12px; 
                            background: {status_color}; border-radius: 50%; border: 2px solid var(--bg-secondary);"></div>
            </div>
            <div style="flex: 1;">
                <div style="font-weight: 600;">{u['full_name'] or u['username']}</div>
                <div style="font-size: 0.875rem; color: var(--text-muted);">@{u['username']}</div>
            </div>
            <div style="text-align: right;">
                <div>{role_badge} {u['role']}</div>
                <div style="font-size: 0.75rem; color: var(--text-muted);">
                    {u.get('current_project', 'Kein Projekt')}
                </div>
            </div>
        </div>
        """
    
    if not users_html:
        users_html = '<p style="color: var(--text-muted);">Keine Benutzer online</p>'
    
    return f"""<!DOCTYPE html>
<html lang="de">
<head>
    <meta charset="UTF-8">
    <title>Multiuser - B3nB0x-PLC</title>
    <style>{MODERN_CSS}
    .collab-grid {{
        display: grid;
        grid-template-columns: 300px 1fr 350px;
        gap: 1.5rem;
        height: calc(100vh - 200px);
    }}
    .user-list {{ overflow-y: auto; }}
    .chat-box {{
        display: flex;
        flex-direction: column;
        background: var(--bg-secondary);
        border: 1px solid var(--border-color);
        border-radius: var(--radius-lg);
    }}
    .chat-messages {{
        flex: 1;
        overflow-y: auto;
        padding: 1rem;
    }}
    .chat-input {{
        display: flex;
        gap: 0.5rem;
        padding: 1rem;
        border-top: 1px solid var(--border-color);
    }}
    .chat-msg {{
        margin-bottom: 1rem;
        padding: 0.75rem;
        background: var(--bg-tertiary);
        border-radius: var(--radius-md);
    }}
    .chat-msg-header {{
        display: flex;
        justify-content: space-between;
        margin-bottom: 0.25rem;
        font-size: 0.75rem;
    }}
    .activity-item {{
        padding: 0.75rem;
        border-left: 3px solid var(--accent-primary);
        background: var(--bg-tertiary);
        margin-bottom: 0.5rem;
        border-radius: 0 var(--radius-md) var(--radius-md) 0;
    }}
    </style>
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
                    <a href="/multiuser" class="nav-item active">
                        <span class="icon">👥</span>
                        <span>Multiuser</span>
                    </a>
                </div>
            </nav>
        </aside>
        
        <main class="main-content">
            <div class="header">
                <h1>👥 Teamwork & Zusammenarbeit</h1>
                <div class="header-actions">
                    <button class="theme-toggle" id="theme-toggle">🌙</button>
                    <button class="btn btn-primary" onclick="startServer()">🚀 Server starten</button>
                </div>
            </div>
            
            <!-- Stats -->
            <div class="stats-grid" style="margin-bottom: 1.5rem;">
                <div class="stat-card">
                    <div class="stat-icon">👥</div>
                    <div class="stat-value">{status['users_online']}/{status['users_total']}</div>
                    <div class="stat-label">Benutzer Online</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">🔒</div>
                    <div class="stat-value">{status['active_locks']}</div>
                    <div class="stat-label">Aktive Sperren</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">📁</div>
                    <div class="stat-value">{status['projects']}</div>
                    <div class="stat-label">Projekte</div>
                </div>
                <div class="stat-card">
                    <div class="stat-icon">🟢</div>
                    <div class="stat-value">{'Aktiv' if status['running'] else 'Inaktiv'}</div>
                    <div class="stat-label">Server Status</div>
                </div>
            </div>
            
            <div class="collab-grid">
                <!-- Users -->
                <div class="card user-list">
                    <h3 style="margin-bottom: 1rem;">👤 Team-Mitglieder</h3>
                    {users_html}
                </div>
                
                <!-- Activity Feed -->
                <div class="card" style="overflow-y: auto;">
                    <h3 style="margin-bottom: 1rem;">📊 Aktivitäten</h3>
                    <div id="activity-feed">
                        <div class="activity-item">
                            <strong>System</strong> gestartet
                            <div style="font-size: 0.75rem; color: var(--text-muted);">Gerade eben</div>
                        </div>
                    </div>
                </div>
                
                <!-- Chat -->
                <div class="chat-box">
                    <div style="padding: 1rem; border-bottom: 1px solid var(--border-color);">
                        <h3>💬 Team Chat</h3>
                    </div>
                    <div class="chat-messages" id="chat-messages">
                        <div class="chat-msg">
                            <div class="chat-msg-header">
                                <strong>System</strong>
                                <span>Jetzt</span>
                            </div>
                            <div>Willkommen im Team Chat!</div>
                        </div>
                    </div>
                    <div class="chat-input">
                        <input type="text" class="form-input" placeholder="Nachricht..." id="chat-input">
                        <button class="btn btn-primary" onclick="sendMessage()">📤</button>
                    </div>
                </div>
            </div>
        </main>
    </div>
    
    <div id="toast-container" class="toast-container"></div>
    
    <script>
    {MODERN_JS}
    async function startServer() {{
        await fetch('/api/multiuser/start', {{ method: 'POST' }});
        showToast('Multiuser Server gestartet!', 'success');
        setTimeout(() => location.reload(), 1000);
    }}
    async function sendMessage() {{
        const input = document.getElementById('chat-input');
        const msg = input.value;
        if (!msg) return;
        
        await fetch('/api/multiuser/chat', {{
            method: 'POST',
            headers: {{ 'Content-Type': 'application/json' }},
            body: JSON.stringify({{ message: msg, project_id: 'default', user_id: 'me' }})
        }});
        
        input.value = '';
        showToast('Nachricht gesendet', 'success');
    }}
    
    // Enter to send
    document.getElementById('chat-input')?.addEventListener('keypress', (e) => {{
        if (e.key === 'Enter') sendMessage();
    }});
    </script>
</body>
</html>"""


def handle_multiuser_api(path: str, method: str, body: dict) -> tuple[int, dict]:
    """Handle multiuser API requests."""
    server = get_multiuser_server()
    
    if path == "/api/multiuser/status" and method == "GET":
        return 200, {"success": True, **server.get_status()}
    
    if path == "/api/multiuser/start" and method == "POST":
        if not server._running:
            server.start()
        return 200, {"success": True}
    
    if path == "/api/multiuser/users" and method == "GET":
        return 200, {
            "success": True,
            "users": [u.to_dict() for u in server.users.values()],
        }
    
    if path == "/api/multiuser/login" and method == "POST":
        token = server.login(body.get("username", ""), body.get("password", ""))
        return 200, {"success": bool(token), "token": token}
    
    if path == "/api/multiuser/chat" and method == "POST":
        msg = server.post_message(
            body.get("project_id", "default"),
            body.get("user_id", "anon"),
            body.get("message", ""),
        )
        return 200, {"success": True, "message": msg.to_dict()}
    
    return 404, {"success": False, "error": "Not found"}
