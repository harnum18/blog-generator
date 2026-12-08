"""
Vercel entry point - Blog Generator Satu Persen
"""
import os
import sys
import json

# Path setup for Vercel
THIS_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_DIR = os.path.dirname(THIS_DIR)
sys.path.insert(0, PROJECT_DIR)

# === Load environment ===
# Di Vercel, env vars diset via dashboard (.env tidak dibaca)
# Tapi untuk development, kita load .env
dotenv_path = os.path.join(PROJECT_DIR, '.env')
if os.path.exists(dotenv_path):
    from dotenv import load_dotenv
    load_dotenv(dotenv_path)

# === Decode service account key from env var (Vercel) ===
# Jika GOOGLE_SA_KEY_B64 diset, decode ke file sa-key.json
sa_key_b64 = os.getenv('GOOGLE_SA_KEY_B64')
if sa_key_b64:
    import base64
    sa_key_path = os.path.join(PROJECT_DIR, 'sa-key.json')
    if not os.path.exists(sa_key_path):
        with open(sa_key_path, 'wb') as f:
            f.write(base64.b64decode(sa_key_b64))
        os.chmod(sa_key_path, 0o600)

# === Set template directory for Flask ===
os.environ['TEMPLATE_DIR'] = os.path.join(PROJECT_DIR, 'templates')
os.environ['BANNER_DIR'] = os.path.join(PROJECT_DIR, 'banners')
os.environ['TEMPLATE_ARTIKEL_DIR'] = os.path.join(PROJECT_DIR, 'templates_artikel')

# === Import Flask app ===
sys.path.insert(0, PROJECT_DIR)
from app import app

# Vercel handler
handler = app
