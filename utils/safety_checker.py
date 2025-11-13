import os
import re

class SafetyChecker:
    def __init__(self):
        self.destructive_operations = ['delete', 'remove', 'rmdir', 'format']
        self.protected_paths = [
            r'C:\\Windows',
            r'C:\\Program Files',
            r'C:\\Program Files (x86)',
            '/etc',
            '/bin',
            '/usr',
            '/System'
        ]
    
    def confirm_delete(self, filepath):
        """Ask for confirmation before deleting"""
        print(f"\n⚠️  WARNING: About to delete: {filepath}")
        response = input("Type 'DELETE' to confirm (or anything else to cancel): ")
        return response == 'DELETE'
    
    def is_protected_path(self, path):
        """Check if path is in protected system directories"""
        path = os.path.abspath(path)
        for protected in self.protected_paths:
            if path.startswith(protected):
                return True
        return False
    
    def validate_operation(self, operation, filepath):
        """Validate if operation is safe to execute"""
        if self.is_protected_path(filepath):
            return False, "❌ Cannot perform operations on protected system directories"
        
        if operation in ['delete', 'remove'] and not os.path.exists(filepath):
            return False, "❌ File or directory does not exist"
        
        return True, "✅ Operation validated"
    
    def check_file_size(self, filepath, max_size_mb=100):
        """Check if file is too large for safe operations"""
        if os.path.exists(filepath) and os.path.isfile(filepath):
            size_mb = os.path.getsize(filepath) / (1024 * 1024)
            if size_mb > max_size_mb:
                return False, f"⚠️  File is too large ({size_mb:.1f}MB). Consider using batch operations."
        return True, "OK"
