import gradio as gr
from main import OfflineAIAgent
import re
import time
from functools import wraps

def retry_on_error(max_retries=3, delay=1):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            last_error = None
            for attempt in range(max_retries):
                try:
                    return func(*args, **kwargs)
                except Exception as e:
                    last_error = e
                    if attempt < max_retries - 1:  # Don't sleep on last attempt
                        time.sleep(delay)
            return f"Error after {max_retries} attempts: {str(last_error)}"
        return wrapper
    return decorator

try:
    agent = OfflineAIAgent()
except Exception as e:
    print(f"Warning: Failed to initialize agent: {e}")
    agent = None

# Store state for operations requiring confirmation
pending_operation = None

def initialize_agent():
    """Attempt to initialize or re-initialize the agent"""
    global agent
    try:
        if agent is None:
            agent = OfflineAIAgent()
        return True
    except Exception as e:
        print(f"Error initializing agent: {e}")
        return False

def detect_confirmation_prompt(response):
    """Check if the response is asking for confirmation"""
    if isinstance(response, str):
        # Check for delete confirmation
        if "⚠️  WARNING:" in response and "Type 'DELETE' to confirm" in response:
            match = re.search(r"About to delete: (.*?)\n", response)
            if match:
                return "delete", match.group(1)

        # Handle email generation and confirmation
        body_start = response.find("--- Generated email body ---")
        body_end = response.find("--- End generated body ---")
        
        if body_start != -1 and body_end != -1:
            # Extract the generated email body
            body = response[body_start + len("--- Generated email body ---"):body_end].strip()
            
            # Extract email details from the response
            cmd_match = re.search(r"email to ([^\s]+).*?subject:\s*([^|\n]+)", response, re.IGNORECASE | re.DOTALL)
            if cmd_match:
                email_data = {
                    "to": cmd_match.group(1).strip(),
                    "subject": cmd_match.group(2).strip(),
                    "body": body,
                    "full_response": response  # Keep the complete response for display
                }
                return "email", email_data
        
        # Handle initial email commands
        elif re.match(r"(?i)^email\s+to\s+", response):
            # Use the same parsing as main.py
            m = re.match(r"(?i)^email\s+to\s+([^\s]+)\s*(.*)$", response)
            if m:
                recipient = m.group(1).strip()
                rest = m.group(2).strip()
                parts = [p.strip() for p in re.split(r"\|\|", rest) if p.strip()]
                subject = body = None
                for p in parts:
                    if p.lower().startswith("subject:"):
                        subject = p.split(":", 1)[1].strip()
                    elif p.lower().startswith("body:"):
                        body = p.split(":", 1)[1].strip()
                if subject:
                    email_data = {
                        "to": recipient,
                        "subject": subject,
                        "body": body or "",
                        "needs_generation": not bool(body)
                    }
                    return "email", email_data
        
        # Handle command syntax help
        elif "Invalid input for" in response:
            # Response is showing command syntax
            cmd_type = None
            if "create folder" in response.lower():
                cmd_type = "create_folder"
            elif "create file" in response.lower():
                cmd_type = "create_file"
            elif "edit file" in response.lower():
                cmd_type = "edit_file"
            elif "append file" in response.lower():
                cmd_type = "append_file"
            if cmd_type:
                return "help", {"type": cmd_type, "message": response}
                
    return None, None

def process_confirmation(message, operation_type, target):
    """Process the confirmation response"""
    if operation_type == "delete":
        if message.upper() == "DELETE":
            return agent.run(f"CONFIRM_DELETE: {target}")
        else:
            return "Operation cancelled."
    elif operation_type == "email":
        message = message.upper()
        if message == "SEND":
            # Direct browser-based sending
            try:
                command = f"send email in browser {target['to']}|||{target['subject']}|||{target['body']}"
                result = agent.run(command)
                pending_operation = None
                return result
            except Exception as e:
                return f"Error sending email: {str(e)}"
                
        elif message == "EDIT":
            # Show edit interface with current content
            return f"""
📝 **Edit Email Content**

Current email content (edit below):
--- Generated email body ---
{target['body']}
--- End generated body ---

Type your edited content and click Save, or CANCEL to abort."""

        elif message.startswith("EDIT:"):
            # Handle edited content
            edited_content = message[5:].strip()
            # Update the current email data
            target['body'] = edited_content
            return f"""
📧 **Review Updated Email**

To: {target['to']}
Subject: {target['subject']}

--- Generated email body ---
{edited_content}
--- End generated body ---

Type SEND to send, EDIT to edit again, or CANCEL to abort."""

        elif message == "CANCEL":
            pending_operation = None
            return "Email operation cancelled."
        else:
            # Show the current email state again
            return f"""
📧 **Email Ready**
Invalid command. Please use SEND, EDIT, or CANCEL.

To: {target['to']}
Subject: {target['subject']}

--- Generated email body ---
{target['body']}
--- End generated body ---

Type SEND to send, EDIT to edit the body, or CANCEL to abort."""
            
    return "Invalid confirmation state."

