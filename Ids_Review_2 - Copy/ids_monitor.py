'''import os
import time
import json
import numpy as np
import pandas as pd
import joblib
from tensorflow.keras.models import load_model
from datetime import datetime

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"

LE_USER_PATH = "defender/model/le_user.pkl"
LE_PASS_PATH = "defender/model/le_pass.pkl"
SCALER_PATH = "defender/model/scaler.pkl"

os.makedirs(AUDIT_DIR, exist_ok=True)
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)

model = load_model(MODEL_PATH)
le_user = joblib.load(LE_USER_PATH)
le_pass = joblib.load(LE_PASS_PATH)
scaler = joblib.load(SCALER_PATH)

seen_rows = 0
THRESHOLD = 0.65
_prev_block_count = None

def read_blocklist():
    if not os.path.exists(BLOCKLIST_PATH):
        return []
    with open(BLOCKLIST_PATH, "r") as f:
        return [line.strip() for line in f.read().splitlines() if line.strip()]

def block_ip(ip):
    ip = str(ip).strip()
    blocked = read_blocklist()
    if ip in blocked:
        return False
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")
    print(f"[BLOCKED] {ip}")
    return True

def log_audit(ip, record):
    filepath = os.path.join(AUDIT_DIR, f"{ip.replace('.', '_')}.json")
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            data = json.load(f)
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def safe_label_encode(value, le):
    try:
        return int(le.transform([value])[0])
    except:
        return int(len(le.classes_))

def prepare_features(uname_enc, pass_enc, timestamp_s):
    arr = np.array([[float(uname_enc), float(pass_enc), float(timestamp_s)]])
    scaled = scaler.transform(arr)
    return scaled.reshape((1, 1, scaled.shape[1]))

print("🚀 IDS monitor started...")

while True:
    try:
        blocked = read_blocklist()
        block_count = len(blocked)
        if _prev_block_count is None:
            _prev_block_count = block_count
        else:
            if block_count < _prev_block_count:
                print("[INFO] Blocklist decreased (unblock detected). Resetting seen_rows.")
                seen_rows = 0
            _prev_block_count = block_count

        if not os.path.exists(LOG_PATH):
            time.sleep(1)
            continue

        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:].copy()
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            ip = str(row['ip']).strip()
            if ip in blocked:
                continue

            uname_enc = safe_label_encode(row['username'], le_user)
            pass_enc = safe_label_encode(row['password'], le_pass)

            ts = pd.to_datetime(row['timestamp'], errors='coerce')
            if pd.isna(ts):
                continue
            time_enc = float(ts.timestamp())

            features_scaled = prepare_features(uname_enc, pass_enc, time_enc)
            prob = float(model.predict(features_scaled, verbose=0)[0][0])
            print(f"[DEBUG] {ip} → Prediction Score: {prob:.4f}")

            if prob > THRESHOLD:
                added = block_ip(ip)
                audit = {
                    "ip": ip,
                    "username": row['username'],
                    "password": row['password'],
                    "timestamp": row['timestamp'],
                    "score": round(prob, 4),
                    "action": "BLOCKED"
                }
                log_audit(ip, audit)

        time.sleep(1)

    except KeyboardInterrupt:
        print("🛑 IDS monitor stopped.")
        break
    except Exception as e:
        print("Error in IDS monitor:", e)
        time.sleep(1)
import pandas as pd
import numpy as np
import os
import time
import json
from datetime import datetime
import joblib
from tensorflow.keras.models import load_model

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"

os.makedirs(AUDIT_DIR, exist_ok=True)
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)

model = load_model(MODEL_PATH)
le_user = joblib.load("defender/model/le_user.pkl")
le_pass = joblib.load("defender/model/le_pass.pkl")
scaler = joblib.load("defender/model/scaler.pkl")

seen_rows = 0
THRESHOLD = 0.65

def block_ip(ip):
    ip = ip.strip()
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")
    print(f"[BLOCKED] {ip}")

def log_audit(ip, record):
    filepath = os.path.join(AUDIT_DIR, f"{ip.replace('.', '_')}.json")
    if os.path.exists(filepath):
        with open(filepath) as f:
            data = json.load(f)
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def safe_label_encode(value, le):
    try:
        return int(le.transform([value])[0])
    except:
        return len(le.classes_)

while True:
    try:
        if not os.path.exists(LOG_PATH):
            time.sleep(1)
            continue

        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:]
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            ip = row['ip']
            # Skip already blocked IPs
            if os.path.exists(BLOCKLIST_PATH):
                with open(BLOCKLIST_PATH) as f:
                    blocked = [l.strip() for l in f.readlines()]
                if ip in blocked:
                    continue

            # Encode features
            uname_enc = safe_label_encode(row['username'], le_user)
            pass_enc = safe_label_encode(row['password'], le_pass)
            try:
                ts = pd.to_datetime(row['timestamp'], errors='coerce')
                if pd.isna(ts):
                    continue
                time_enc = float(ts.timestamp())
            except:
                continue

            features = np.array([[uname_enc, pass_enc, time_enc]])
            features_scaled = scaler.transform(features).reshape((1, 1, 3))
            prob = float(model.predict(features_scaled, verbose=0)[0][0])
            print(f"[DEBUG] {ip} → Prediction: {prob:.2f}")

            if prob > THRESHOLD:
                block_ip(ip)
                log_audit(ip, {
                    "ip": ip,
                    "username": row['username'],
                    "password": row['password'],
                    "timestamp": row['timestamp'],
                    "score": round(prob, 3),
                    "action": "BLOCKED"
                })

        time.sleep(2)

    except Exception as e:
        print("Error:", e)
        time.sleep(2)
import pandas as pd
import joblib
import os
import time
import json
import numpy as np
from datetime import datetime
from tensorflow.keras.models import load_model

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"

os.makedirs(AUDIT_DIR, exist_ok=True)

model = load_model(MODEL_PATH)
le_user = joblib.load("defender/model/le_user.pkl")
le_pass = joblib.load("defender/model/le_pass.pkl")
scaler = joblib.load("defender/model/scaler.pkl")

seen_rows = 0
THRESHOLD = 0.65

def block_ip(ip):
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")

def log_audit(ip, record):
    filepath = f"{AUDIT_DIR}/{ip.replace('.', '_')}.json"
    if os.path.exists(filepath):
        with open(filepath) as f:
            data = json.load(f)
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

while True:
    try:
        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:]
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            # Encode username and password
            try:
                uname = le_user.transform([row['username']])[0]
                pword = le_pass.transform([row['password']])[0]
            except:
                continue

            # Convert timestamp safely
            try:
                timestamp = pd.to_datetime(row['timestamp'], errors='coerce')
                if pd.isna(timestamp):
                    continue
                time_enc = timestamp.timestamp()
            except Exception:
                continue

            # Prepare features and make prediction
            features = np.array([[uname, pword, time_enc]])
            features_scaled = scaler.transform(features).reshape((1, 1, 3))
            prob = model.predict(features_scaled, verbose=0)[0][0]

            print(f"[DEBUG] {row['ip']} → Prediction Score: {prob:.4f}")

            prediction = int(prob > THRESHOLD)

            # Block IP only if prediction is positive and not already blocked
            if prediction == 1:
                with open(BLOCKLIST_PATH) as f:
                    blocked = f.read().splitlines()
                if row['ip'] not in blocked:
                    print(f"⚠️ Intrusion detected from IP: {row['ip']} with prob {prob:.2f}")
                    block_ip(row['ip'])

                    log = {
                        "ip": row["ip"],
                        "username": row["username"],
                        "password": row["password"],
                        "timestamp": row["timestamp"],
                        "score": round(float(prob), 3),
                        "action": "BLOCKED"
                    }
                    log_audit(row["ip"], log)

    except Exception as e:
        print("Error:", e)

    time.sleep(2)
# ids_monitor.py (Updated with fix)
import os
import time
import json
import numpy as np
import pandas as pd
import joblib
from tensorflow.keras.models import load_model
from datetime import datetime

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"

LE_USER_PATH = "defender/model/le_user.pkl"
LE_PASS_PATH = "defender/model/le_pass.pkl"
SCALER_PATH = "defender/model/scaler.pkl"

os.makedirs(AUDIT_DIR, exist_ok=True)
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)

if not all(os.path.exists(p) for p in [MODEL_PATH, LE_USER_PATH, LE_PASS_PATH, SCALER_PATH]):
    print("❌ Error: Missing one or more model files. Please run train_lstm_model.py first.")
    exit()

model = load_model(MODEL_PATH)
le_user = joblib.load(LE_USER_PATH)
le_pass = joblib.load(LE_PASS_PATH)
scaler = joblib.load(SCALER_PATH)

seen_rows = 0
THRESHOLD = 0.65
_prev_block_count = None # Add this variable to track previous blocklist size

def read_blocklist():
    if not os.path.exists(BLOCKLIST_PATH):
        return []
    with open(BLOCKLIST_PATH, "r") as f:
        return [line.strip() for line in f.read().splitlines() if line.strip()]

def block_ip(ip):
    ip = str(ip).strip()
    blocked = read_blocklist()
    if ip in blocked:
        return False
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")
    print(f"[BLOCKED] {ip}")
    return True

def log_audit(ip, record):
    filepath = os.path.join(AUDIT_DIR, f"{ip.replace('.', '_')}.json")
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            data = json.load(f)
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def safe_label_encode(value, le):
    try:
        return int(le.transform([value])[0])
    except:
        return int(len(le.classes_))

def prepare_features(uname_enc, pass_enc, timestamp_s):
    arr = np.array([[float(uname_enc), float(pass_enc), float(timestamp_s)]])
    scaled = scaler.transform(arr)
    return scaled.reshape((1, 1, scaled.shape[1]))

print("🚀 IDS monitor started...")

while True:
    try:
        blocked = read_blocklist()
        block_count = len(blocked)
        if _prev_block_count is None:
            _prev_block_count = block_count
        else:
            # Detect unblock action by checking if the blocklist size has decreased
            if block_count < _prev_block_count:
                print("[INFO] Blocklist decreased (unblock detected). Resetting seen_rows.")
                seen_rows = 0
            _prev_block_count = block_count

        if not os.path.exists(LOG_PATH):
            time.sleep(1)
            continue

        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:].copy()
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            ip = str(row['ip']).strip()
            if ip in blocked:
                continue

            uname_enc = safe_label_encode(row['username'], le_user)
            pass_enc = safe_label_encode(row['password'], le_pass)

            ts = pd.to_datetime(row['timestamp'], errors='coerce')
            if pd.isna(ts):
                continue
            time_enc = float(ts.timestamp())

            features_scaled = prepare_features(uname_enc, pass_enc, time_enc)
            prob = float(model.predict(features_scaled, verbose=0)[0][0])
            print(f"[DEBUG] {ip} → Prediction Score: {prob:.4f}")

            if prob > THRESHOLD:
                added = block_ip(ip)
                if added:
                    audit = {
                        "ip": ip,
                        "username": row['username'],
                        "password": row['password'],
                        "timestamp": row['timestamp'],
                        "score": round(prob, 4),
                        "action": "BLOCKED"
                    }
                    log_audit(ip, audit)
        
        time.sleep(1)

    except KeyboardInterrupt:
        print("🛑 IDS monitor stopped.")
        break
    except Exception as e:
        print("Error in IDS monitor:", e)
        time.sleep(1)
import pandas as pd
import joblib
import os
import time
import json
import numpy as np
from datetime import datetime
from tensorflow.keras.models import load_model

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"

os.makedirs(AUDIT_DIR, exist_ok=True)

model = load_model(MODEL_PATH)
le_user = joblib.load("defender/model/le_user.pkl")
le_pass = joblib.load("defender/model/le_pass.pkl")
scaler = joblib.load("defender/model/scaler.pkl")

seen_rows = 0
THRESHOLD = 0.65

def block_ip(ip):
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")

def log_audit(ip, record):
    filepath = f"{AUDIT_DIR}/{ip.replace('.', '_')}.json"
    if os.path.exists(filepath):
        with open(filepath) as f:
            data = json.load(f)
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

while True:
    try:
        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:]
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            # Encode username and password
            try:
                uname = le_user.transform([row['username']])[0]
                pword = le_pass.transform([row['password']])[0]
            except:
                continue

            # Convert timestamp safely
            try:
                timestamp = pd.to_datetime(row['timestamp'], errors='coerce')
                if pd.isna(timestamp):
                    continue
                time_enc = timestamp.timestamp()
            except Exception:
                continue

            # Prepare features and make prediction
            features = np.array([[uname, pword, time_enc]])
            features_scaled = scaler.transform(features).reshape((1, 1, 3))
            prob = model.predict(features_scaled, verbose=0)[0][0]

            print(f"[DEBUG] {row['ip']} → Prediction Score: {prob:.4f}")

            prediction = int(prob > THRESHOLD)

            # Block IP only if prediction is positive and not already blocked
            if prediction == 1:
                with open(BLOCKLIST_PATH) as f:
                    blocked = f.read().splitlines()
                if row['ip'] not in blocked:
                    print(f"⚠️ Intrusion detected from IP: {row['ip']} with prob {prob:.2f}")
                    block_ip(row['ip'])

                    log = {
                        "ip": row["ip"],
                        "username": row["username"],
                        "password": row["password"],
                        "timestamp": row["timestamp"],
                        "score": round(float(prob), 3),
                        "action": "BLOCKED"
                    }
                    log_audit(row["ip"], log)

    except Exception as e:
        print("Error:", e)

    time.sleep(2)
import pandas as pd
import joblib
import os
import time
import json
import numpy as np
from datetime import datetime
from tensorflow.keras.models import load_model

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"

os.makedirs(AUDIT_DIR, exist_ok=True)

model = load_model(MODEL_PATH)
le_user = joblib.load("defender/model/le_user.pkl")
le_pass = joblib.load("defender/model/le_pass.pkl")
scaler = joblib.load("defender/model/scaler.pkl")

seen_rows = 0
THRESHOLD = 0.65

def block_ip(ip):
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")

def log_audit(ip, record):
    filepath = f"{AUDIT_DIR}/{ip.replace('.', '_')}.json"
    if os.path.exists(filepath):
        with open(filepath) as f:
            data = json.load(f)
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

while True:
    try:
        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:]
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            # Encode username and password
            try:
                uname = le_user.transform([row['username']])[0]
                pword = le_pass.transform([row['password']])[0]
            except:
                continue

            # Convert timestamp safely
            try:
                timestamp = pd.to_datetime(row['timestamp'], errors='coerce')
                if pd.isna(timestamp):
                    continue
                time_enc = timestamp.timestamp()
            except Exception:
                continue

            # Prepare features and make prediction
            features = np.array([[uname, pword, time_enc]])
            features_scaled = scaler.transform(features).reshape((1, 1, 3))
            prob = model.predict(features_scaled, verbose=0)[0][0]

            print(f"[DEBUG] {row['ip']} → Prediction Score: {prob:.4f}")

            prediction = int(prob > THRESHOLD)

            # Block IP only if prediction is positive and not already blocked
            if prediction == 1:
                with open(BLOCKLIST_PATH) as f:
                    blocked = f.read().splitlines()
                if row['ip'] not in blocked:
                    print(f"⚠️ Intrusion detected from IP: {row['ip']} with prob {prob:.2f}")
                    block_ip(row['ip'])

                    log = {
                        "ip": row["ip"],
                        "username": row["username"],
                        "password": row["password"],
                        "timestamp": row["timestamp"],
                        "score": round(float(prob), 3),
                        "action": "BLOCKED"
                    }
                    log_audit(row["ip"], log)

    except Exception as e:
        print("Error:", e)

    time.sleep(2)
import pandas as pd
import joblib
import os
import time
import json
import numpy as np
from datetime import datetime
from tensorflow.keras.models import load_model

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"
MODEL_DIR = "defender/model"

os.makedirs(AUDIT_DIR, exist_ok=True)
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)
open(BLOCKLIST_PATH, "a").close()

# Load model + preprocessors (fail fast with clear message)
try:
    model = load_model(MODEL_PATH)
    le_user = joblib.load(os.path.join(MODEL_DIR, "le_user.pkl"))
    le_pass = joblib.load(os.path.join(MODEL_DIR, "le_pass.pkl"))
    scaler = joblib.load(os.path.join(MODEL_DIR, "scaler.pkl"))
except Exception as e:
    print("[FATAL] Could not load model or preprocessors:", e)
    raise SystemExit(1)

seen_rows = 0
THRESHOLD = 0.65

def block_ip(ip):
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")

def log_audit(ip, record):
    filepath = f"{AUDIT_DIR}/{ip.replace('.', '_')}.json"
    if os.path.exists(filepath):
        try:
            with open(filepath) as f:
                data = json.load(f)
        except Exception:
            data = []
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def safe_encode(le, value):
    """Return an integer encoding for value. If unseen, map to '<UNK>' if present,
       otherwise return a stable fallback index."""
    value = str(value)
    if value in le.classes_:
        return int(le.transform([value])[0])
    if '<UNK>' in le.classes_:
        return int(le.transform(['<UNK>'])[0])
    # fallback: return last index (not ideal but avoids transform errors)
    return len(le.classes_)

while True:
    try:
        if not os.path.exists(LOG_PATH):
            time.sleep(1)
            continue

        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:].copy()
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            # safe encoding
            try:
                uname = safe_encode(le_user, row['username'])
                pword = safe_encode(le_pass, row['password'])
            except Exception as e:
                print("[WARN] encoder error:", e)
                continue

            # safe timestamp
            try:
                ts = pd.to_datetime(row['timestamp'], errors='coerce')
                if pd.isna(ts):
                    continue
                time_enc = float(ts.timestamp())
            except Exception as e:
                print("[WARN] timestamp parse failed:", e)
                continue

            features = np.array([[uname, pword, time_enc]], dtype=float)
            try:
                features_scaled = scaler.transform(features).reshape((1, 1, 3))
            except Exception as e:
                print("[ERROR] scaler.transform failed:", e)
                continue

            prob = float(model.predict(features_scaled, verbose=0)[0][0])
            print(f"[DEBUG] {row['ip']} → Prediction Score: {prob:.4f}")

            if prob > THRESHOLD:
                blocked = []
                if os.path.exists(BLOCKLIST_PATH):
                    with open(BLOCKLIST_PATH) as f:
                        blocked = [l.strip() for l in f if l.strip()]
                if row['ip'] not in blocked:
                    print(f"⚠️ Intrusion detected from IP: {row['ip']} with prob {prob:.2f}")
                    block_ip(row['ip'])
                    log = {
                        "ip": row["ip"],
                        "username": row["username"],
                        "password": row["password"],
                        "timestamp": row["timestamp"],
                        "score": round(prob, 3),
                        "action": "BLOCKED"
                    }
                    log_audit(row["ip"], log)

    except Exception as e:
        print("Error in monitor loop:", e)

    time.sleep(2)'''
