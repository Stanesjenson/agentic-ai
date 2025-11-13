from langchain_community.llms import Ollama
from langchain_core.prompts import PromptTemplate
from langchain_core.runnables import RunnableLambda
from tools.file_manager import FileManager
from tools.face_search import FaceSearch
from tools.email_handler import EmailHandler
from tools.resource_monitor import ResourceMonitor
from utils.memory_manager import MemoryManager
from tools.gmail_browser_handler import GmailBrowserHandler
import os
import re
from datetime import datetime
from utils.safety_checker import SafetyChecker

def find_files_by_name(filename):
    # On Windows: search all drives from C: to Z:
    found = []
    drives = [f"{chr(letter)}:\\" for letter in range(67, 91) if os.path.exists(f"{chr(letter)}:\\")]
    for drive in drives:
        for dirpath, dirnames, filenames in os.walk(drive):
            all_names = filenames + dirnames
            for name in all_names:
                if filename.lower() == name.lower():
                    found.append(os.path.join(dirpath, name))
    return found

class OfflineAIAgent:
    def __init__(self):
        print("🚀 Initializing Offline AI Agent...")
        self.resource_monitor = ResourceMonitor()
        self.resource_monitor.check_resources()
        self.llm = Ollama(model="mistral:7b-instruct-q4_K_M")
        self.memory_manager = MemoryManager()
        print("🛠️  Loading tools...")
        self.file_manager = FileManager()
        self.face_search = FaceSearch()
        self.email_handler = EmailHandler()
        self.gmail_browser_handler = GmailBrowserHandler()
        self.prompt = PromptTemplate.from_template("You are a local AI assistant. Input: {input}")
        self.safety_checker = SafetyChecker()

        def agent_func(inputs):
            command = inputs.get("input", "").strip()

            def resolve_location(token):
                """Resolve friendly location names to absolute paths."""
                token = token.strip().strip('"')
                home = os.path.expanduser("~")
                mapping = {
                    'downloads': os.path.join(home, 'Downloads'),
                    'desktop': os.path.join(home, 'Desktop'),
                    'documents': os.path.join(home, 'Documents'),
                    'home': home,
                    'tmp': os.path.join(home, 'AppData', 'Local', 'Temp') if os.name == 'nt' else '/tmp'
                }
                low = token.lower()
                if low in mapping:
                    return mapping[low]
                # If looks like an absolute path, expand and return
                expanded = os.path.expanduser(token)
                return expanded

            # Create folder (supports natural phrasing like 'create a new folder in downloads')
            if ("create" in command.lower()) and ("folder" in command.lower() or "directory" in command.lower()):
                try:
                    # attempt to parse patterns like: "create folder NAME in LOCATION" or "create a new folder in downloads"
                    cl = command
                    if " in " in cl.lower():
                        before, loc = re.split(r"\s+in\s+", cl, flags=re.IGNORECASE, maxsplit=1)
                        # try to find explicit name
                        name = None
                        m = re.search(r"named\s+([\w \-_.]+)$", before, flags=re.IGNORECASE)
                        if m:
                            name = m.group(1).strip()
                        else:
                            # remove words like create, a, new, folder, directory
                            tmp = re.sub(r"(?i)create|a new|new|folder|directory", "", before).strip()
                            if tmp:
                                name = tmp
                        if not name:
                            name = f"New Folder {datetime.now().strftime('%Y%m%d-%H%M%S')}"
                        dest = resolve_location(loc)
                        if self.safety_checker.is_protected_path(dest):
                            return "❌ Cannot create folders in protected system directories"
                        path = os.path.join(dest, name)
                        os.makedirs(path, exist_ok=False)
                        return f"Created folder: {path}"
                    else:
                        return "Invalid input for create folder. Try: create folder NAME in LOCATION or create a new folder in downloads"
                except FileExistsError:
                    return f"Folder already exists: {path}"
                except Exception as e:
                    return f"Error creating folder: {e}"

            # Create file: supports 'create file name in downloads' or 'create file path' or 'create file path|||content'
            if command.lower().startswith("create file") or ("create" in command.lower() and "file" in command.lower()):
                try:
                    # if user provided content using |||
                    if "|||" in command:
                        # find first occurrence of create file and take rest
                        rest = re.split(r"(?i)create\s+file", command, maxsplit=1)[1].strip()
                        filepath, content = rest.split("|||", 1)
                        filepath = filepath.strip()
                        # resolve friendly locations
                        if not os.path.isabs(filepath) and not (':\\' in filepath):
                            # try to detect 'in LOCATION' patterns
                            if " in " in filepath.lower():
                                name, loc = re.split(r"\s+in\s+", filepath, flags=re.IGNORECASE, maxsplit=1)
                                dest = resolve_location(loc)
                                filepath = os.path.join(dest, name.strip())
                        return self.file_manager.write_file(f"{filepath}|||{content}")
                    # no content: parse name and location
                    rest = re.split(r"(?i)create\s+file", command, maxsplit=1)[1].strip()
                    if " in " in rest.lower():
                        name, loc = re.split(r"\s+in\s+", rest, flags=re.IGNORECASE, maxsplit=1)
                        dest = resolve_location(loc)
                        filepath = os.path.join(dest, name.strip())
                    else:
                        # treat rest as path
                        filepath = rest
                    # safety check
                    if self.safety_checker.is_protected_path(filepath):
                        return "❌ Cannot create files in protected system directories"
                    # create empty file
                    os.makedirs(os.path.dirname(os.path.expanduser(filepath)), exist_ok=True)
                    with open(os.path.expanduser(filepath), "w", encoding="utf-8") as f:
                        f.write("")
                    return f"Created file: {os.path.expanduser(filepath)}"
                except Exception as e:
                    return f"Error creating file: {e}"

            # Edit (overwrite) file using 'edit file path|||new content' or 'write file' already available
            if command.lower().startswith("edit file"):
                try:
                    rest = command[len("edit file"):].strip()
                    if "|||" in rest:
                        filepath, content = rest.split("|||", 1)
                        filepath = filepath.strip()
                        if self.safety_checker.is_protected_path(filepath):
                            return "❌ Cannot edit files in protected system directories"
                        return self.file_manager.write_file(f"{filepath}|||{content}")
                    else:
                        return "Invalid input for edit file. Use: edit file path|||new content"
                except Exception as e:
                    return f"Error editing file: {e}"

            # Append to file: 'append file path|||content'
            if command.lower().startswith("append file"):
                try:
                    rest = command[len("append file"):].strip()
                    if "|||" in rest:
                        filepath, content = rest.split("|||", 1)
                        filepath = os.path.expanduser(filepath.strip())
                        if self.safety_checker.is_protected_path(filepath):
                            return "❌ Cannot append files in protected system directories"
                        os.makedirs(os.path.dirname(filepath), exist_ok=True)
                        with open(filepath, "a", encoding="utf-8") as f:
                            f.write(content)
                        return f"Appended to {filepath}"
                    else:
                        return "Invalid input for append file. Use: append file path|||content"
                except Exception as e:
                    return f"Error appending to file: {e}"

            # Browser-based email automation
            # Example supported: "email to jstanes@karunya.edu.in with || subject: internship offer || body:" (body optional)
            if re.match(r"(?i)^email\s+to\s+", command):
                try:
                    # parse recipient and the rest
                    m = re.match(r"(?i)^email\s+to\s+([^\s]+)\s*(.*)$", command)
                    if not m:
                        return "Invalid email command. Use: email to RECIPIENT with || subject: ... || body: ..."
                    recipient = m.group(1).strip()
                    rest = m.group(2).strip()

                    # parse sections split by || (e.g. || subject: ... || body: ...)
                    parts = [p.strip() for p in re.split(r"\|\|", rest) if p.strip()]
                    subject = None
                    body_text = None
                    for p in parts:
                        if p.lower().startswith("subject:"):
                            subject = p.split(":", 1)[1].strip()
                        elif p.lower().startswith("body:"):
                            body_text = p.split(":", 1)[1].strip()
                        elif p.lower().startswith("with"):
                            # ignore leading 'with'
                            continue
                    if not subject:
                        return "Please include a subject using '|| subject: ...'"

                    # If no body provided, generate one using the LLM
                    if not body_text:
                        gen_prompt = (
                            f"Write a professional, concise internship offer email with the subject: '{subject}'. "
                            "Include a polite opening, position details, start date or timeline (if applicable), compensation if any, and a clear call to action to accept the offer or reply. Keep it friendly and formal."
                        )
                        # Use the agent's LLM via the existing prompt wrapper for consistency
                        body_text = self.llm.invoke(self.prompt.format(input=gen_prompt))

                    # Show generated email body and request approval
                    print("\n--- Generated email body ---\n")
                    print(body_text)
                    print("\n--- End generated body ---\n")
                    decision = input("Type SEND to send, EDIT to edit the body, or CANCEL to abort: ").strip()
                    if decision.upper() == "SEND":
                        # send via browser automation
                        result = self.gmail_browser_handler.send_gmail(recipient, subject, body_text)
                        return result
                    elif decision.upper() == "EDIT":
                        new_body = input("Enter the edited body (single-line or paste full body):\n")
                        result = self.gmail_browser_handler.send_gmail(recipient, subject, new_body)
                        return result
                    else:
                        return "Email sending cancelled by user."
                except Exception as e:
                    return f"Error composing/sending email: {e}"

            if command.lower().startswith("send email in browser"):
                try:
                    recipient, subject, body = command[len("send email in browser"):].strip().split("|||", 2)
                    return self.gmail_browser_handler.send_gmail(recipient.strip(), subject.strip(), body.strip())
                except Exception as e:
                    return f"Invalid input for send email in browser: {e}"
            elif command.lower().startswith("draft email in browser"):
                try:
                    recipient, subject, body = command[len("draft email in browser"):].strip().split("|||", 2)
                    return self.gmail_browser_handler.draft_gmail(recipient.strip(), subject.strip(), body.strip())
                except Exception as e:
                    return f"Invalid input for draft email in browser: {e}"

            # Delete folder (explicit) — accept flexible phrasing like
            # "delete folder NAME in LOCATION" or "delete the folder "a" from downloads"
            elif re.search(r"(?i)\bdelete\b.*\bfolder\b", command):
                try:
                    # remove leading words up to 'folder' so we can extract the rest reliably
                    rest = re.sub(r"(?i)^.*?\bfolder\b", "", command, count=1).strip()
                    if not rest:
                        return "Invalid input for delete folder. Use: delete folder NAME in LOCATION, delete folder PATH, or delete folder NAME"
                    # Pattern: delete folder NAME in LOCATION OR 'from' (natural language)
                    if re.search(r"(?i)\b(in|from)\b", rest):
                        name, loc = re.split(r"\s+(?:in|from)\s+", rest, flags=re.IGNORECASE, maxsplit=1)
                        dest = resolve_location(loc)
                        name = name.strip().strip('"').strip("'")
                        path = os.path.join(dest, name)
                        if self.safety_checker.is_protected_path(path):
                            return "❌ Cannot delete folders in protected system directories"
                        if not os.path.exists(path):
                            return f"Folder not found: {path}"
                        if not self.safety_checker.confirm_delete(path):
                            return "Cancelled by user."
                        import shutil
                        shutil.rmtree(path)
                        return f"Folder deleted: {path}"
                    # If looks like a path (absolute or ~)
                    maybe_path = rest
                    if (':\\' in maybe_path) or os.path.isabs(maybe_path) or maybe_path.startswith('~'):
                        path = os.path.expanduser(maybe_path.strip().strip('"').strip("'"))
                        if self.safety_checker.is_protected_path(path):
                            return "❌ Cannot delete folders in protected system directories"
                        if not os.path.exists(path):
                            return f"Folder not found: {path}"
                        if not self.safety_checker.confirm_delete(path):
                            return "Cancelled by user."
                        import shutil
                        shutil.rmtree(path)
                        return f"Folder deleted: {path}"

                    # Otherwise treat as a name and search across drives
                    found = find_files_by_name(maybe_path.strip().strip('"').strip("'"))
                    dirs = [p for p in found if os.path.isdir(p)]
                    if not dirs:
                        return f"No folder named '{maybe_path}' found anywhere."
                    responses = []
                    import shutil
                    for path in dirs:
                        if self.safety_checker.is_protected_path(path):
                            responses.append(f"Skipped protected: {path}")
                            continue
                        if not self.safety_checker.confirm_delete(path):
                            responses.append(f"Cancelled deletion for: {path}")
                            continue
                        try:
                            shutil.rmtree(path)
                            responses.append(f"Folder deleted: {path}")
                        except Exception as e:
                            responses.append(f"Error deleting {path}: {e}")
                    return "\n".join(responses)
                except Exception as e:
                    return f"Error deleting folder: {e}"

            # Smart global delete
            elif command.lower().startswith("delete file"):
                target = command[11:].strip()
                found = find_files_by_name(target)
                if found:
                    responses = []
                    for path in found:
                        try:
                            if os.path.isfile(path):
                                os.remove(path)
                                responses.append(f"File deleted: {path}")
                            elif os.path.isdir(path):
                                import shutil
                                shutil.rmtree(path)
                                responses.append(f"Folder deleted: {path}")
                        except Exception as e:
                            responses.append(f"Error deleting {path}: {e}")
                    return "\n".join(responses)
                else:
                    return f"No file/folder named '{target}' found anywhere."

            # Smart global rename
            elif command.lower().startswith("rename file"):
                try:
                    rest = command[len("rename file"):].strip()
                    oldname, newname = map(str.strip, rest.split("|||"))
                    found = find_files_by_name(oldname)
                    if found:
                        responses = []
                        for path in found:
                            dir_ = os.path.dirname(path)
                            newpath = os.path.join(dir_, newname)
                            try:
                                os.rename(path, newpath)
                                responses.append(f"Renamed {path} to {newpath}")
                            except Exception as e:
                                responses.append(f"Error renaming {path}: {e}")
                        return "\n".join(responses)
                    else:
                        return f"No file/folder named '{oldname}' found."
                except:
                    return "Invalid input for rename file. Use: rename file oldname|||newname"

            elif command.lower().startswith("read file"):
                return self.file_manager.read_file(command[9:].strip())
            elif command.lower().startswith("write file"):
                try:
                    fname, content = command[10:].split("|||", 1)
                    return self.file_manager.write_file(f"{fname.strip()}|||{content.strip()}")
                except: return "Invalid input for write file"
            elif command.lower().startswith("list directory"):
                return self.file_manager.list_directory(command[13:].strip())
            elif command.lower().startswith("search files"):
                try:
                    folder, pattern = command[12:].split("|||", 1)
                    return self.file_manager.search_files(f"{folder.strip()}|||{pattern.strip()}")
                except: return "Invalid input for search files"
            elif command.lower().startswith("move file"):
                try:
                    src, dst = command[9:].split("|||", 1)
                    return self.file_manager.move_file(f"{src.strip()}|||{dst.strip()}")
                except: return "Invalid input for move file"
            elif command.lower().startswith("search face"):
                try:
                    ref, folder = command[11:].split("|||", 1)
                    return self.face_search.search_by_face(f"{ref.strip()}|||{folder.strip()}")
                except: return "Invalid input for face search"
            elif command.lower().startswith("send email"):
                try:
                    recipient, subj, body = command[10:].split("|||", 2)
                    return self.email_handler.send_email(f"{recipient.strip()}|||{subj.strip()}|||{body.strip()}")
                except: return "Invalid input for send email"
            elif command.lower().startswith("draft email"):
                try:
                    recipient, subj, body = command[11:].split("|||", 2)
                    return self.email_handler.draft_email(f"{recipient.strip()}|||{subj.strip()}|||{body.strip()}")
                except: return "Invalid input for draft email"
            elif command.lower().startswith("resources"):
                return self.resource_monitor.get_resource_summary()
            elif command.lower().startswith("memory"):
                return self.memory_manager.get_session_summary()
            else:
                return self.llm.invoke(self.prompt.format(input=command))
        self.agent = RunnableLambda(agent_func)
        print("✅ AI Agent Ready!")

    def run(self, command):
        try:
            output = self.agent.invoke({"input": command})
            self.memory_manager.add_message(command, output)
            return output
        except Exception as e:
            return f"Error: {str(e)}"

if __name__ == "__main__":
    os.system("cls" if os.name == "nt" else "clear")
    print("🤖 AI Agent Ready. Type 'exit' to quit.")
    agent = OfflineAIAgent()
    while True:
        user_input = input("You: ").strip()
        if not user_input: continue
        if user_input.lower() == "exit":
            print("Bye!")
            break
        elif user_input.lower() == "clear":
            agent.memory_manager.clear_current_session()
            print("Conversation history cleared.")
            continue
        result = agent.run(user_input)
        print(f"Agent: {result}\n")
            