@retry_on_error(max_retries=3, delay=1)
def process_message(message, history):
    global pending_operation, agent
    
    try:
        if not message.strip():
            return "Please enter a command."
            
        # Ensure agent is initialized
        if agent is None:
            if not initialize_agent():
                return "Error: Unable to initialize AI agent. Please restart the application."
                
        # Special handling for email commands
        if message.lower().startswith("email to") and "subject:" in message.lower():
            # This is an email command, handle it directly
            response = agent.run(message)
            
            # The response should contain the generated email
            if "--- Generated email body ---" in response:
                email_data = {
                    "to": re.search(r"email to ([^\s]+)", message).group(1),
                    "subject": re.search(r"subject:\s*([^|]+)", message).group(1).strip(),
                    "body": response[
                        response.find("--- Generated email body ---") + len("--- Generated email body ---"):
                        response.find("--- End generated body ---")
                    ].strip(),
                    "full_response": response
                }
                pending_operation = ("email", email_data)
                return response  # Return the complete response with generated email
            else:
                return f"Error: Could not generate email properly. Response was:\n{response}"
        
        # Check if we're waiting for a confirmation
        if pending_operation:
            op_type, target = pending_operation
            result = process_confirmation(message, op_type, target)
            if not message.upper().startswith("EDIT:"):  # Keep operation active during edits
                pending_operation = None
            return result
        
        # Normal message processing for non-email commands
        response = agent.run(message)
        if not isinstance(response, str):
            response = str(response)
        
        # Check if this response is asking for confirmation
        op_type, target = detect_confirmation_prompt(response)
        if op_type:
            pending_operation = (op_type, target)
            
            if op_type == "delete":
                # Format delete confirmation prompt
                response = f"""
⚠️  **WARNING: Confirmation Required**
{response}

Please type 'DELETE' to confirm or anything else to cancel."""
            
            elif op_type == "email":
                # Keep the original response format
                if "full_response" in target:
                    response = target["full_response"]
                else:
                    # Format standard email confirmation
                    response = f"""
📧 **Email Content:**
To: {target['to']}
Subject: {target['subject']}

--- Generated email body ---
{target['body']}
--- End generated body ---

Type SEND to send, EDIT to edit the body, or CANCEL to abort."""
                
        return response
    except Exception as e:
        pending_operation = None  # Clear operation on error
        import traceback
        return f"Error processing message:\n{str(e)}\n{traceback.format_exc()}"

