'''import streamlit as st
import pandas as pd
import os
import json
import matplotlib.pyplot as plt

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"

st.title("🔐 Enhanced IDS Dashboard")

# ---------------- Login Attempts ----------------
st.header("📄 Recent Login Attempts")
if os.path.exists(LOG_PATH):
    df = pd.read_csv(LOG_PATH, header=None, names=["IP", "Username", "Password", "Timestamp"])
    st.dataframe(df.tail(10))
    
    # Failed attempts sequence plot
    df['Timestamp'] = pd.to_datetime(df['Timestamp'], errors='coerce')
    failed_attempts = df.copy()
    failed_attempts['count'] = 1
    failed_sequence = failed_attempts.groupby('Timestamp').count()['count']
    
    st.subheader("📊 Failed Login Attempts Over Time")
    fig, ax = plt.subplots(figsize=(10, 3))
    ax.plot(failed_sequence.index, failed_sequence.values, marker='o', linestyle='-')
    ax.tick_params(axis='x', rotation=45)
    st.pyplot(fig)

# ---------------- Blocked IPs ----------------
st.header("⛔ Blocked IPs")
if os.path.exists(BLOCKLIST_PATH):
    blocked_ips = open(BLOCKLIST_PATH).read().splitlines()
    st.write(blocked_ips)
    
    if st.button("Unblock All"):
        open(BLOCKLIST_PATH, 'w').close()
        st.experimental_rerun()

# Metrics
st.subheader("📊 IDS Metrics")
total_attempts = len(df) if os.path.exists(LOG_PATH) else 0
blocked_ips = open(BLOCKLIST_PATH).read().splitlines() if os.path.exists(BLOCKLIST_PATH) else []
total_blocked = len(blocked_ips)
# Calculate detection ratio based on attempts from blocked IPs
attempts_from_blocked = df[df['IP'].isin(blocked_ips)].shape[0] if os.path.exists(LOG_PATH) else 0
detection_ratio = (attempts_from_blocked / total_attempts) * 100 if total_attempts else 0

st.metric("Total Login Attempts", total_attempts)
st.metric("Total Blocked IPs", total_blocked)
st.metric("Detection Ratio (%)", round(detection_ratio, 2))

# ---------------- IP Audit Logs ----------------
st.header("🗂 IP Audit Logs")
if os.path.exists(AUDIT_DIR):
    ips = [f.replace('.json', '').replace('_', '.') for f in os.listdir(AUDIT_DIR)]
    selected_ip = st.selectbox("View Audit for IP", options=ips)
    
    if selected_ip:
        path = f"{AUDIT_DIR}/{selected_ip.replace('.', '_')}.json"
        if os.path.exists(path):
            with open(path) as f:
                logs = json.load(f)
                for item in logs:
                    st.markdown(f"🧾 {item['timestamp']} | {item['username']} : {item['password']} → *{item['action']}* (score: {item.get('score', 'N/A')})")
import streamlit as st
import pandas as pd
import os
import json
import matplotlib.pyplot as plt

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"

st.set_page_config(page_title="Enhanced IDS Dashboard", layout="wide")
st.title("🔐 Enhanced IDS Dashboard")

# Helper functions
def get_blocked_ips():
    if not os.path.exists(BLOCKLIST_PATH):
        return []
    with open(BLOCKLIST_PATH, "r") as f:
        return [line.strip() for line in f.read().splitlines() if line.strip()]

def unblock_all():
    open(BLOCKLIST_PATH, "w").close()
    st.success("All IPs unblocked.")

def unblock_ip(ip):
    if not os.path.exists(BLOCKLIST_PATH):
        return
    with open(BLOCKLIST_PATH, "r") as f:
        ips = [line.strip() for line in f.read().splitlines() if line.strip()]
    if ip in ips:
        ips.remove(ip)
        with open(BLOCKLIST_PATH, "w") as f:
            f.write("\n".join(ips))
        st.success(f"Unblocked IP: {ip}")

def read_logs():
    if not os.path.exists(LOG_PATH):
        return pd.DataFrame(columns=["IP", "Username", "Password", "Timestamp"])
    df = pd.read_csv(LOG_PATH, header=None, names=["IP", "Username", "Password", "Timestamp"])
    df['Timestamp'] = pd.to_datetime(df['Timestamp'], errors='coerce')
    return df

# Layout
col1, col2 = st.columns([2, 1])

with col1:
    st.header("📄 Recent Login Attempts")
    df = read_logs()
    st.dataframe(df.tail(20))

    # Visualization: attempts over time
    if not df.empty:
        attempts_by_min = df.set_index('Timestamp').resample('1Min').size()
        fig1, ax1 = plt.subplots(figsize=(8, 3))
        ax1.plot(attempts_by_min.index, attempts_by_min.values, marker='o', linestyle='-')
        ax1.set_title("Login Attempts per Minute")
        ax1.tick_params(axis='x', rotation=45)
        st.pyplot(fig1)

        # Blocked attempts over time
        blocked = get_blocked_ips()
        if blocked:
            blocked_df = df[df['IP'].isin(blocked)]
            if not blocked_df.empty:
                blocked_by_min = blocked_df.set_index('Timestamp').resample('1Min').size()
                fig2, ax2 = plt.subplots(figsize=(8, 3))
                ax2.plot(blocked_by_min.index, blocked_by_min.values, marker='x', linestyle='--', color='red')
                ax2.set_title("Blocked Attempts per Minute")
                ax2.tick_params(axis='x', rotation=45)
                st.pyplot(fig2)

with col2:
    st.header("⛔ Blocked IPs")
    blocked_ips = get_blocked_ips()
    if blocked_ips:
        for ip in blocked_ips:
            cols = st.columns([3,1])
            cols[0].write(ip)
            if cols[1].button(f"Unblock {ip}", key=f"unblock_{ip}"):
                unblock_ip(ip)
                st.experimental_rerun()
        if st.button("Unblock All"):
            unblock_all()
            st.experimental_rerun()
    else:
        st.info("No IPs currently blocked.")

    st.markdown("---")
    st.header("📊 IDS Metrics")
    total_attempts = len(df)
    total_blocked_ips = len(blocked_ips)
    attempts_from_blocked = df[df['IP'].isin(blocked_ips)].shape[0] if total_attempts else 0
    detection_ratio = (attempts_from_blocked / total_attempts * 100) if total_attempts else 0

    st.metric("Total Login Attempts", total_attempts)
    st.metric("Total Blocked IPs", total_blocked_ips)
    st.metric("Detection Ratio (%)", round(detection_ratio, 2))

st.header("🗂️ IP Audit Logs")
if os.path.exists(AUDIT_DIR):
    audits = [f for f in os.listdir(AUDIT_DIR) if f.endswith(".json")]
    if audits:
        ips = [f.replace('.json','').replace('_','.') for f in audits]
        selected_ip = st.selectbox("Select IP", options=ips)
        if selected_ip:
            path = os.path.join(AUDIT_DIR, f"{selected_ip.replace('.', '_')}.json")
            if os.path.exists(path):
                with open(path) as f:
                    logs = json.load(f)
                    for item in logs:
                        st.markdown(f"🧾 `{item['timestamp']}` | `{item['username']}` : `{item['password']}` → **{item['action']}** (score: `{item.get('score', 'N/A')}`)")
    else:
        st.info("No audit logs yet.")
else:
    st.info("Audit directory not found.")
import streamlit as st
import pandas as pd
import os
import json

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"

st.title("🔐 Intrusion Detection & Response Dashboard")

st.header("📄 Login Attempts")
if os.path.exists(LOG_PATH):
    df = pd.read_csv(LOG_PATH, header=None, names=["IP", "Username", "Password", "Timestamp"])
    st.dataframe(df.tail(10))

st.header("⛔ Blocked IPs")
if os.path.exists(BLOCKLIST_PATH):
    blocked_ips = [line.strip() for line in open(BLOCKLIST_PATH).read().splitlines() if line.strip()]
    st.write(blocked_ips)
    if st.button("Unblock All"):
        open(BLOCKLIST_PATH, 'w').close()
        st.success("All IPs unblocked.")

st.header("🗂️ IP Audit Logs")
if os.path.exists(AUDIT_DIR):
    ips = [f.replace('.json', '').replace('_', '.') for f in os.listdir(AUDIT_DIR)]
    selected_ip = st.selectbox("View Audit for IP", options=ips)
    if selected_ip:
        path = os.path.join(AUDIT_DIR, f"{selected_ip.replace('.', '_')}.json")
        if os.path.exists(path):
            with open(path) as f:
                logs = json.load(f)
                for item in logs:
                    st.markdown(f"🧾 `{item['timestamp']}` | `{item['username']}` : `{item['password']}` → **{item['action']}** (score: `{item.get('score','N/A')}`)")
import streamlit as st
import pandas as pd
import os
import json

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"

st.title("🔐 Intrusion Detection & Response Dashboard")

st.header("📄 Login Attempts")
if os.path.exists(LOG_PATH):
    df = pd.read_csv(LOG_PATH, header=None, names=["IP", "Username", "Password", "Timestamp"])
    st.dataframe(df.tail(10))

st.header("⛔ Blocked IPs")
if os.path.exists(BLOCKLIST_PATH):
    blocked_ips = open(BLOCKLIST_PATH).read().splitlines()
    st.write(blocked_ips)

    if st.button("Unblock All"):
        open(BLOCKLIST_PATH, 'w').close()
        st.success("All IPs unblocked.")

st.header("🗂️ IP Audit Logs")
ips = [f.replace('.json', '').replace('_', '.') for f in os.listdir(AUDIT_DIR)]

selected_ip = st.selectbox("View Audit for IP", options=ips)
if selected_ip:
    path = f"{AUDIT_DIR}/{selected_ip.replace('.', '_')}.json"
    if os.path.exists(path):
        with open(path) as f:
            logs = json.load(f)
            for item in logs:
                st.markdown(f"🧾 `{item['timestamp']}` | `{item['username']}` : `{item['password']}` → **{item['action']}** (score: `{item.get('score', 'N/A')}`)")
import streamlit as st
import pandas as pd
import os
import json

LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"

st.title("🔐 Intrusion Detection & Response Dashboard")

st.header("📄 Login Attempts")
if os.path.exists(LOG_PATH):
    df = pd.read_csv(LOG_PATH, header=None, names=["IP", "Username", "Password", "Timestamp"])
    st.dataframe(df.tail(10))

st.header("⛔ Blocked IPs")
os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)
open(BLOCKLIST_PATH, "a").close()
if os.path.exists(BLOCKLIST_PATH):
    blocked_ips = [l.strip() for l in open(BLOCKLIST_PATH) if l.strip()]
    st.write(blocked_ips)

    if st.button("Unblock All"):
        open(BLOCKLIST_PATH, 'w').close()
        st.success("All IPs unblocked.")

st.header("🗂️ IP Audit Logs")
os.makedirs(AUDIT_DIR, exist_ok=True)
ips = [f.replace('.json', '').replace('_', '.') for f in os.listdir(AUDIT_DIR) if f.endswith('.json')]

selected_ip = st.selectbox("View Audit for IP", options=ips)
if selected_ip:
    path = f"{AUDIT_DIR}/{selected_ip.replace('.', '_')}.json"
    if os.path.exists(path):
        with open(path) as f:
            logs = json.load(f)
            for item in logs:
                st.markdown(f"🧾 `{item['timestamp']}` | `{item['username']}` : `{item['password']}` → **{item['action']}** (score: `{item.get('score', 'N/A')}`)")'''