#Version 2(Gemini tries something)
import os
import time
import json
import numpy as np
import pandas as pd
import joblib
from tensorflow.keras.models import load_model
from datetime import datetime

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"
MODEL_PATH = "defender/model/lstm_model.h5"

LE_USER_PATH = "defender/model/le_user.pkl"
LE_PASS_PATH = "defender/model/le_pass.pkl"
SCALER_PATH = "defender/model/scaler.pkl"

# --- NEW PARAMETER: MUST MATCH train_lstm_model.py ---
TIMESTEPS = 5
# ---------------------------------------------------

os.makedirs(AUDIT_DIR, exist_ok=True)
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)

try:
    model = load_model(MODEL_PATH)
    le_user = joblib.load(LE_USER_PATH)
    le_pass = joblib.load(LE_PASS_PATH)
    scaler = joblib.load(SCALER_PATH)
except Exception as e:
    print(f"[FATAL] Could not load model or preprocessors: {e}")
    raise SystemExit(1)

seen_rows = 0
THRESHOLD = 0.65
_prev_block_count = None
ip_history = {} # Stores the list of last TIMESTEPS features for each IP

def read_blocklist():
    if not os.path.exists(BLOCKLIST_PATH):
        return []
    with open(BLOCKLIST_PATH, "r") as f:
        return [line.strip() for line in f.read().splitlines() if line.strip()]

