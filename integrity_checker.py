import hashlib
import json
import os
import re
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from email.mime.base import MIMEBase
from email import encoders
import requests
from datetime import datetime

# Configuration
SENDER_EMAIL = "ashajyothigouni@gmail.com"
SENDER_PASSWORD = "ryhi cope dtvc mcjx"  # Replace with your actual password
ADMIN_EMAIL = "ashajyothigouni@gmail.com"
LOG_FILE = "tampering_report.txt"
DATABASE_FILE = "database.json"

# --- Helper Functions ---

def is_valid_email(email):
    """Check if the provided email address is valid."""
    pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
    return re.match(pattern, email) is not None

def get_ip_address():
    """Fetch the public IP address."""
    response = requests.get("https://api.ipify.org?format=json")
    return response.json()["ip"]

def get_location(ip):
    """Retrieve location data for a given IP."""
    response = requests.get(f"https://ipinfo.io/{ip}/json")
    data = response.json()
    return {
        "ip": data.get("ip", "Unknown"),
        "city": data.get("city", "Unknown"),
        "region": data.get("region", "Unknown"),
        "country": data.get("country", "Unknown"),
        "org": data.get("org", "Unknown")
    }

def send_email(subject, body, recipient, attachment_path=None):
    """Send an email with the specified subject, body, and optional attachment."""
    msg = MIMEMultipart()
    msg["From"] = SENDER_EMAIL
    msg["To"] = recipient
    msg["Subject"] = subject
    msg.attach(MIMEText(body, "plain"))

    # Attach a file if provided
    if attachment_path:
        try:
            with open(attachment_path, "rb") as attachment:
                part = MIMEBase("application", "octet-stream")
                part.set_payload(attachment.read())
            encoders.encode_base64(part)
            part.add_header(
                "Content-Disposition",
                f"attachment; filename= {os.path.basename(attachment_path)}",
            )
            msg.attach(part)
        except Exception as e:
            print(f"Error attaching file: {e}")  # Debugging

    try:
        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(SENDER_EMAIL, SENDER_PASSWORD)
            server.send_message(msg)
    except Exception as e:
        print(f"Error sending email: {e}")  # Debugging

def log_tampering(file_path, ip, user_email, location_info):
    """Log tampering information to a file."""
    log_entry = (
        f"Tampering detected!\n"
        f"File: {file_path}\n"
        f"IP: {ip}\n"
        f"User: {user_email}\n"
        f"Location: {location_info}\n"
        f"Time: {datetime.now()}\n"
        "---------------------------------\n"
    )
    
    with open(LOG_FILE, 'a', encoding="utf-8") as log_file:
        log_file.write(log_entry)

def load_database():
    """Load the JSON database or initialize it."""
    if not os.path.exists(DATABASE_FILE):
        with open(DATABASE_FILE, 'w') as f:
            json.dump({"files": {}}, f)
    with open(DATABASE_FILE, 'r') as f:
        return json.load(f)

def save_database(db):
    """Save the database to the JSON file."""
    with open(DATABASE_FILE, 'w') as f:
        json.dump(db, f, indent=4)