import streamlit as st
import pandas as pd
import os
import json
import matplotlib.pyplot as plt

# --- CONFIGURATION & PATHS ---
LOG_PATH = "server/logs/login_attempts.csv"
BLOCKLIST_PATH = "defender/blocked_ips.txt"
AUDIT_DIR = "defender/audit_logs"

# --- AUTHENTICATION ---
# Hardcoded credentials for local demo security.
CREDENTIALS = {"admin": "admin123", "analyst": "securepass"}

def authenticate(username, password):
    """Checks the provided credentials."""
    return CREDENTIALS.get(username) == password

def login_form():
    """Displays the login form."""
    # Ensure the page config is set for the login screen
    st.set_page_config(page_title="IDS Dashboard Login", layout="centered")
    st.title("🔐 IDS Dashboard Login")

    with st.form("login_form"):
        username = st.text_input("Username")
        password = st.text_input("Password", type="password")
        submitted = st.form_submit_button("Log In")

        if submitted:
            if authenticate(username, password):
                st.session_state["authenticated"] = True
                st.session_state["username"] = username
                # CORRECTED: Using st.rerun()
                st.rerun()
            else:
                st.error("❌ Invalid Username or Password")

# --- DASHBOARD UTILITY FUNCTIONS (Stabilized) ---
def get_blocked_ips():
    """Reads and returns the list of blocked IPs."""
    if not os.path.exists(BLOCKLIST_PATH):
        # Ensure the blocklist file exists if the directory is present
        os.makedirs(os.path.dirname(BLOCKLIST_PATH), exist_ok=True)
        open(BLOCKLIST_PATH, "a").close() 
        return []
    with open(BLOCKLIST_PATH, "r") as f:
        return [line.strip() for line in f.read().splitlines() if line.strip()]

