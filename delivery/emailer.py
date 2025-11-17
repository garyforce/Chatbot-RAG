import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

def send_user_record_smtp(record: dict, to_email: str, host: str, port: int, user: str, password: str, from_email: str):
    try:
        msg = MIMEMultipart()
        msg['From'] = from_email
        msg['To'] = to_email
        msg['Subject'] = f"User Record - {record.get('name', 'Unknown')}"
        
        body = f"""User Record:
Name: {record.get('name', 'N/A')}
Email: {record.get('email', 'N/A')}
Income: {record.get('income', 'N/A')}
Session: {record.get('session_id', 'N/A')}
Timestamp: {record.get('timestamp', 'N/A')}"""
        
        msg.attach(MIMEText(body, 'plain'))
        
        with smtplib.SMTP(host, port) as server:
            server.starttls()
            server.login(user, password)
            server.send_message(msg)
        
        return True, "Email sent successfully"
    except Exception as e:
        return False, f"Email failed: {str(e)}"
