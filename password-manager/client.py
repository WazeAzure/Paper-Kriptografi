import requests
import json
import os
import utils
import time

# --- KONFIGURASI ---
SERVER_URL = 'http://dpm_server:5000' # Ubah IP jika perlu
LOCAL_FILE = 'device_local_storage.json'

# --- PENYIMPANAN LOKAL ---
def save_local_state(username, my_share, device_label):
    """Menyimpan Share milik device ini"""
    data = {
        'username': username,
        'my_share': my_share,
        'device_label': device_label # 'A' atau 'B'
    }
    with open(LOCAL_FILE, 'w') as f:
        json.dump(data, f)

def load_local_state():
    if not os.path.exists(LOCAL_FILE): return None
    with open(LOCAL_FILE, 'r') as f:
        return json.load(f)

# --- FUNGSI UTAMA ---
def setup_device_A():
    """Inisialisasi Vault Baru (Menjadi Device A)"""
    print("\n--- SETUP DEVICE A (PRIMARY) ---")
    username = input("Masukkan Username Baru: ")
    
    print("[PROCESS] Generating 2-of-3 Keys...")
    # Share 1: Device A, Share 2: Server, Share 3: Device B
    master_key, shares = utils.generate_and_split_key_2of3()
    
    s1 = shares[0] # Index 1
    s2 = shares[1] # Index 2
    s3 = shares[2] # Index 3
    
    print("\n[KEY GENERATED]")
    print(f"Share 1 (Disimpan di Device A ini) : {s1[:10]}...")
    print(f"Share 2 (Akan dikirim ke Server)   : {s2[:10]}...")
    print(f"Share 3 (UNTUK DEVICE B)           : {s3}")
    print("\n[PENTING] Salin 'Share 3' di atas. Anda butuh ini untuk setup Device B!")
    input("Tekan Enter jika sudah menyalin Share 3...")
    
    # Create Empty Blob
    blob = utils.encrypt_database({"passwords":{}}, master_key)
    
    # Upload to Server
    try:
        payload = {'username': username, 'server_share': s2, 'encrypted_blob': blob}
        r = requests.post(f"{SERVER_URL}/register", json=payload)
        if r.status_code == 200:
            print("[SUCCESS] Server registered.")
            # Save Local
            save_local_state(username, s1, 'A')
            print("[SUCCESS] Device A Setup Complete.")
        else:
            print(f"[ERROR] Server Error: {r.text}")
    except Exception as e:
        print(f"[ERROR] Connection Failed: {e}")

def setup_device_B():
    """Bergabung ke Vault yang ada (Menjadi Device B)"""
    print("\n--- SETUP DEVICE B (SECONDARY) ---")
    print("Pastikan anda sudah setup Device A dan memiliki Share 3.")
    username = input("Masukkan Username: ")
    share_input = input("Masukkan Share 3 (Format: 3|hex...): ").strip()
    
    if not share_input.startswith("3|"):
        print("[WARNING] Format share sepertinya salah. Harus mulai '3|...'")
    
    # Verify ke server (Coba download blob untuk memastikan user ada)
    try:
        payload = {'username': username}
        r = requests.post(f"{SERVER_URL}/fetch_login", json=payload)
        if r.status_code == 200:
            print("[SUCCESS] Server mengenali user.")
            save_local_state(username, share_input, 'B')
            print("[SUCCESS] Device B Setup Complete.")
        else:
            print("[ERROR] User tidak ditemukan di server.")
    except:
        print("[WARNING] Server tidak bisa dihubungi, tapi Share B disimpan lokal.")
        save_local_state(username, share_input, 'B')

def attempt_login_and_open():
    state = load_local_state()
    if not state:
        print("Belum ada setup. Silakan setup Device A atau B dulu.")
        return

    username = state['username']
    my_share = state['my_share']
    device_lbl = state['device_label']
    
    print(f"\n--- LOGIN ({device_lbl}) : {username} ---")
    
    master_key = None
    blob = None
    server_share = None
    
    # STRATEGI 1: Coba ambil Share Server (Standard Flow)
    try:
        print(f"[NETWORK] Menghubungi Server...")
        r = requests.post(f"{SERVER_URL}/fetch_login", json={'username': username}, timeout=2)
        
        if r.status_code == 200:
            data = r.json()
            server_share = data['server_share']
            blob = data['encrypted_blob']
            
            print("[INFO] Server Online. Menggabungkan Share Lokal + Share Server.")
            master_key = utils.combine_shares([my_share, server_share])
        else:
            print("[ERROR] Server menolak request.")
    except Exception:
        print("\n[ALERT] SERVER DOWN / TIDAK DAPAT DIHUBUNGI!")
    
    # STRATEGI 2: Jika Server Down (Atau Key Gagal), Minta Share Perangkat Lain
    if master_key is None or blob is None:
        print("\n!!! MODE DARURAT / PEER-TO-PEER !!!")
        print("Server tidak tersedia. Kita butuh bantuan perangkat pasangan anda.")
        
        needed = "Share 3 (Device B)" if device_lbl == 'A' else "Share 1 (Device A)"
        print(f"Silakan input manual {needed}.")
        
        other_share = input(f"Input {needed}: ").strip()
        
        print("Mencoba menggabungkan Share Lokal + Share Input Manual...")
        master_key = utils.combine_shares([my_share, other_share])
        
        if master_key:
            print("[SUCCESS] Kunci berhasil direkonstruksi tanpa Server!")
            # Note: Tanpa server, kita tidak punya Blob terbaru.
            # Di simulasi ini, kita asumsikan user tidak punya cache blob lokal.
            # Kita hanya bisa membuktikan 'Key Reconstruction'.
            if blob is None:
                print("[NOTE] Karena Server mati, kita tidak bisa download database Password terbaru.")
                print("Namun, KUNCI SUKSES DIPULIHKAN. (Proof of Concept berhasil).")
                return

    # FINAL: Decrypt
    if master_key and blob:
        db = utils.decrypt_database(blob, master_key)
        if db:
            print("\n=== BRANKAS TERBUKA ===")
            passwords = db.get('passwords', {})
            for k,v in passwords.items():
                print(f"[{k}] : {v}")
            
            # Menu Tambah
            opt = input("\n[T]ambah Password / [K]eluar? ").lower()
            if opt == 't':
                s = input("Site: ")
                p = input("Pass: ")
                passwords[s] = p
                
                # Encrypt ulang & Sync
                new_blob = utils.encrypt_database(db, master_key)
                try:
                    requests.post(f"{SERVER_URL}/sync_blob", json={
                        'username': username, 'encrypted_blob': new_blob
                    })
                    print("Disimpan dan Sinkronisasi ke Server.")
                except:
                    print("Disimpan di memori (Gagal sync ke server).")
        else:
            print("[FATAL] Dekripsi Gagal. Share yang digunakan salah.")

def main():
    while True:
        print("\n=== DISTRIBUTED MANAGER (2-of-3) ===")
        print("1. Setup Baru (Sebagai Device A)")
        print("2. Join Akun (Sebagai Device B)")
        print("3. Buka Brankas (Login)")
        print("4. Exit")
        
        c = input("Pilih: ")
        if c == '1': setup_device_A()
        elif c == '2': setup_device_B()
        elif c == '3': attempt_login_and_open()
        elif c == '4': break

if __name__ == "__main__":
    main()