def unblock_ip(ip):
    """Removes a specific IP from the blocklist file."""
    if not os.path.exists(BLOCKLIST_PATH): return
    with open(BLOCKLIST_PATH, "r") as f:
        ips = [line.strip() for line in f.read().splitlines() if line.strip()]
    if ip in ips:
        ips.remove(ip)
        with open(BLOCKLIST_PATH, "w") as f:
            f.write("\n".join(ips) + "\n")
        st.success(f"Unblocked IP: {ip}")

def read_logs():
    """Reads and cleans the login attempts log."""
    if not os.path.exists(LOG_PATH):
        return pd.DataFrame(columns=["IP", "Username", "Password", "Timestamp"])
    try:
        df = pd.read_csv(LOG_PATH, header=None, names=["IP", "Username", "Password", "Timestamp"])
        df['Timestamp'] = pd.to_datetime(df['Timestamp'], errors='coerce')
        return df
    except pd.errors.EmptyDataError:
        return pd.DataFrame(columns=["IP", "Username", "Password", "Timestamp"])
    except Exception as e:
        st.error(f"Error reading log file: {e}")
        return pd.DataFrame(columns=["IP", "Username", "Password", "Timestamp"])

# --- MAIN DASHBOARD LAYOUT ---
def main_dashboard():
    st.set_page_config(page_title="Enhanced IDS Dashboard", layout="wide")
    st.title(f"🔐 Enhanced IDS Dashboard | Welcome, {st.session_state['username']}")

    # Added a manual refresh button and logout button in the sidebar for better UX
    st.sidebar.header("Controls")
    if st.sidebar.button("Refresh Data", key="sidebar_refresh_data"):
        st.rerun() # CORRECTED: Using st.rerun()
    if st.sidebar.button("Log Out"):
        st.session_state["authenticated"] = False
        st.rerun() # CORRECTED: Using st.rerun()

    # Layout for data and metrics
    col1, col2 = st.columns([2, 1])
    df = read_logs()
    blocked_ips = get_blocked_ips()

    with col1:
        st.header("📄 Recent Login Attempts")
        st.dataframe(df.tail(20), use_container_width=True)

        st.markdown("---")
        st.header("📊 Login Attempts Over Time")
        if not df.empty and 'Timestamp' in df.columns:
            attempts_by_min = df.set_index('Timestamp').resample('1Min').size().fillna(0)
            if not attempts_by_min.empty:
                fig1, ax1 = plt.subplots(figsize=(8, 3))
                ax1.plot(attempts_by_min.index, attempts_by_min.values, marker='o', linestyle='-')
                ax1.set_title("Login Attempts per Minute")
                ax1.tick_params(axis='x', rotation=45)
                plt.tight_layout()
                st.pyplot(fig1)

    with col2:
        st.header("⛔ Blocked IPs")
        if blocked_ips:
            for ip in blocked_ips:
                cols = st.columns([3,1])
                cols[0].write(ip)
                if cols[1].button("Unblock", key=f"unblock_{ip}"):
                    unblock_ip(ip)
                    st.rerun() # CORRECTED: Using st.rerun()
            st.markdown("---")
            if st.button("Unblock All", key="unblock_all"):
                open(BLOCKLIST_PATH, "w").close()
                st.rerun() # CORRECTED: Using st.rerun()
        else:
            st.info("No IPs currently blocked.")

        st.markdown("---")
        st.header("📊 IDS Metrics")
        total_attempts = len(df)
        total_blocked_ips = len(blocked_ips)
        attempts_from_blocked = df[df['IP'].isin(blocked_ips)].shape[0] if total_attempts else 0
        
        unique_attackers = len(set(blocked_ips))
        block_rate = (attempts_from_blocked / total_attempts * 100) if total_attempts else 0

        st.metric("Total Login Attempts", total_attempts)
        st.metric("Unique Blocked IPs", unique_attackers)
        st.metric("Attempts Blocked (%)", f"{block_rate:.2f}%")

    # Audit Logs 
    st.header("🗂️ IP Audit Logs")
    os.makedirs(AUDIT_DIR, exist_ok=True) # Ensure dir exists before listing contents
    audits = [f for f in os.listdir(AUDIT_DIR) if f.endswith(".json")]
    if audits:
        ips = [f.replace('.json','').replace('_','.') for f in audits]
        
        search_query = st.text_input("Filter IPs by search term")
        filtered_ips = [ip for ip in ips if search_query.lower() in ip.lower()]
        
        selected_ip = st.selectbox("Select IP to view Audit Log", options=filtered_ips)
        
        if selected_ip:
            path = os.path.join(AUDIT_DIR, f"{selected_ip.replace('.', '_')}.json")
            if os.path.exists(path):
                with st.expander(f"Audit Log for {selected_ip}", expanded=True):
                    with open(path) as f:
                        logs = json.load(f)
                        for item in logs:
                            st.markdown(f"**`{item['timestamp']}`** | User: `{item['username']}` | Pass: `{item['password']}` → **{item['action']}** (Score: `{item.get('score', 'N/A')}`)")
    else:
        st.info("No audit logs yet.")


# --- SCRIPT ENTRY POINT ---
if "authenticated" not in st.session_state:
    st.session_state["authenticated"] = False
    st.session_state["username"] = ""

if st.session_state["authenticated"]:
    main_dashboard()
else:
    login_form()