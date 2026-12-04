"""Tests for v0.8.0 features: Libraries, Versioning, Multiuser."""
import os
import tempfile
import unittest


class TestLibrary(unittest.TestCase):
    """Test Library System."""
    
    def test_import(self):
        from b3nb0x_plc.library import (
            LibraryManager, Library, LibraryItem,
            LibraryType, LibraryCategory,
            get_library_manager, handle_library_api
        )
        self.assertIsNotNone(LibraryManager)
    
    def test_library_manager(self):
        from b3nb0x_plc.library import LibraryManager, Library, LibraryItem, LibraryType, LibraryCategory
        
        with tempfile.TemporaryDirectory() as tmpdir:
            lm = LibraryManager(tmpdir)
            
            # Should have built-in libraries
            libs = lm.list_libraries()
            self.assertGreater(len(libs), 0)
            
            # Check Standard library exists
            standard = [l for l in libs if l["name"] == "Standard"]
            self.assertGreater(len(standard), 0)
    
    def test_create_library(self):
        from b3nb0x_plc.library import LibraryManager, Library, LibraryItem, LibraryType, LibraryCategory
        
        with tempfile.TemporaryDirectory() as tmpdir:
            lm = LibraryManager(tmpdir)
            
            lib = lm.create_library("Test Lib", "Test Description", LibraryCategory.CUSTOM)
            self.assertEqual(lib.name, "Test Lib")
            
            # Add item
            item = LibraryItem(
                name="MyFunction",
                type=LibraryType.FUNCTION,
                description="Test function",
                code="FUNCTION MyFunction : INT ... END_FUNCTION",
            )
            lm.add_item(lib.id, item)
            
            # Reload and check
            lib2 = lm.get_library(lib.id)
            self.assertEqual(len(lib2.items), 1)
    
    def test_search(self):
        from b3nb0x_plc.library import LibraryManager, LibraryCategory
        
        with tempfile.TemporaryDirectory() as tmpdir:
            lm = LibraryManager(tmpdir)
            
            # Search for TON (should be in Standard library)
            results = lm.search("TON")
            self.assertGreater(len(results), 0)
            
            # Search for SIN (should be in Math library)
            results = lm.search("SIN")
            self.assertGreater(len(results), 0)


class TestVersioning(unittest.TestCase):
    """Test Git Versioning."""
    
    def test_import(self):
        from b3nb0x_plc.versioning import GitManager, get_git_manager, handle_git_api
        self.assertIsNotNone(GitManager)
    
    def test_git_manager(self):
        from b3nb0x_plc.versioning import GitManager
        
        with tempfile.TemporaryDirectory() as tmpdir:
            gm = GitManager(tmpdir)
            
            # Not initialized initially
            self.assertFalse(gm.is_initialized())
            
            # Init (if git available)
            if gm._git_available:
                success = gm.init(initial_commit=False)
                self.assertTrue(success)
                self.assertTrue(gm.is_initialized())
    
    def test_status_not_init(self):
        from b3nb0x_plc.versioning import GitManager
        
        with tempfile.TemporaryDirectory() as tmpdir:
            gm = GitManager(tmpdir)
            status = gm.status()
            self.assertEqual(status["status"], "not_initialized")


class TestMultiuser(unittest.TestCase):
    """Test Multiuser System."""
    
    def test_import(self):
        from b3nb0x_plc.multiuser import (
            MultiuserServer, User, UserRole, UserStatus,
            ProjectLock, ChatMessage, ActivityEvent,
            get_multiuser_server, handle_multiuser_api
        )
        self.assertIsNotNone(MultiuserServer)
    
    def test_user_login(self):
        from b3nb0x_plc.multiuser import MultiuserServer, UserRole, UserStatus
        
        server = MultiuserServer()
        
        # Login
        token = server.login("testuser")
        self.assertIsNotNone(token)
        
        # Check user
        self.assertEqual(len(server.users), 1)
        user = list(server.users.values())[0]
        self.assertEqual(user.username, "testuser")
        self.assertEqual(user.status, UserStatus.ONLINE)
        
        # Logout
        server.logout(token)
        self.assertEqual(user.status, UserStatus.OFFLINE)
    
    def test_locking(self):
        from b3nb0x_plc.multiuser import MultiuserServer
        
        server = MultiuserServer()
        token = server.login("user1")
        user_id = list(server.users.keys())[0]
        
        # Acquire lock
        lock = server.acquire_lock("proj1", user_id, "file.st")
        self.assertIsNotNone(lock)
        self.assertEqual(lock.project_id, "proj1")
        
        # Check lock
        existing = server.check_lock("proj1", "file.st")
        self.assertIsNotNone(existing)
        
        # Try to acquire same lock (should fail)
        lock2 = server.acquire_lock("proj1", user_id, "file.st")
        self.assertIsNone(lock2)
        
        # Release
        server.release_lock(lock.id, user_id)
        self.assertIsNone(server.check_lock("proj1", "file.st"))
    
    def test_chat(self):
        from b3nb0x_plc.multiuser import MultiuserServer
        
        server = MultiuserServer()
        token = server.login("chatter")
        user_id = list(server.users.keys())[0]
        
        # Post message
        msg = server.post_message("proj1", user_id, "Hello Team!")
        self.assertEqual(msg.message, "Hello Team!")
        
        # Get messages
        messages = server.get_chat("proj1")
        self.assertEqual(len(messages), 1)
    
    def test_activity(self):
        from b3nb0x_plc.multiuser import MultiuserServer
        
        server = MultiuserServer()
        token = server.login("actor")
        user_id = list(server.users.keys())[0]
        
        # Log activity
        event = server.log_activity("proj1", user_id, "modified", "block.st", {"lines": 5})
        self.assertEqual(event.action, "modified")
        
        # Get activities
        activities = server.get_activities("proj1")
        self.assertEqual(len(activities), 1)
    
    def test_status(self):
        from b3nb0x_plc.multiuser import MultiuserServer
        
        server = MultiuserServer()
        server.login("user1")
        server.login("user2")
        
        status = server.get_status()
        self.assertEqual(status["users_total"], 2)
        self.assertEqual(status["users_online"], 2)


if __name__ == "__main__":
    unittest.main()
