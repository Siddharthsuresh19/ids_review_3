'''import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder, MinMaxScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
import joblib
import os

# Load dataset
df = pd.read_csv("server/logs/login_attempts.csv", header=None,
                 names=["ip", "username", "password", "timestamp"])

# ✅ Define attacker IPs (label = 1)
attacker_ips = ['127.0.0.1', '192.168.1.2', '10.0.0.99']
df['label'] = df['ip'].apply(lambda x: 1 if x in attacker_ips else 0)

# Encode categorical features
le_user = LabelEncoder()
le_pass = LabelEncoder()
df['username_enc'] = le_user.fit_transform(df['username'])
df['password_enc'] = le_pass.fit_transform(df['password'])

# Convert timestamp safely
df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce')
df['time_enc'] = df['timestamp'].astype('int64') // 10**9  # seconds since epoch

# Scale features
scaler = MinMaxScaler()
X = df[['username_enc', 'password_enc', 'time_enc']]
X_scaled = scaler.fit_transform(X)
y = df['label'].values

# Reshape for LSTM [samples, timesteps, features]
X_lstm = X_scaled.reshape((X_scaled.shape[0], 1, X_scaled.shape[1]))

# Build LSTM model
model = Sequential()
model.add(LSTM(32, input_shape=(1, 3)))
model.add(Dense(1, activation='sigmoid'))
model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])

# Train model
print(f"Dataset size: {len(df)}, Attack labels: {sum(y)}")
model.fit(X_lstm, y, epochs=20, batch_size=16, validation_split=0.2, verbose=1)

# Save model + encoders
os.makedirs("defender/model", exist_ok=True)
model.save("defender/model/lstm_model.h5")
joblib.dump(le_user, "defender/model/le_user.pkl")
joblib.dump(le_pass, "defender/model/le_pass.pkl")
joblib.dump(scaler, "defender/model/scaler.pkl")

print("✅ Training complete. Model and preprocessors saved:")
print(" - Model: defender/model/lstm_model.h5")
print(" - le_user: defender/model/le_user.pkl")
print(" - le_pass: defender/model/le_pass.pkl")
print(" - scaler: defender/model/scaler.pkl")
import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder, MinMaxScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
import joblib
import os

LOG_PATH = "server/logs/login_attempts.csv"
MODEL_DIR = "defender/model"
os.makedirs(MODEL_DIR, exist_ok=True)

df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])

# Example attacker IPs (label 1)
attacker_ips = ['127.0.0.1', '192.168.1.2', '10.0.0.99']
df['label'] = df['ip'].apply(lambda x: 1 if x in attacker_ips else 0)

# Encode username/password
le_user = LabelEncoder()
le_pass = LabelEncoder()
df['username_enc'] = le_user.fit_transform(df['username'])
df['password_enc'] = le_pass.fit_transform(df['password'])
df['timestamp'] = pd.to_datetime(df['timestamp'])
df['time_enc'] = df['timestamp'].astype(int) / 10**9

scaler = MinMaxScaler()
X = df[['username_enc', 'password_enc', 'time_enc']]
X_scaled = scaler.fit_transform(X)
y = df['label']
X_lstm = X_scaled.reshape((X_scaled.shape[0], 1, X_scaled.shape[1]))

model = Sequential()
model.add(LSTM(32, input_shape=(1, 3)))
model.add(Dense(1, activation='sigmoid'))
model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])
model.fit(X_lstm, y, epochs=10, batch_size=16)

model.save(os.path.join(MODEL_DIR, "lstm_model.h5"))
joblib.dump(le_user, os.path.join(MODEL_DIR, "le_user.pkl"))
joblib.dump(le_pass, os.path.join(MODEL_DIR, "le_pass.pkl"))
joblib.dump(scaler, os.path.join(MODEL_DIR, "scaler.pkl"))

print("✅ LSTM model and preprocessors saved.")
import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder, MinMaxScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense
import joblib
import os

LOG_PATH = "server/logs/login_attempts.csv"
MODEL_DIR = "defender/model"
os.makedirs(MODEL_DIR, exist_ok=True)

if not os.path.exists(LOG_PATH):
    raise SystemExit(f"Log file not found at {LOG_PATH} - generate some traffic first")

# Load logs
df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
df['username'] = df['username'].astype(str).fillna('')
df['password'] = df['password'].astype(str).fillna('')
df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce').fillna(pd.Timestamp.now())

# Label attackers (example list); adjust per your needs
attacker_ips = ['127.0.0.1', '192.168.1.2', '10.0.0.99']
df['label'] = df['ip'].apply(lambda x: 1 if x in attacker_ips else 0)

# Add a small synthetic '<UNK>' example so encoders & scaler know an 'unknown' class
unk_time = df['timestamp'].max()
unk_row = pd.DataFrame([{
    'ip': '0.0.0.0',
    'username': '<UNK>',
    'password': '<UNK>',
    'timestamp': unk_time,
    'label': 0
}])
df = pd.concat([df, unk_row], ignore_index=True)

# Fit encoders
le_user = LabelEncoder().fit(df['username'])
le_pass = LabelEncoder().fit(df['password'])

df['username_enc'] = le_user.transform(df['username'])
df['password_enc'] = le_pass.transform(df['password'])
# convert to seconds since epoch (int64 -> seconds)
df['time_enc'] = (df['timestamp'].astype('int64') // 10**9).astype(float)

# Scale
scaler = MinMaxScaler().fit(df[['username_enc', 'password_enc', 'time_enc']].astype(float))
X_scaled = scaler.transform(df[['username_enc', 'password_enc', 'time_enc']].astype(float))
y = df['label'].values

# LSTM expects shape (samples, timesteps, features)
X_lstm = X_scaled.reshape((X_scaled.shape[0], 1, X_scaled.shape[1]))

model = Sequential()
model.add(LSTM(32, input_shape=(1, 3)))
model.add(Dense(1, activation='sigmoid'))
model.compile(optimizer='adam', loss='binary_crossentropy', metrics=['accuracy'])

model.fit(X_lstm, y, epochs=10, batch_size=16)

# Save everything
model.save(os.path.join(MODEL_DIR, "lstm_model.h5"))
joblib.dump(le_user, os.path.join(MODEL_DIR, "le_user.pkl"))
joblib.dump(le_pass, os.path.join(MODEL_DIR, "le_pass.pkl"))
joblib.dump(scaler, os.path.join(MODEL_DIR, "scaler.pkl"))

print("✅ LSTM model and preprocessors saved.")'''
#Version 2 (Gemini tries something)
import pandas as pd
import numpy as np
from sklearn.preprocessing import LabelEncoder, MinMaxScaler
from tensorflow.keras.models import Sequential
from tensorflow.keras.layers import LSTM, Dense, Dropout
import joblib
import os
from sklearn.model_selection import train_test_split
from tensorflow.keras.optimizers import Adam # For advanced optimization

