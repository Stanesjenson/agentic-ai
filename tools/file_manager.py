import os, shutil

class FileManager:
    def read_file(self, filepath):
        filepath = os.path.expanduser(filepath)
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                return f.read()[:3000]
        except Exception as e:
            return f"Error reading file: {str(e)}"
    def write_file(self, input_str):
        filepath, content = input_str.split("|||", 1)
        filepath = os.path.expanduser(filepath)
        try:
            os.makedirs(os.path.dirname(filepath), exist_ok=True)
            with open(filepath, "w", encoding="utf-8") as f:
                f.write(content)
            return f"Wrote to {filepath}"
        except Exception as e:
            return f"Error writing file: {str(e)}"
    def delete_file(self, filepath):
        filepath = os.path.expanduser(filepath)
        try:
            if os.path.isfile(filepath):
                os.remove(filepath)
            elif os.path.isdir(filepath):
                shutil.rmtree(filepath)
            else:
                return "File not found"
            return f"Deleted {filepath}"
        except Exception as e:
            return f"Error deleting: {str(e)}"
    def list_directory(self, dirpath):
        dirpath = os.path.expanduser(dirpath)
        try:
            items = os.listdir(dirpath)
            return "\n".join(items)
        except Exception as e:
            return f"Error: {str(e)}"
    def search_files(self, input_str):
        directory, pattern = input_str.split("|||")
        directory = os.path.expanduser(directory)
        matches = []
        for root, _, files in os.walk(directory):
            for fname in files:
                if pattern.lower() in fname.lower():
                    matches.append(os.path.join(root, fname))
        return "\n".join(matches) if matches else "No matches found"
    def move_file(self, input_str):
        src, dst = input_str.split("|||")
        src, dst = os.path.expanduser(src), os.path.expanduser(dst)
        try:
            shutil.move(src, dst)
            return f"Moved {src} to {dst}"
        except Exception as e:
            return f"Error moving: {str(e)}"
        import os

def find_files_by_name(filename, root_dir="/"):
    """
    Recursively search for files/folders containing 'filename' in the whole system.
    Returns a list of absolute paths.
    """
    result = []
    for drive in ['C:\\'] + [f'{chr(l)}:\\' for l in range(68, 91) if os.path.exists(f'{chr(l)}:\\')]:  # C-Z for Windows
        for dirpath, dirnames, filenames in os.walk(drive):
            for name in filenames + dirnames:
                if filename.lower() == name.lower():
                    result.append(os.path.join(dirpath, name))
    return result

