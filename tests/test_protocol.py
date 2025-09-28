#!/usr/bin/env python3
"""
Test script cho Protocol và Message handling
"""

import sys
import os
import unittest
from datetime import datetime

# Add src to path
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(__file__)), 'src'))

from common.protocol import MessageType, ChatMessage, Protocol


class TestChatMessage(unittest.TestCase):
    """Test ChatMessage class"""
    
    def test_create_message(self):
        """Test tạo ChatMessage"""
        msg = ChatMessage(
            MessageType.PUBLIC,
            "testuser",
            "Hello world!"
        )
        
        self.assertEqual(msg.type, MessageType.PUBLIC)
        self.assertEqual(msg.sender, "testuser")
        self.assertEqual(msg.content, "Hello world!")
        self.assertIsNotNone(msg.timestamp)
    
    def test_message_serialization(self):
        """Test JSON serialization/deserialization"""
        original_msg = ChatMessage(
            MessageType.PRIVATE,
            "alice",
            "Secret message",
            recipient="bob"
        )
        
        # Serialize to JSON
        json_str = original_msg.to_json()
        
        # Deserialize back
        restored_msg = ChatMessage.from_json(json_str)
        
        self.assertEqual(original_msg.type, restored_msg.type)
        self.assertEqual(original_msg.sender, restored_msg.sender)
        self.assertEqual(original_msg.content, restored_msg.content)
        self.assertEqual(original_msg.recipient, restored_msg.recipient)
        self.assertEqual(original_msg.timestamp, restored_msg.timestamp)
    
    def test_message_string_representation(self):
        """Test __str__ method"""
        public_msg = ChatMessage(MessageType.PUBLIC, "user1", "Hello")
        private_msg = ChatMessage(MessageType.PRIVATE, "user1", "Secret", "user2")
        
        public_str = str(public_msg)
        private_str = str(private_msg)
        
        self.assertIn("user1", public_str)
        self.assertIn("Hello", public_str)
        
        self.assertIn("user1 -> user2", private_str)
        self.assertIn("Secret", private_str)


class TestProtocol(unittest.TestCase):
    """Test Protocol class"""
    
    def test_username_validation(self):
        """Test username validation"""
        # Valid usernames
        valid_usernames = ["alice", "bob123", "user_name", "User"]
        for username in valid_usernames:
            is_valid, _ = Protocol.validate_username(username)
            self.assertTrue(is_valid, f"'{username}' should be valid")
        
        # Invalid usernames
        invalid_usernames = ["", "user@name", "user name", "a" * 25, "@user"]
        for username in invalid_usernames:
            is_valid, _ = Protocol.validate_username(username)
            self.assertFalse(is_valid, f"'{username}' should be invalid")
    
    def test_message_content_validation(self):
        """Test message content validation"""
        # Valid content
        valid_content = ["Hello", "Short message", "x" * 500]
        for content in valid_content:
            is_valid, _ = Protocol.validate_message_content(content)
            self.assertTrue(is_valid, f"Content should be valid")
        
        # Invalid content (too long)
        invalid_content = "x" * 1500
        is_valid, _ = Protocol.validate_message_content(invalid_content)
        self.assertFalse(is_valid, "Content should be invalid")
    
    def test_private_message_detection(self):
        """Test private message detection"""
        # Test private message
        is_private, recipient, content = Protocol.is_private_message("@alice Hello there!")
        self.assertTrue(is_private)
        self.assertEqual(recipient, "alice")
        self.assertEqual(content, "Hello there!")
        
        # Test public message
        is_private, recipient, content = Protocol.is_private_message("Hello everyone!")
        self.assertFalse(is_private)
        self.assertEqual(recipient, "")
        self.assertEqual(content, "Hello everyone!")
        
        # Test edge case
        is_private, recipient, content = Protocol.is_private_message("@alice")
        self.assertTrue(is_private)
        self.assertEqual(recipient, "alice")
        self.assertEqual(content, "")
    
    def test_message_factory_methods(self):
        """Test Protocol factory methods"""
        # Test join message
        join_msg = Protocol.create_join_message("alice")
        self.assertEqual(join_msg.type, MessageType.JOIN)
        self.assertEqual(join_msg.sender, "alice")
        self.assertIn("alice", join_msg.content)
        
        # Test leave message
        leave_msg = Protocol.create_leave_message("bob")
        self.assertEqual(leave_msg.type, MessageType.LEAVE)
        self.assertEqual(leave_msg.sender, "bob")
        
        # Test public message
        public_msg = Protocol.create_public_message("user", "Hello")
        self.assertEqual(public_msg.type, MessageType.PUBLIC)
        self.assertEqual(public_msg.sender, "user")
        self.assertEqual(public_msg.content, "Hello")
        
        # Test private message
        private_msg = Protocol.create_private_message("sender", "receiver", "Secret")
        self.assertEqual(private_msg.type, MessageType.PRIVATE)
        self.assertEqual(private_msg.sender, "sender")
        self.assertEqual(private_msg.recipient, "receiver")
        self.assertEqual(private_msg.content, "Secret")
        
        # Test user list message
        users = ["alice", "bob", "charlie"]
        user_list_msg = Protocol.create_user_list_message(users)
        self.assertEqual(user_list_msg.type, MessageType.USER_LIST)
        self.assertEqual(user_list_msg.sender, "SERVER")
        self.assertIn("3", user_list_msg.content)


if __name__ == "__main__":
    # Run tests
    print("Running Protocol Tests...")
    print("=" * 50)
    
    # Create test suite
    test_suite = unittest.TestSuite()
    
    # Add test cases
    test_suite.addTest(unittest.makeSuite(TestChatMessage))
    test_suite.addTest(unittest.makeSuite(TestProtocol))
    
    # Run tests
    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(test_suite)
    
    # Print results
    print("\n" + "=" * 50)
    print(f"Tests run: {result.testsRun}")
    print(f"Failures: {len(result.failures)}")
    print(f"Errors: {len(result.errors)}")
    
    if result.failures:
        print("\nFailures:")
        for test, trace in result.failures:
            print(f"- {test}: {trace}")
    
    if result.errors:
        print("\nErrors:")
        for test, trace in result.errors:
            print(f"- {test}: {trace}")
    
    # Exit with appropriate code
    sys.exit(0 if result.wasSuccessful() else 1)