LOG_PATH = "server/logs/login_attempts.csv"
MODEL_DIR = "defender/model"
os.makedirs(MODEL_DIR, exist_ok=True)

if not os.path.exists(LOG_PATH):
    raise SystemExit(f"Log file not found at {LOG_PATH} - generate some traffic first")

# --- PARAMETERS FOR IMPROVED TRAINING ---
TIMESTEPS = 5  # The model looks back at the last 5 attempts
LSTM_UNITS = 64
EPOCHS = 20

# Load logs
df = pd.read_csv(LOG_PATH, header=None, names=["ip", "username", "password", "timestamp"])
df['username'] = df['username'].astype(str).fillna('')
df['password'] = df['password'].astype(str).fillna('')
df['timestamp'] = pd.to_datetime(df['timestamp'], errors='coerce').fillna(pd.Timestamp.now())

# Label attackers (example list); adjust per your needs
attacker_ips = ['127.0.0.1', '192.168.1.2', '10.0.0.99']
df['label'] = df['ip'].apply(lambda x: 1 if x in attacker_ips else 0)

# Add synthetic '<UNK>' example for robustness
unk_time = df['timestamp'].max()
unk_row = pd.DataFrame([{
    'ip': '0.0.0.0',
    'username': '<UNK>',
    'password': '<UNK>',
    'timestamp': unk_time,
    'label': 0
}])
df = pd.concat([df, unk_row], ignore_index=True)

