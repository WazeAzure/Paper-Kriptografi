import json
import base64
from binascii import hexlify, unhexlify
from Crypto.Cipher import AES
from Crypto.Protocol.SecretSharing import Shamir
from Crypto.Random import get_random_bytes

# --- KONFIGURASI ---
# PERBAIKAN: Menggunakan 16 Byte (128 bit) 
# karena batasan library pycryptodome Shamir Sharing hanya support 16 byte.
# AES-128 tetap sangat aman untuk standar industri.
KEY_SIZE = 16 

def generate_and_split_key_2of3():
    """
    Membuat Master Key acak dan memecahnya menjadi 3 share.
    Output format: List of strings "index|hex_data"
    """
    # 1. Generate Key 16 bytes
    master_key = get_random_bytes(KEY_SIZE)
    
    # 2. Split key menjadi 3 bagian, butuh 2 untuk reconstruct
    #    (n=3, k=2)
    shares = Shamir.split(2, 3, master_key)
    
    formatted_shares = []
    for idx, share_bytes in shares:
        # Format: "index|hex_data"
        hex_data = hexlify(share_bytes).decode('utf-8')
        formatted_shares.append(f"{idx}|{hex_data}")
        
    return master_key, formatted_shares

def combine_shares(share_list):
    """
    Menggabungkan list of shares string "index|hex"
    """
    try:
        processed_shares = []
        for s in share_list:
            # Parse format "index|hex"
            parts = s.split('|')
            if len(parts) != 2: continue
            
            idx_str, hex_data = parts
            idx = int(idx_str)
            data = unhexlify(hex_data)
            processed_shares.append((idx, data))
        
        # Reconstruct Secret
        reconstructed_key = Shamir.combine(processed_shares)
        return reconstructed_key
    except Exception as e:
        print(f"Debug: Failed to combine shares: {e}") 
        return None

def encrypt_database(data_dict, key):
    """Mengenkripsi data (Dictionary) dengan AES-GCM"""
    json_data = json.dumps(data_dict).encode('utf-8')
    cipher = AES.new(key, AES.MODE_GCM)
    ciphertext, tag = cipher.encrypt_and_digest(json_data)
    
    return {
        'nonce': base64.b64encode(cipher.nonce).decode('utf-8'),
        'ciphertext': base64.b64encode(ciphertext).decode('utf-8'),
        'tag': base64.b64encode(tag).decode('utf-8')
    }

def decrypt_database(encrypted_blob, key):
    """Mendekripsi data blob kembali ke Dictionary"""
    try:
        nonce = base64.b64decode(encrypted_blob['nonce'])
        ciphertext = base64.b64decode(encrypted_blob['ciphertext'])
        tag = base64.b64decode(encrypted_blob['tag'])
        
        cipher = AES.new(key, AES.MODE_GCM, nonce=nonce)
        decrypted_data = cipher.decrypt_and_verify(ciphertext, tag)
        return json.loads(decrypted_data.decode('utf-8'))
    except Exception as e:
        # print(f"Decryption error: {e}")
        return None