def compute_hash(file_path):
    """Compute the SHA-256 hash of the given file."""
    with open(file_path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()

# --- Core Functions ---

def add_file(file_path, user_email):
    """Add a file to the database with a whitelisted user."""
    db = load_database()
    file_hash = compute_hash(file_path)
    db["files"][file_path] = {
        "hash": file_hash,
        "whitelisted_users": [user_email],
        "tampering_attempts": {}  # Track tampering attempts for users
    }
    save_database(db)
    messagebox.showinfo("Success", f"File added with whitelisted user: {user_email}")

def verify_file(file_path):
    """Verify the integrity of a file."""
    db = load_database()
    ip = get_ip_address()
    user_email = email_entry.get().strip().lower()  # Normalize email input

    # Check if the email is valid
    if not is_valid_email(user_email):
        location_info = get_location(ip)
        unauthorized_report_path = generate_unauthorized_report(ip, user_email, location_info)
        
        send_email(
            "Unauthorized Access Attempt",
            f"An unauthorized access attempt was detected from IP: {ip}.\n"
            f"Attempted by: {user_email}\n"
            f"Location: {location_info['city']}, {location_info['region']}, {location_info['country']}\n"
            f"Organization: {location_info['org']}",
            ADMIN_EMAIL,
            attachment_path=unauthorized_report_path
        )
        messagebox.showerror("Blocked", "Invalid email address. Access denied.")
        return

    file_info = db["files"].get(file_path)
    if not file_info:
        messagebox.showerror("Error", "File not found in the database.")
        return

    whitelisted_users = [user.lower() for user in file_info["whitelisted_users"]]  # Normalize case
    current_hash = compute_hash(file_path)
    location_info = get_location(ip)

    if user_email not in whitelisted_users:
        # Unauthorized user detected
        unauthorized_report_path = generate_unauthorized_report(ip, user_email, location_info)

        send_email(
            "Unauthorized Access Alert",
            f"Unauthorized user {user_email} (IP: {ip}) tried to access {file_path}.\n"
            f"Location: {location_info['city']}, {location_info['region']}, {location_info['country']}.\n"
            f"Organization: {location_info['org']}",
            ADMIN_EMAIL,
            attachment_path=unauthorized_report_path
        )
        messagebox.showerror("Blocked", "You are not authorized to access this file.")
        return

    if file_info["hash"] != current_hash:
        # Tampering detected by an authorized user
        log_tampering(file_path, ip, user_email, location_info)

        # Increment tampering attempt count for the user
        if user_email not in file_info["tampering_attempts"]:
            file_info["tampering_attempts"][user_email] = 0
        file_info["tampering_attempts"][user_email] += 1

        # Check for a threshold of tampering attempts to send a report
        if file_info["tampering_attempts"][user_email] % 3 == 0:  # Change 3 to any threshold you want
            send_tampering_report(file_info["tampering_attempts"], file_path)

        send_email(
            "Tampering Alert",
            f"File: {file_path} has been tampered with by {user_email}.\n"
            f"IP: {ip}\n"
            f"Location: {location_info['city']}, {location_info['region']}, {location_info['country']}\n"
            f"Organization: {location_info['org']}",
            ADMIN_EMAIL
        )
        messagebox.showwarning("Tampering Detected", "Tampering detected! Alert sent to admin.")
    else:
        messagebox.showinfo("Verified", "File integrity verified. No tampering detected.")

def generate_unauthorized_report(ip, user_email, location_info):
    """Generate a report for unauthorized access attempts."""
    report_path = "unauthorized_access_report.txt"
    with open(report_path, "w", encoding="utf-8") as report_file:  # Specify UTF-8 encoding here
        report_file.write(f"Unauthorized Access Report\n")
        report_file.write(f"Attempted by: {user_email}\n")
        report_file.write(f"IP Address: {ip}\n")
        report_file.write(f"Location: {location_info['city']}, {location_info['region']}, {location_info['country']}\n")
        report_file.write(f"Organization: {location_info['org']}\n")
        report_file.write(f"Time: {datetime.now()}\n")
    return report_path


def send_tampering_report(tampering_attempts, file_path):
    """Send a report of tampering attempts to the admin."""
    report_path = "tampering_attempt_report.txt"
    try:
        with open(report_path, "w") as report_file:
            report_file.write(f"Tampering Report for file: {file_path}\n\n")
            for user, attempts in tampering_attempts.items():
                report_file.write(f"User: {user} - Tampering Attempts: {attempts}\n")
                
        # Ensure to send the report via email
        send_email(
            "Tampering Attempt Report",
            "Please find the tampering attempt report attached.",
            ADMIN_EMAIL,
            report_path
        )
    except Exception as e:
        print(f"Error generating/sending tampering report: {e}")  # Debugging

def select_file(action):
    """Open a file dialog and perform the specified action."""
    file_path = filedialog.askopenfilename()
    if not file_path:
        return

    if action == 'add':
        user_email = email_entry.get().strip()
        if not user_email:
            messagebox.showerror("Error", "Please enter a valid email address.")
            return
        add_file(file_path, user_email)
    elif action == 'verify':
        verify_file(file_path)

# --- GUI Setup ---

root = tk.Tk()
root.title("Integrity Checker")
root.geometry("500x300")

frame = ttk.Frame(root, padding="10")
frame.pack(pady=20)

email_label = ttk.Label(frame, text="User Email:")
email_label.grid(row=0, column=0, padx=5, pady=5)

email_entry = ttk.Entry(frame, width=30)
email_entry.grid(row=0, column=1, padx=5, pady=5)

add_button = ttk.Button(frame, text="Add File", command=lambda: select_file('add'))
add_button.grid(row=1, column=0, padx=5, pady=5)

verify_button = ttk.Button(frame, text="Verify File", command=lambda: select_file('verify'))
verify_button.grid(row=1, column=1, padx=5, pady=5)

root.mainloop()