def block_ip(ip):
    ip = str(ip).strip()
    blocked = read_blocklist()
    if ip in blocked:
        return False
    with open(BLOCKLIST_PATH, "a") as f:
        f.write(ip + "\n")
    print(f"[BLOCKED] {ip}")
    return True

def log_audit(ip, record):
    filepath = os.path.join(AUDIT_DIR, f"{ip.replace('.', '_')}.json")
    if os.path.exists(filepath):
        with open(filepath, "r") as f:
            data = json.load(f)
    else:
        data = []
    data.append(record)
    with open(filepath, "w") as f:
        json.dump(data, f, indent=2)

def safe_label_encode(value, le):
    """Encodes a value, using the '<UNK>' class if the value is unseen."""
    value = str(value)
    if value in le.classes_:
        return int(le.transform([value])[0])
    if '<UNK>' in le.classes_:
        return int(le.transform(['<UNK>'])[0])
    # Fallback to the last index
    return len(le.classes_)

def prepare_features_sequence(features_sequence):
    """Scales and reshapes the sequence for the LSTM model."""
    arr = np.array(features_sequence, dtype=float)
    scaled = scaler.transform(arr)
    # Reshape to (1, TIMESTEPS, 3)
    return scaled.reshape((1, scaled.shape[0], scaled.shape[1]))

