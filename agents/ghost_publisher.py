"""
Ghost Publisher Agent
Memposting artikel ke Ghost CMS via Admin API (Ghost v3)
"""

import os
import json
import time
import requests
import jwt as pyjwt
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()


class GhostPublisher:
    def __init__(self, api_key=None, url=None):
        self.api_key = api_key or os.getenv('GHOST_ADMIN_API_KEY', '')
        self.url = (url or os.getenv('GHOST_URL', 'https://hantu.satupersen.net')).rstrip('/')
        self.content_key = os.getenv('GHOST_CONTENT_API_KEY', '')
    
    def _generate_token(self):
        """
        Generate Ghost Admin API JWT token.
        Key format: {id}:{secret(hex)}
        Ghost expects the secret to be hex-decoded before HMAC signing.
        """
        if not self.api_key or ':' not in self.api_key:
            return None
        
        try:
            key_id, secret_hex = self.api_key.split(':', 1)
            # Secret is hex-encoded, decode to bytes
            secret_bytes = bytes.fromhex(secret_hex)
            
            now = int(time.time())
            payload = {
                'iat': now,
                'exp': now + 5 * 60,
                'aud': '/v3/admin/'
            }
            
            headers = {
                'kid': key_id,
                'typ': 'JWT',
                'alg': 'HS256'
            }
            
            token = pyjwt.encode(payload, secret_bytes, algorithm='HS256', headers=headers)
            return token
            
        except Exception as e:
            print(f"Error generating Ghost token: {e}")
            return None
    
    def create_post(self, title, content_html, slug=None, meta_description=None,
                    tags=None, status='draft', banner_url=None, feature_image=None):
        """
        Buat post baru di Ghost sebagai draft.
        """
        token = self._generate_token()
        if not token:
            return {
                'success': False,
                'error': 'Gagal generate token. Cek GHOST_ADMIN_API_KEY di .env'
            }
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Ghost {token}',
            'Accept-Version': 'v3'
        }
        
        # Ghost v3 perlu mobiledoc, bukan html langsung
        mobiledoc = json.dumps({
            'version': '0.3.1',
            'markups': [],
            'atoms': [],
            'cards': [['html', {'html': content_html}]],
            'sections': [[10, [0]]]
        })
        
        post = {
            'title': title,
            'mobiledoc': mobiledoc,
            'status': status,
        }
        
        if slug:
            post['slug'] = slug
        if meta_description:
            post['meta_description'] = meta_description
        if tags:
            post['tags'] = [{'name': t} for t in tags if t]
        if feature_image:
            post['feature_image'] = feature_image
        
        payload = {'posts': [post]}
        
        try:
            response = requests.post(
                f'{self.url}/ghost/api/v3/admin/posts/',
                headers=headers,
                json=payload,
                timeout=30
            )
            
            if response.status_code in [200, 201]:
                result = response.json()
                post_data = result.get('posts', [{}])[0]
                return {
                    'success': True,
                    'post_id': post_data.get('id'),
                    'post_url': post_data.get('url'),
                    'slug': post_data.get('slug'),
                    'status': post_data.get('status')
                }
            else:
                return {
                    'success': False,
                    'error': f'Ghost API {response.status_code}',
                    'detail': response.text[:500]
                }
                
        except requests.exceptions.ConnectionError:
            return {
                'success': False,
                'error': f'Tidak bisa terhubung ke {self.url}'
            }
        except Exception as e:
            return {
                'success': False,
                'error': f'Error: {str(e)}'
            }
    
    def create_post_sync(self, title, content, slug=None, meta_description=None,
                         tags=None, status='draft', banner_url=None):
        return self.create_post(title, content, slug, meta_description,
                               tags, status, banner_url)
    
    def list_posts(self, limit=30, status=None):
        """
        List posts from Ghost Admin API.
        status: None (all), 'draft', 'published'
        """
        token = self._generate_token()
        if not token:
            return []
        
        headers = {
            'Content-Type': 'application/json',
            'Authorization': f'Ghost {token}',
            'Accept-Version': 'v3'
        }
        
        params = {
            'limit': limit,
            'order': 'created_at DESC',
            'fields': 'id,title,slug,status,created_at'
        }
        if status:
            params['filter'] = f'status:{status}'
        
        try:
            response = requests.get(
                f'{self.url}/ghost/api/v3/admin/posts/',
                headers=headers,
                params=params,
                timeout=15
            )
            if response.status_code == 200:
                data = response.json()
                posts = []
                for p in data.get('posts', []):
                    posts.append({
                        'id': p.get('id', ''),
                        'title': p.get('title', ''),
                        'slug': p.get('slug', ''),
                        'status': p.get('status', ''),
                        'ghost_link': f"https://hantu.satupersen.net/ghost/#/editor/post/{p.get('id', '')}",
                        'created_at': p.get('created_at', '')
                    })
                return posts
            return []
        except Exception as e:
            print(f"Error listing posts: {e}")
            return []


