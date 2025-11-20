from flask import Flask, request, jsonify
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from pymongo import MongoClient
from datetime import datetime
from dotenv import load_dotenv
import os

app = Flask(__name__)

load_dotenv("env/.env")
MONGO_URI = os.getenv("MONGO_URI")  # <-- load from environment variable

if not MONGO_URI:
    raise Exception("MONGO_URI environment variable is not set")

client = MongoClient(MONGO_URI)
db = client["mailer_service"]
logs_collection = db["mail_delivery_reports"]


@app.route('/', methods=['GET'])
def home():
    return "Homepage of the Mailer Service"


@app.route('/get-mongo', methods=['GET'])
def mongo_get():
    try:
        logs = list(logs_collection.find({}, {"_id": 0}))  
        return jsonify({"data": logs, "count": len(logs)}), 200
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route('/send-mail', methods=['POST'])
def send_mail():
    log_data = {}

    try:
        data = request.get_json() if request.is_json else request.form

        sender_email = data.get("email")
        sender_password = data.get("password")
        subject = data.get("subject", "")
        recipients = data.get("recipient", "")
        body = data.get("body", "")
        cc = data.get("cc", "")
        bcc = data.get("bcc", "")

        recipients_list = [r.strip() for r in recipients.split(",")] if recipients else []
        cc_list = [c.strip() for c in cc.split(",")] if cc else []
        bcc_list = [b.strip() for b in bcc.split(",")] if bcc else []

        if not sender_email or not sender_password or not recipients_list:
            return jsonify({"error": "email, password and recipient are required"}), 400

        msg = MIMEMultipart()
        msg["From"] = sender_email
        msg["To"] = ", ".join(recipients_list)
        msg["Cc"] = ", ".join(cc_list)
        msg["Subject"] = subject
        msg.attach(MIMEText(body, "plain"))

        all_recipients = recipients_list + cc_list + bcc_list

        with smtplib.SMTP("smtp.gmail.com", 587) as smtp:
            smtp.starttls()
            smtp.login(sender_email, sender_password)
            smtp.sendmail(sender_email, all_recipients, msg.as_string())

        # Log success
        log_data = {
            "sender": sender_email,
            "recipients": recipients_list,
            "cc": cc_list,
            "bcc": bcc_list,
            "subject": subject,
            "body": body,
            "status": "success",
            "timestamp": datetime.utcnow()
        }
        logs_collection.insert_one(log_data)

        return jsonify({"message": "Email sent successfully"}), 200

    except Exception as e:
        log_data["status"] = "error"
        log_data["error"] = str(e)
        log_data["timestamp"] = datetime.utcnow()
        logs_collection.insert_one(log_data)

        return jsonify({"error": str(e)}), 500


if __name__ == "__main__":
    app.run(debug=True)