print("🚀 IDS monitor started...")

while True:
    try:
        blocked = read_blocklist()
        block_count = len(blocked)
        if _prev_block_count is None or block_count < _prev_block_count:
            if _prev_block_count is not None:
                print("[INFO] Blocklist changed (unblock detected). Resetting seen_rows.")
            seen_rows = 0
            _prev_block_count = block_count
        _prev_block_count = block_count

        if not os.path.exists(LOG_PATH):
            time.sleep(1)
            continue

        df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
        new_df = df.iloc[seen_rows:].copy()
        seen_rows = len(df)

        for _, row in new_df.iterrows():
            ip = str(row['ip']).strip()
            
            # 1. Skip if already blocked
            if ip in blocked:
                continue

            # 2. Encode and prepare features for the current attempt
            uname_enc = safe_label_encode(row['username'], le_user)
            pass_enc = safe_label_encode(row['password'], le_pass)

            ts = pd.to_datetime(row['timestamp'], errors='coerce')
            if pd.isna(ts): continue
            time_enc = float(ts.timestamp())
            
            current_features = [uname_enc, pass_enc, time_enc]

            # 3. Update IP history buffer
            if ip not in ip_history:
                ip_history[ip] = []
            
            ip_history[ip].append(current_features)
            
            # Maintain the buffer size
            if len(ip_history[ip]) > TIMESTEPS:
                ip_history[ip].pop(0)

            # 4. Only predict if we have enough sequence data
            if len(ip_history[ip]) < TIMESTEPS:
                print(f"[DEBUG] {ip} → Buffering attempt ({len(ip_history[ip])}/{TIMESTEPS}).")
                continue # Skip prediction until buffer is full

            # 5. Predict using the full sequence
            features_scaled_sequence = prepare_features_sequence(ip_history[ip])
            prob = float(model.predict(features_scaled_sequence, verbose=0)[0][0])
            print(f"[DEBUG] {ip} → Prediction Score: {prob:.4f}")

            if prob > THRESHOLD:
                # 6. Block if necessary
                added = block_ip(ip)
                if added:
                    audit = {
                        "ip": ip,
                        "username": row['username'],
                        "password": row['password'],
                        "timestamp": row['timestamp'],
                        "score": round(prob, 4),
                        "action": "BLOCKED",
                        "sequence_length": TIMESTEPS
                    }
                    log_audit(ip, audit)
        
        time.sleep(1)

    except KeyboardInterrupt:
        print("🛑 IDS monitor stopped.")
        break
    except Exception as e:
        print(f"Error in IDS monitor loop: {e}")
        time.sleep(1)