class LarkNotifier:
    """Kirim notifikasi ke Lark via webhook."""
    
    def __init__(self, webhook_url=None):
        self.webhook_url = webhook_url or os.getenv('LARK_WEBHOOK_URL', '')
    
    def send_notification(self, message):
        """Kirim pesan teks ke Lark."""
        if not self.webhook_url or self.webhook_url == 'isi-nanti':
            print(f"[LARK] {message}")
            return {'success': False, 'error': 'Webhook belum diset'}
        
        try:
            # Lark bot webhook: POST JSON dengan msg_type=text
            payload = {
                'msg_type': 'text',
                'content': {
                    'text': message
                }
            }
            response = requests.post(
                self.webhook_url,
                json=payload,
                timeout=10
            )
            if response.status_code == 200:
                result = response.json()
                if result.get('code') == 0:
                    return {'success': True}
                else:
                    return {'success': False, 'error': f"Lark error: {result.get('msg', 'unknown')}"}
            else:
                return {'success': False, 'error': f"HTTP {response.status_code}"}
                
        except Exception as e:
            return {'success': False, 'error': str(e)}
    
    def send_batch_summary(self, stats):
        """Kirim ringkasan batch harian ke Lark - format sesuai contoh."""
        articles = stats.get('articles', [])
        skipped = stats.get('skipped', 0)
        duration = stats.get('duration', 'N/A')
        date_str = stats.get('date', datetime.now().strftime('%A, %d %b %Y'))
        total = stats.get('total', 0)
        success = stats.get('success', 0)
        
        # Header
        lines = [f"📝 *Blog Cron Harian - {date_str}*"]
        lines.append(f"✅ Selesai: {success}/{total} artikel")
        lines.append("")
        
        # Articles with Ghost editor links
        for a in articles[:14]:  # max 14 artikel (Lark batasan)
            title = a.get('title', '')
            ghost_id = a.get('ghost_post_id', '')
            if ghost_id:
                link = f"https://hantu.satupersen.net/ghost/#/editor/post/{ghost_id}"
                lines.append(f"• {title}")
                lines.append(f"  🔗 {link}")
            else:
                lines.append(f"• {title}")
        
        # Skip & duration
        if skipped > 0:
            lines.append("")
            lines.append(f"⏭ Skip (duplikat): {skipped}")
        lines.append("")
        lines.append(f"⏱ Durasi: {duration}")
        lines.append(f"📌 Review semua draft di: https://generator-henna-pi.vercel.app/dashboard")
        
        message = "\n".join(lines)
        return self.send_notification(message)


# Test
if __name__ == '__main__':
    # Test Lark
    notifier = LarkNotifier()
    result = notifier.send_notification("🧪 Test notifikasi Lark dari Blog Generator")
    print(f"Lark test: {result}")
    
    # Test Ghost (draft)
    publisher = GhostPublisher()
    result = publisher.create_post(
        title="Test Artikel dari Generator",
        content_html="<p>Ini artikel test.</p>",
        slug="test-artikel-generator",
        tags=['test'],
        status='draft'
    )
    print(f"Ghost test: {result}")
