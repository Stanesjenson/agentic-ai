import json
import os
from datetime import datetime

class MemoryManager:
    def __init__(self):
        self.memory_file = "memory/conversation_history.json"
        self.history = []
        if os.path.exists(self.memory_file):
            self._load_history()
        # If JSON not a list, force as empty list
        if not isinstance(self.history, list):
            self.history = []
    def add_message(self, user, agent):
        if not isinstance(self.history, list):
            self.history = []
        self.history.append(
            {"timestamp": datetime.now().isoformat(), "user": user, "agent": agent}
        )
        self._save_history()
    def get_conversation_context(self, last_n=5):
        if not isinstance(self.history, list):
            self.history = []
        return "\n".join(
            f"User: {h.get('user','')}\nAgent: {h.get('agent','')}" for h in self.history[-last_n:]
        )
    def get_session_summary(self):
        if not isinstance(self.history, list):
            return "No history"
        return f"{len(self.history)} exchanges"
    def clear_current_session(self):
        self.history = []
        self._save_history()
    def _save_history(self):
        with open(self.memory_file, "w") as f:
            json.dump(self.history, f, indent=2)
    def _load_history(self):
        try:
            with open(self.memory_file, "r") as f:
                self.history = json.load(f)
        except Exception:
            self.history = []