with gr.Blocks(theme=gr.themes.Soft()) as demo:
    gr.Markdown("# 🤖 Offline AI Agent")
    gr.Markdown("Type your commands below to interact with your local AI agent.")
    
    with gr.Row():
        with gr.Column(scale=4):
            chatbot = gr.Chatbot(
                value=[],
                show_label=False,
                container=True,
                height=550,
                show_copy_button=True
            )
            
            # Status indicator for confirmation mode
            status = gr.Markdown("", elem_id="status")
            
            with gr.Row():
                msg = gr.Textbox(
                    label="Your message",
                    placeholder="Type your command here and press Enter or click Submit...",
                    lines=2,
                    scale=8
                )
                submit = gr.Button(
                    "Submit",
                    variant="primary",
                    scale=1
                )
                
            with gr.Row():
                with gr.Column(scale=4):
                    clear = gr.ClearButton(
                        [msg, chatbot],
                        value="Clear Chat",
                        variant="secondary"
                    )
                with gr.Column(scale=4):
                    # Confirmation buttons for delete operations
                    with gr.Row(visible=False) as confirm_row:
                        confirm_btn = gr.Button(
                            "DELETE",
                            variant="stop",
                            scale=1
                        )
                        cancel_btn = gr.Button(
                            "Cancel",
                            variant="secondary",
                            scale=1
                        )
                    
                    # Email operation buttons
                    with gr.Row(visible=False) as email_row:
                        send_btn = gr.Button(
                            "SEND",
                            variant="primary",
                            scale=1
                        )
                        edit_btn = gr.Button(
                            "EDIT",
                            variant="secondary",
                            scale=1
                        )
                        cancel_email_btn = gr.Button(
                            "CANCEL",
                            variant="secondary",
                            scale=1
                        )
                    
                    # Email edit box
                    with gr.Column(visible=False) as email_edit_box:
                        email_edit = gr.TextArea(
                            label="Edit Email Content",
                            placeholder="Edit the email content here...",
                            lines=5
                        )
                        with gr.Row():
                            save_edit_btn = gr.Button(
                                "Save & Update",
                                variant="primary"
                            )
                            cancel_edit_btn = gr.Button(
                                "Cancel Edit",
                                variant="secondary"
                            )

    def update_ui_state(op_type=None, op_data=None):
        """Update UI elements based on operation state"""
        if op_type == "delete":
            return (
                gr.update(visible=True),  # confirm_row
                gr.update(visible=False),  # email_row
                gr.update(visible=False),  # email_edit_box
                gr.update(value="⚠️ Confirmation Required - Use the buttons below or type DELETE to confirm"),  # status
                gr.update(placeholder="Type DELETE to confirm or anything else to cancel..."),  # msg
                gr.update(value="")  # email_edit
            )
        elif op_type == "email":
            status_text = (
                "📧 Email Ready\n\n"
                f"To: {op_data.get('to', '')}\n"
                f"Subject: {op_data.get('subject', '')}\n\n"
                "Type SEND to send, EDIT to edit the body, or CANCEL to abort:"
            )
            return (
                gr.update(visible=False),  # confirm_row
                gr.update(visible=True),  # email_row
                gr.update(visible=False),  # email_edit_box
                gr.update(value=status_text),  # status
                gr.update(placeholder="Type SEND to send, EDIT to edit, or CANCEL to abort"),  # msg
                gr.update(value=op_data["body"] if op_data else "")  # email_edit
            )
        elif op_type == "email_edit":
            return (
                gr.update(visible=False),  # confirm_row
                gr.update(visible=False),  # email_row
                gr.update(visible=True),  # email_edit_box
                gr.update(value="✏️ Edit Mode - Update the email content"),  # status
                gr.update(placeholder="You can also type EDIT: followed by new content"),  # msg
                gr.update(value=op_data["body"] if op_data else "")  # email_edit
            )
        return (
            gr.update(visible=False),
            gr.update(visible=False),
            gr.update(visible=False),
            gr.update(value=""),
            gr.update(placeholder="Type your command here and press Enter or click Submit..."),
            gr.update(value="")
        )

    def respond(message, chat_history):
        global pending_operation
        
        if not message.strip():  # Skip empty messages
            return "", chat_history, *update_ui_state()
        
        try:    
            bot_message = process_message(message, chat_history)
            if bot_message:  # Only append if we got a response
                chat_history.append((message, bot_message))
            
            # Check operation type
            if pending_operation:
                op_type, op_data = pending_operation
                return "", chat_history, *update_ui_state(op_type, op_data)
            
            return "", chat_history, *update_ui_state()
        except Exception as e:
            import traceback
            error_message = f"Error processing message:\n{str(e)}\n{traceback.format_exc()}"
            chat_history.append((message, error_message))
            return "", chat_history, *update_ui_state()

    def handle_confirmation(action: str, chat_history):
        """Handle confirmation button clicks"""
        if not pending_operation:
            return "", chat_history, *update_ui_state()
            
        op_type, op_data = pending_operation
        
        if op_type == "delete":
            message = "DELETE" if action == "confirm" else "CANCEL"
        elif op_type == "email":
            if action == "send":
                message = "SEND"
            elif action == "edit":
                return "", chat_history, *update_ui_state("email_edit", op_data)
            else:
                message = "CANCEL"
        else:
            message = "CANCEL"
            
        return respond(message, chat_history)

    def handle_email_edit(new_content: str, chat_history):
        """Handle email edit submission"""
        message = f"EDIT:{new_content}"
        return respond(message, chat_history)

    # Set up event handlers
    outputs = [msg, chatbot, confirm_row, email_row, email_edit_box, status, msg, email_edit]
    
    submit_click = submit.click(
        respond,
        inputs=[msg, chatbot],
        outputs=outputs,
    )
    
    msg.submit(
        respond,
        inputs=[msg, chatbot],
        outputs=outputs,
    )
    
    # Delete confirmation handlers
    confirm_btn.click(
        handle_confirmation,
        inputs=[gr.State("confirm"), chatbot],
        outputs=outputs,
    )
    
    cancel_btn.click(
        handle_confirmation,
        inputs=[gr.State("cancel"), chatbot],
        outputs=outputs,
    )
    
    # Email operation handlers
    send_btn.click(
        handle_confirmation,
        inputs=[gr.State("send"), chatbot],
        outputs=outputs,
    )
    
    edit_btn.click(
        handle_confirmation,
        inputs=[gr.State("edit"), chatbot],
        outputs=outputs,
    )
    
    cancel_email_btn.click(
        handle_confirmation,
        inputs=[gr.State("cancel"), chatbot],
        outputs=outputs,
    )
    
    # Email edit handlers
    save_edit_btn.click(
        handle_email_edit,
        inputs=[email_edit, chatbot],
        outputs=outputs,
    )
    
    cancel_edit_btn.click(
        handle_confirmation,
        inputs=[gr.State("cancel"), chatbot],
        outputs=outputs,
    )

if __name__ == "__main__":
    # Initial agent check
    if agent is None and not initialize_agent():
        print("Warning: Failed to initialize agent. Will retry on first message.")
    
    try:
        demo.launch(
            share=False,
            inbrowser=True,
            show_error=True,
            debug=True)
    except Exception as e:
        print(f"Error launching Gradio interface: {e}")
        if agent:
            del agent  # Clean up agent if it exists
        raise
