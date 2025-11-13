import time
import json
import os
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler
from tools.file_manager import FileManager

class FileMoverHandler(FileSystemEventHandler):
    def __init__(self, rules_file="config/file_watcher_rules.json"):
        self.rules = self.load_rules(rules_file)
        self.fm = FileManager()
    def load_rules(self, rules_file):
        if os.path.exists(rules_file):
            with open(rules_file) as f:
                return json.load(f)
        return {}
    def on_created(self, event):
        # Only handle files, ignore directories
        if not event.is_directory:
            src = event.src_path
            ext = os.path.splitext(src)[1].lower()
            for rule in self.rules.get("rules", []):
                if ext in rule.get("file_types", []):
                    dest_dir = rule["move_to"]
                    self.fm.move_file(f"{src}|||{dest_dir}/{os.path.basename(src)}")
                    print(f"Moved {src} to {dest_dir}")

def run_file_watcher(watch_path="~/Downloads", rules_file="config/file_watcher_rules.json"):
    event_handler = FileMoverHandler(rules_file)
    observer = Observer()
    observer.schedule(event_handler, os.path.expanduser(watch_path), recursive=False)
    observer.start()
    try:
        while True:
            time.sleep(10)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()

if __name__ == "__main__":
    run_file_watcher()
