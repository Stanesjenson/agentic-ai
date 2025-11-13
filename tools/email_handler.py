import smtplib, json, os
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

class EmailHandler:
    def __init__(self):
        self.config_file = "config/email_config.json"
        self.sender_email = None
        self.password = None
        self.smtp_server = "smtp.gmail.com"
        self.smtp_port = 587
        self.load_config()
    def load_config(self):
        if os.path.exists(self.config_file):
            with open(self.config_file, 'r') as f:
                data = json.load(f)
                self.sender_email = data.get("sender_email")
                self.password = data.get("password")
    def send_email(self, input_str):
        recipient, subject, body = input_str.split("|||")
        msg = MIMEMultipart()
        msg["From"], msg["To"], msg["Subject"] = self.sender_email, recipient, subject
        msg.attach(MIMEText(body, "plain"))
        try:
            server = smtplib.SMTP(self.smtp_server, self.smtp_port)
            server.starttls()
            server.login(self.sender_email, self.password)
            server.send_message(msg)
            server.quit()
            return "Email sent!"
        except Exception as e:
            return f"Error: {str(e)}"
    def draft_email(self, input_str):
        recipient, subject, body = input_str.split("|||")
        os.makedirs("data/email_drafts", exist_ok=True)
        fn = f"data/email_drafts/draft_{recipient}_{subject}.txt"
        with open(fn, "w", encoding="utf-8") as f:
            f.write(f"TO: {recipient}\nSUBJ: {subject}\nBODY:\n{body}")
        return f"Draft saved: {fn}"
