# ===================== email_alert.py =====================
# Sends email WITH Cloudinary video link
# ==========================================================

import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import datetime
import config

def send_email_alert(cam_id, event_label, video_url=None):
    try:
        conf = config.EMAIL_CONFIG

        msg = MIMEMultipart()
        msg["From"] = conf["from_email"]
        msg["To"] = conf["to_email"]
        msg["Subject"] = f"🚨 AI Surveillance Alert: {event_label}"

        # --- EMAIL BODY (With Cloudinary Video Link) ---
        if video_url:
            body = f"""
ALERT FROM AI SURVEILLANCE SYSTEM

Camera: {cam_id}
Event: {event_label}
Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

🎥 VIDEO EVIDENCE:
{video_url}

Click the above link to watch the incident.
"""
        else:
            body = f"""
AI SURVEILLANCE ALERT

Camera: {cam_id}
Event: {event_label}
Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

(No video URL received)
"""

        msg.attach(MIMEText(body, "plain"))

        # --- SEND EMAIL ---
        server = smtplib.SMTP(conf["smtp_server"], conf["smtp_port"])
        server.starttls()
        server.login(conf["from_email"], conf["password"])
        server.send_message(msg)
        server.quit()

        print("📧 Email with Cloudinary link sent!")

    except Exception as e:
        print(f"❌ Email alert failed: {e}")
