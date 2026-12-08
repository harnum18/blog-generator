"""
MPR Reader Agent
Membaca jadwal harian dari MPR Blog (Google Sheets)
Uses direct HTTP requests instead of google-api-client to avoid SSL issues on Vercel.
"""

import os
import json
import base64
import time
import requests
from google.oauth2 import service_account

SCOPES = ['https://www.googleapis.com/auth/spreadsheets.readonly']

class MPRReader:
    def __init__(self, sa_key_path=None, sa_key_info=None):
        self.sa_key_path = sa_key_path
        self.sa_key_info = sa_key_info
        self._token = None
        
        if not sa_key_path and not sa_key_info:
            b64 = os.getenv('GOOGLE_SA_KEY_B64')
            if b64:
                try:
                    self.sa_key_info = json.loads(base64.b64decode(b64).decode())
                except:
                    pass
            self.sa_key_path = os.getenv('SA_KEY_PATH') or os.getenv('GOOGLE_SA_KEY_PATH') or 'sa-key.json'
    
    def _get_access_token(self):
        """Get OAuth2 access token using service account.
        Uses google.auth directly with requests."""
        if hasattr(self, '_token') and self._token and hasattr(self, '_token_expires') and self._token_expires > time.time():
            return self._token
        
        if self.sa_key_info:
            creds = service_account.Credentials.from_service_account_info(
                self.sa_key_info, scopes=SCOPES)
        else:
            creds = service_account.Credentials.from_service_account_file(
                self.sa_key_path, scopes=SCOPES)
        
        # Create token request
        import google.auth.transport.requests
        request_obj = google.auth.transport.requests.Request()
        creds.refresh(request_obj)
        self._token = creds.token
        self._token_expires = creds.expiry.timestamp() if creds.expiry else time.time() + 3600
        return self._token
    
    def read_mpr(self, sheet_id=None):
        """Baca MPR dari Google Sheets via REST API."""
        sheet_id = sheet_id or os.getenv('MPR_SHEET_ID')
        token = self._get_access_token()
        
        headers = {'Authorization': f'Bearer {token}'}
        url = f'https://sheets.googleapis.com/v4/spreadsheets/{sheet_id}/values/A1:D999'
        
        resp = requests.get(url, headers=headers, timeout=30)
        if resp.status_code != 200:
            raise Exception(f"Google Sheets API {resp.status_code}: {resp.text[:200]}")
        
        values = resp.json().get('values', [])
        if not values:
            return []
        
        # Parse MPR format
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
                        'day': current_day, 'product': current_product,
                        'topic': topic, 'hari': current_day,
                        'produk': current_product, 'topik': topic
                    })
            elif len(row) >= 3 and row[0] == '' and row[1] == '' and row[2]:
                topic = row[2].strip()
                count = int(row[3]) if len(row) > 3 and row[3].strip().isdigit() else 1
                for _ in range(count):
                    topics.append({
                        'day': current_day, 'product': current_product,
                        'topic': topic, 'hari': current_day,
                        'produk': current_product, 'topik': topic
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
        return [t for t in topics if t['day'] == today_name]


if __name__ == '__main__':
    from dotenv import load_dotenv
    load_dotenv()
    reader = MPRReader()
    topics = reader.get_today_topics()
    print(f"Topik hari ini: {len(topics)}")
    for t in topics[:5]:
        print(f"  - [{t['product']}] {t['topic']}")
