"""
MPR Reader Agent
Membaca jadwal harian dari MPR Blog (Google Sheets)
"""

import os
import json
import base64
from google.oauth2 import service_account
from googleapiclient.discovery import build

SCOPES = ['https://www.googleapis.com/auth/spreadsheets.readonly']

class MPRReader:
    def __init__(self, sa_key_path=None, sa_key_info=None):
        """
        sa_key_path: path ke file JSON service account
        sa_key_info: dict dari service account (dari env var)
        """
        self.sa_key_path = sa_key_path
        self.sa_key_info = sa_key_info
        self.service = None
        if not sa_key_path and not sa_key_info:
            # Fallback: coba baca dari env var atau file default
            b64 = os.getenv('GOOGLE_SA_KEY_B64')
            if b64:
                try:
                    self.sa_key_info = json.loads(base64.b64decode(b64).decode())
                except:
                    pass
            self.sa_key_path = os.getenv('SA_KEY_PATH') or os.getenv('GOOGLE_SA_KEY_PATH') or 'sa-key.json'
    
    def _auth(self):
        if self.sa_key_info:
            # Auth via dict (no file needed)
            creds = service_account.Credentials.from_service_account_info(
                self.sa_key_info, scopes=SCOPES)
        else:
            # Auth via file
            creds = service_account.Credentials.from_service_account_file(
                self.sa_key_path, scopes=SCOPES)
        self.service = build('sheets', 'v4', credentials=creds)
    
    def read_mpr(self, sheet_id=None):
        """Baca MPR dari Google Sheets. Returns list of topics."""
        if not self.service:
            self._auth()
        
        sheet_id = sheet_id or os.getenv('MPR_SHEET_ID')
        
        # Baca semua data dari sheet pertama
        result = self.service.spreadsheets().values().get(
            spreadsheetId=sheet_id,
            range='A1:D999'
        ).execute()
        
        values = result.get('values', [])
        if not values:
            return []
        
        # Parse: kolom = Hari, Produk, Topik, Jumlah
        topics = []
        current_day = None
        current_product = None
        
        for row in values[1:]:  # Skip header
            if len(row) >= 4 and row[0]:
                current_day = row[0].strip()
                current_product = row[1].strip() if len(row) > 1 else current_product
                topic = row[2].strip() if len(row) > 2 else ''
                count = int(row[3]) if len(row) > 3 and row[3].strip().isdigit() else 1
                
                for _ in range(count):
                    topics.append({
                        'day': current_day,
                        'product': current_product,
                        'topic': topic,
                        'hari': current_day,
                        'produk': current_product,
                        'topik': topic
                    })
            elif len(row) >= 2 and row[0] == '' and row[1]:
                # Row tanpa hari (lanjutan produk sebelumnya)
                current_product = row[1].strip()
            elif len(row) >= 3 and row[0] == '' and row[1] == '' and row[2]:
                # Row tanpa hari dan produk (lanjutan topik sebelumnya)
                topic = row[2].strip()
                count = int(row[3]) if len(row) > 3 and row[3].strip().isdigit() else 1
                for _ in range(count):
                    topics.append({
                        'day': current_day,
                        'product': current_product,
                        'topic': topic,
                        'hari': current_day,
                        'produk': current_product,
                        'topik': topic
                    })
        
        return topics
    
    def get_today_topics(self, sheet_id=None):
        """Ambil topik untuk hari ini."""
        topics = self.read_mpr(sheet_id)
        import datetime
        hari_ini = datetime.datetime.now().strftime('%A')
        mapping = {
            'Monday': 'Senin', 'Tuesday': 'Selasa', 'Wednesday': 'Rabu',
            'Thursday': 'Kamis', 'Friday': 'Jumat', 'Saturday': 'Sabtu',
            'Sunday': 'Minggu'
        }
        today_name = mapping.get(hari_ini, hari_ini)
        
        today_topics = [t for t in topics if t['day'] == today_name]
        return today_topics


if __name__ == '__main__':
    from dotenv import load_dotenv
    load_dotenv()
    reader = MPRReader()
    topics = reader.get_today_topics()
    print(f"Topik hari ini: {len(topics)}")
    for t in topics[:5]:
        print(f"  - [{t['product']}] {t['topic']}")