# Fit encoders
le_user = LabelEncoder().fit(df['username'])
le_pass = LabelEncoder().fit(df['password'])

df['username_enc'] = le_user.transform(df['username'])
df['password_enc'] = le_pass.transform(df['password'])
df['time_enc'] = (df['timestamp'].astype('int64') // 10**9).astype(float)

# Scale
scaler = MinMaxScaler().fit(df[['username_enc', 'password_enc', 'time_enc']].astype(float))
X_scaled = scaler.transform(df[['username_enc', 'password_enc', 'time_enc']].astype(float))
y = df['label'].values

# --- SEQUENCE CREATION FUNCTION (CRITICAL CHANGE) ---
def create_sequences(X, y, time_steps=1):
    Xs, ys = [], []
    for i in range(len(X) - time_steps + 1):
        # Creates a sequence of 'time_steps' attempts
        Xs.append(X[i:(i + time_steps)]) 
        # The label corresponds to the last event in the sequence
        ys.append(y[i + time_steps - 1])
    return np.array(Xs), np.array(ys)

X_seq, y_seq = create_sequences(X_scaled, y, TIMESTEPS)

# --- DATA BALANCING (Simplistic Approach) ---
# Separate normal and attack sequences
X_attack = X_seq[y_seq == 1]
y_attack = y_seq[y_seq == 1]
X_normal = X_seq[y_seq == 0]
y_normal = y_seq[y_seq == 0]

# Undersample the normal sequences to roughly match the attack count (or slightly more)
if len(X_attack) > 0 and len(X_normal) > len(X_attack) * 1.5:
    sample_size = int(len(X_attack) * 1.5)
    
    # Shuffle and select a subset of normal sequences
    idx = np.arange(len(X_normal))
    np.random.shuffle(idx)
    X_normal_sampled = X_normal[idx[:sample_size]]
    y_normal_sampled = y_normal[idx[:sample_size]]
    
    # Combine balanced sets
    X_balanced = np.concatenate([X_attack, X_normal_sampled], axis=0)
    y_balanced = np.concatenate([y_attack, y_normal_sampled], axis=0)
    
    # Final shuffle
    idx = np.arange(len(X_balanced))
    np.random.shuffle(idx)
    X_final = X_balanced[idx]
    y_final = y_balanced[idx]
    
    print(f"[INFO] Using balanced dataset: Attack sequences: {len(X_attack)}, Normal sequences: {len(X_normal_sampled)}")
else:
    X_final = X_seq
    y_final = y_seq
    print(f"[INFO] Using full dataset: Attack sequences: {len(X_attack)}, Total sequences: {len(X_seq)}")


# Split the data
X_train, X_val, y_train, y_val = train_test_split(
    X_final, y_final, test_size=0.2, random_state=42, stratify=y_final
)

# --- MODEL DEFINITION (Increased Capacity) ---
model = Sequential()
# Input shape is (TIMESTEPS, number of features)
model.add(LSTM(LSTM_UNITS, input_shape=(X_train.shape[1], X_train.shape[2])))
model.add(Dropout(0.2)) # Added Dropout for regularization
model.add(Dense(1, activation='sigmoid'))

# Use a better optimizer
optimizer = Adam(learning_rate=0.001) 
model.compile(optimizer=optimizer, loss='binary_crossentropy', metrics=['accuracy'])

# Train model
print(f"Starting training for {EPOCHS} epochs...")
history = model.fit(
    X_train, y_train, 
    epochs=EPOCHS, 
    batch_size=32, # Increased batch size
    validation_data=(X_val, y_val),
    verbose=1
)

# Save everything
model.save(os.path.join(MODEL_DIR, "lstm_model.h5"))
joblib.dump(le_user, os.path.join(MODEL_DIR, "le_user.pkl"))
joblib.dump(le_pass, os.path.join(MODEL_DIR, "le_pass.pkl"))
joblib.dump(scaler, os.path.join(MODEL_DIR, "scaler.pkl"))

print("✅ LSTM model and preprocessors saved.")
print(f"Final training accuracy: {history.history['accuracy'][-1]:.4f}")
print(f"Final validation accuracy: {history.history['val_accuracy'][-1]:.4f}")
