'''from flask import Flask, request
import csv
import os
from datetime import datetime

app = Flask(__name__)

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"

# Ensure directories exist
os.makedirs("server/logs", exist_ok=True)

# Check if IP is blocked
def is_ip_blocked(ip):
    try:
        if not os.path.exists(BLOCKLIST_PATH):
            return False
        with open(BLOCKLIST_PATH) as f:
            lines = f.read().splitlines()
            clean_lines = [line.strip() for line in lines if line.strip()]
            return ip in clean_lines
    except Exception as e:
        print(f"[ERROR] Blocklist check failed: {e}")
        return False

@app.route('/login', methods=['POST'])
def login():
    # Use X-Forwarded-For header to simulate attacker IPs if present
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)

    if is_ip_blocked(ip):
        return "Access Denied (IP Blocked)", 403

    username = request.form.get("username")
    password = request.form.get("password")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Log login attempt
    with open(LOG_PATH, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([ip, username, password, timestamp])

    return "Login received"

if __name__ == '__main__':
    # Run Flask server on all interfaces
    app.run(host='0.0.0.0', port=5000)
from flask import Flask, request
import csv
import os
from datetime import datetime

app = Flask(__name__)

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"

# Ensure directories exist
os.makedirs("server/logs", exist_ok=True)
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)

# Check if IP is blocked (reads file fresh every call)
def is_ip_blocked(ip):
    ip = str(ip).strip()
    try:
        if not os.path.exists(BLOCKLIST_PATH):
            return False
        with open(BLOCKLIST_PATH) as f:
            lines = f.read().splitlines()
            clean_lines = [line.strip() for line in lines if line.strip()]
            # Debug print (can remove later)
            # print(f"[DEBUG] Checking {ip} in blocklist {clean_lines}")
            return ip in clean_lines
    except Exception as e:
        print(f"[ERROR] Blocklist check failed: {e}")
        return False

@app.route('/login', methods=['POST'])
def login():
    # Use X-Forwarded-For header to simulate attacker IPs if present, else remote_addr
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    ip = str(ip).strip()

    # Log login attempt (always log so IDS can analyze)
    username = request.form.get("username")
    password = request.form.get("password")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Ensure log file exists and header-free write
    with open(LOG_PATH, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([ip, username, password, timestamp])

    # Respond 403 if blocked, else 200
    if is_ip_blocked(ip):
        return "Access Denied (IP Blocked)", 403

    return "Login received", 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
from flask import Flask, request, jsonify
import csv
import os
from datetime import datetime

app = Flask(__name__)

LOG_PATH = "server/logs/login_attempts.csv"
os.makedirs("server/logs", exist_ok=True)

@app.route("/login", methods=["POST"])
def login():
    username = request.form.get("username")
    password = request.form.get("password")
    ip = request.headers.get('X-Forwarded-For', request.remote_addr)
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Dummy check (always fail to simulate brute force detection)
    success = (username == "admin" and password == "password")

    # Log attempt for IDS
    with open(LOG_PATH, "a", newline="") as f:
        writer = csv.writer(f)
        writer.writerow([ip, username, password, timestamp])

    if success:
        return jsonify({"message": "✅ Login successful"}), 200
    else:
        return jsonify({"message": "❌ Login failed"}), 401

if __name__ == "__main__":
    app.run(port=5000, debug=True)
from flask import Flask, request
import csv
import os
from datetime import datetime

app = Flask(__name__)

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"

os.makedirs("server/logs", exist_ok=True)
os.makedirs("defender", exist_ok=True)

def is_ip_blocked(ip):
    if not os.path.exists(BLOCKLIST_PATH):
        return False
    with open(BLOCKLIST_PATH) as f:
        return ip in [line.strip() for line in f.read().splitlines() if line.strip()]

@app.route('/login', methods=['POST'])
def login():
    ip = request.remote_addr
    username = request.form.get("username")
    password = request.form.get("password")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Log attempt
    with open(LOG_PATH, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([ip, username, password, timestamp])

    # Return 403 if IP is blocked
    if is_ip_blocked(ip):
        return "Access Denied (IP Blocked)", 403

    return "Login received", 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)'''
from flask import Flask, request
import csv
import os
from datetime import datetime

app = Flask(__name__)

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"

# Ensure directories & files exist
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)
os.makedirs(AUDIT_DIR, exist_ok=True)
open(BLOCKLIST_PATH, "a").close()

def is_ip_blocked(ip):
    try:
        if not os.path.exists(BLOCKLIST_PATH):
            return False
        with open(BLOCKLIST_PATH) as f:
            lines = [line.strip() for line in f if line.strip()]
            return ip in lines
    except Exception as e:
        print(f"[ERROR] Blocklist check failed: {e}")
        return False

@app.route('/login', methods=['POST'])
def login():
    # Support proxy headers; fallback to remote_addr
    ip = request.headers.get("X-Forwarded-For", request.remote_addr).split(',')[0].strip()
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    # Log the attempt
    os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
    with open(LOG_PATH, 'a', newline='') as f:
        writer = csv.writer(f)
        writer.writerow([ip, username, password, timestamp])

    # Blocked?
    if is_ip_blocked(ip):
        return "Access Denied (IP Blocked)", 403

    return "Login received", 200

if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
