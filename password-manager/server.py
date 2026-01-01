from flask import Flask, request, jsonify
import json
import os

app = Flask(__name__)

# DATA_STORE Structure:
# { 
#   username: { 
#       'share_2': "2|a4f...",       <-- Server SELALU memegang Share Index 2
#       'encrypted_blob': {...}      <-- Data Terenkripsi User
#   } 
# }
DATA_STORE = {}
DB_FILE = 'server_storage.json'

def load_db():
    global DATA_STORE
    if os.path.exists(DB_FILE):
        with open(DB_FILE, 'r') as f:
            DATA_STORE = json.load(f)

def save_db():
    with open(DB_FILE, 'w') as f:
        json.dump(DATA_STORE, f, indent=4)

@app.route('/')
def index():
    return "Distributed Password Manager Server is Running."

@app.route('/register', methods=['POST'])
def register():
    """Hanya dipanggil oleh Device A saat inisialisasi"""
    data = request.json
    username = data.get('username')
    server_share = data.get('server_share') # Share Index 2
    blob = data.get('encrypted_blob')
    
    DATA_STORE[username] = {
        'share_2': server_share,
        'encrypted_blob': blob
    }
    save_db()
    print(f"[SERVER] New User Registered: {username}")
    return jsonify({'status': 'success'})

@app.route('/sync_blob', methods=['POST'])
def sync_blob():
    """Dipanggil jika Device A atau B menambah password baru (update blob)"""
    data = request.json
    username = data.get('username')
    blob = data.get('encrypted_blob')
    
    if username in DATA_STORE:
        DATA_STORE[username]['encrypted_blob'] = blob
        save_db()
        print(f"[SERVER] Blob updated for {username}")
        return jsonify({'status': 'success'})
    return jsonify({'status': 'error', 'message': 'User not found'}), 404

@app.route('/fetch_login', methods=['POST'])
def fetch_login():
    """
    Device A atau Device B meminta 'Share Server' dan 'Blob' untuk login.
    """
    data = request.json
    username = data.get('username')
    
    if username not in DATA_STORE:
        return jsonify({'status': 'error', 'message': 'User not found'}), 404
    
    return jsonify({
        'status': 'success',
        'server_share': DATA_STORE[username]['share_2'],
        'encrypted_blob': DATA_STORE[username]['encrypted_blob']
    })

if __name__ == '__main__':
    load_db()
    print("Server running on port 5000...")
    app.run(host='0.0.0.0', port=5000)