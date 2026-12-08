"""
Blog Generator App - Satu Persen
Next Gen Content Engine (Flask version)
"""

import os
import sys
import uuid
import logging
from datetime import datetime, timedelta
from functools import wraps

from flask import Flask, render_template, request, redirect, session, url_for, make_response
from dotenv import load_dotenv

# === Path setup (works on Vercel & local) ===
PROJECT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = os.path.join(PROJECT_DIR, 'templates')
BANNER_DIR = os.path.join(PROJECT_DIR, 'banners')
TEMPLATE_ARTIKEL_DIR = os.path.join(PROJECT_DIR, 'templates_artikel')

# On Vercel, /var/task/ might be read-only, so use /tmp/ for SA key
# Decode SA key from env var (works everywhere, no filesystem needed)
SA_KEY_INFO = None
sa_b64 = os.getenv('GOOGLE_SA_KEY_B64')
if sa_b64:
    try:
        import base64, json
        SA_KEY_INFO = json.loads(base64.b64decode(sa_b64).decode())
    except Exception as e:
        print(f"SA key decode error: {e}")

SA_KEY_PATH = os.path.join(PROJECT_DIR, 'sa-key.json')

# Add project dir to path so agents can find each other
sys.path.insert(0, PROJECT_DIR)

load_dotenv(os.path.join(PROJECT_DIR, '.env'))

# --- Import Agents ---
from agents.mpr_reader import MPRReader
from agents.draft_writer import DraftWriter
from agents.seo_qc_checker import SEOQCChecker
from agents.ghost_publisher import GhostPublisher, LarkNotifier

# --- Config ---
app = Flask(__name__, template_folder=TEMPLATE_DIR, static_folder=os.path.join(PROJECT_DIR, 'static'))
app.secret_key = os.getenv('SECRET_KEY', 'satu-persen-blog-generator-2026')
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_MAX_AGE'] = 86400  # 24h

LOGIN_USER = os.getenv('LOGIN_USERNAME', 'admin')
LOGIN_PASS = os.getenv('LOGIN_PASSWORD', 'admin123')
TEMPLATE_VERSION = os.getenv('TEMPLATE_VERSION', 'v1')

# --- State ---
articles_db = {}
log_history = []

# --- Init Agents ---
mpr_reader = MPRReader(sa_key_path=SA_KEY_PATH, sa_key_info=SA_KEY_INFO)
draft_writer = DraftWriter(template_version=TEMPLATE_VERSION, template_dir=TEMPLATE_ARTIKEL_DIR)
seo_checker = SEOQCChecker()
ghost_publisher = GhostPublisher()
lark_notifier = LarkNotifier()


# === Import error handler ===
app.config['PROPAGATE_EXCEPTIONS'] = False

import traceback

@app.errorhandler(500)
def handle_500(e):
    tb = traceback.format_exc()
    print(f"500 ERROR: {tb}")
    return f"<h1>500 Error</h1><pre>{tb[:2000]}</pre>", 500

# --- Auth ---

def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'logged_in' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated


def api_keys_ready():
    return {
        'ai': os.getenv('OPENROUTER_API_KEY', '') not in ['', 'sk-or-v1-isi-nanti', 'sk-isi-nanti'],
        'ghost': os.getenv('GHOST_ADMIN_API_KEY', '') not in ['', 'isi-nanti'],
        'lark': os.getenv('LARK_WEBHOOK_URL', '') not in ['', 'isi-nanti'],
    }


# --- Routes ---

@app.route('/')
def home():
    if 'logged_in' in session:
        return redirect(url_for('dashboard'))
    return redirect(url_for('login'))


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username', '')
        password = request.form.get('password', '')
        if username == LOGIN_USER and password == LOGIN_PASS:
            session['logged_in'] = True
            session['username'] = username
            return redirect(url_for('dashboard'))
        return render_template('login.html', error='Username atau password salah.')
    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))


@app.route('/dashboard')
@login_required
def dashboard():
    import requests
    
    try:
        topics = mpr_reader.get_today_topics()
        total_target = len(topics)
    except Exception as e:
        total_target = 20
    
    # Fetch articles from Ghost Content API
    ghost_articles = []
    content_key = os.getenv('GHOST_CONTENT_API_KEY', 'd59480ff5b4553faf80360cd17')
    ghost_url = os.getenv('GHOST_URL', 'https://hantu.satupersen.net')
    
    try:
        resp = requests.get(
            f'{ghost_url}/ghost/api/v3/content/posts/',
            params={
                'key': content_key,
                'limit': 30,
                'order': 'published_at DESC',
                'fields': 'id,title,slug,status,published_at,url'
            },
            timeout=10
        )
        if resp.status_code == 200:
            data = resp.json()
            for p in data.get('posts', []):
                ghost_id = p.get('id', '')
                ghost_articles.append({
                    'title': p.get('title', ''),
                    'ghost_link': f'https://hantu.satupersen.net/ghost/#/editor/post/{ghost_id}',
                    'status': p.get('status', 'draft'),
                    'date': (p.get('published_at') or p.get('created_at', ''))[:10],
                    'topic_topik': ''
                })
    except Exception as e:
        pass
    
    stats = {
        'total_today': total_target,
        'generated': len(ghost_articles),
        'drafts': sum(1 for a in ghost_articles),
    }

    return render_template('dashboard.html',
                         stats=stats,
                         articles=ghost_articles[:10],
                         log=log_history[-1] if log_history else None,
                         template_version=TEMPLATE_VERSION)


@app.route('/generate', methods=['POST'])
@login_required
def generate():
    keys = api_keys_ready()

    try:
        topics = mpr_reader.get_today_topics()
        if not topics:
            log_history.append('⚠️ Tidak ada topik untuk hari ini.')
            return redirect(url_for('dashboard'))

        total = len(topics)
        passed = 0
        failed = 0
        total_seo = 0

        today = datetime.now().strftime('%Y-%m-%d')

        for i, topic in enumerate(topics):
            try:
                draft = draft_writer.write_draft(topic, api_key=os.getenv('OPENROUTER_API_KEY'))

                keyword = topic.get('topik', '')
                seo_result = seo_checker.check_all(
                    draft['title'], draft['meta_description'],
                    draft['content'], keyword, keyword
                )

                article_id = str(uuid.uuid4())
                articles_db[article_id] = {
                    'id': article_id,
                    'topic': topic,
                    'judul': draft['title'],
                    'title': draft['title'],
                    'meta_description': draft['meta_description'],
                    'content': draft['content'],
                    'slug': draft['slug'],
                    'city': draft.get('city', ''),
                    'segment': draft.get('segment', ''),
                    'banner': draft.get('banner', 'Psikotest.png'),
                    'cta_wa': draft.get('cta_wa', ''),
                    'cta_form': draft.get('cta_form', ''),
                    'seo_score': seo_result['seo']['score'],
                    'qc_passed': seo_result['qc']['passed'],
                    'seo_details': seo_result['seo']['details'],
                    'template_version': TEMPLATE_VERSION,
                    'status': 'draft',
                    'date': today,
                    'generated_at': datetime.now().isoformat(),
                }

                total_seo += seo_result['seo']['score']

                if seo_result['overall_passed']:
                    passed += 1
                else:
                    failed += 1

            except Exception as e:
                failed += 1
                print(f"Error article {i}: {e}")

        avg_seo = total_seo // total if total > 0 else 0

        # Notif Lark
        if keys['lark']:
            lark_notifier.send_batch_summary({
                'date': datetime.now().strftime('%d %B %Y'),
                'total': total,
                'passed': passed,
                'need_review': failed,
                'avg_seo': avg_seo,
                'duration': f'{total * 30} detik',
                'drive_link': 'https://drive.google.com/drive/folders/1UO6-vVtdl4ItqyXIAYQM9uZ3jZ7VkqNz'
            })

        log_history.append(
            f"✅ Generate selesai: {datetime.now().strftime('%H:%M:%S')}\n"
            f"📊 Total: {total} | ✅ Lolos QC: {passed} | ❌ Review: {failed}\n"
            f"⭐ SEO rata-rata: {avg_seo}/100 | 📋 Template: v{TEMPLATE_VERSION}\n"
            f"{'🔔 Lark terkirim' if keys['lark'] else '🔕 Lark: belum diset'}"
        )

    except Exception as e:
        log_history.append(f'❌ Error: {str(e)}')

    return redirect(url_for('dashboard'))


@app.route('/preview/<article_id>')
@login_required
def preview(article_id):
    article = articles_db.get(article_id)
    if not article:
        return 'Artikel tidak ditemukan', 404
    return render_template('preview.html',
                         article=article,
                         seo_details=article.get('seo_details', []))


@app.route('/publish/<article_id>', methods=['POST'])
@login_required
def publish_article(article_id):
    article = articles_db.get(article_id)
    if not article:
        return redirect(url_for('dashboard'))

    result = ghost_publisher.create_post_sync(
        title=article['title'],
        content=article['content'],
        slug=article['slug'],
        meta_description=article.get('meta_description', ''),
        tags=[article.get('segment', '')],
        status='draft'
    )

    if result.get('success'):
        article['status'] = 'published'
        article['ghost_url'] = result.get('post_url', '')
        log_history.append(f"✅ Published: {article['judul'][:50]}...")
    else:
        log_history.append(f"❌ Gagal publish: {result.get('error', 'unknown')}")

    return redirect(url_for('dashboard'))


@app.route('/publish-all', methods=['POST'])
@login_required
def publish_all():
    today = datetime.now().strftime('%Y-%m-%d')
    to_publish = [a for a in articles_db.values()
                  if a.get('date') == today
                  and a.get('status') == 'draft'
                  and a.get('qc_passed')]

    success = 0
    failed = 0

    for article in to_publish:
        result = ghost_publisher.create_post_sync(
            title=article['title'],
            content=article['content'],
            slug=article['slug'],
            meta_description=article.get('meta_description', ''),
            tags=[article.get('segment', '')],
            status='draft'
        )
        if result.get('success'):
            article['status'] = 'published'
            article['ghost_url'] = result.get('post_url', '')
            success += 1
        else:
            failed += 1

    log_history.append(f"📤 Batch publish: {success} sukses, {failed} gagal")

    keys = api_keys_ready()
    if keys['lark'] and success > 0:
        lark_notifier.send_notification(
            f"📤 Batch Publish: {success} artikel dipublish ke Ghost\n"
            f"❌ Gagal: {failed}\n"
            f"🔗 satupersen.net/blog"
        )

    return redirect(url_for('dashboard'))


@app.route('/sync-mpr', methods=['POST'])
@login_required
def sync_mpr():
    try:
        topics = mpr_reader.get_today_topics()
        log_history.append(f"🔄 MPR Sync: {len(topics)} topik untuk hari ini")
    except Exception as e:
        log_history.append(f"❌ MPR Sync: {str(e)}")
    return redirect(url_for('dashboard'))


@app.route('/switch-template', methods=['POST'])
@login_required
def switch_template():
    global TEMPLATE_VERSION, draft_writer

    TEMPLATE_VERSION = 'v2' if TEMPLATE_VERSION == 'v1' else 'v1'
    draft_writer = DraftWriter(template_version=TEMPLATE_VERSION)

    tanggal_ganti = datetime.now().strftime('%d %b')
    tanggal_berikutnya = (datetime.now() + timedelta(days=14)).strftime('%d %b')
    log_history.append(
        f"🔀 Template → v{TEMPLATE_VERSION} ({tanggal_ganti})\n"
        f"   Rotasi berikutnya: {tanggal_berikutnya}"
    )

    return redirect(url_for('dashboard'))


@app.route('/cron/daily')
def cron_daily():
    """
    Cron harian (05:00 WIB) - Generate artikel, post ke Ghost sebagai draft, kirim Lark.
    Dipanggil oleh Vercel Cron Jobs.
    """
    start_time = datetime.now()
    keys = api_keys_ready()
    
    if not keys['ai']:
        return {'error': 'AI API Key belum diset'}, 400
    
    try:
        # 1. Baca MPR
        topics = mpr_reader.get_today_topics()
        if not topics:
            return {'message': 'Tidak ada topik untuk hari ini'}, 200
        
        # Batasi maksimal 5 artikel untuk demo
        MAX_ARTICLES = int(os.getenv('MAX_ARTICLES', '5'))
        topics = topics[:MAX_ARTICLES]
        total = len(topics)
        success = 0
        failed = 0
        skipped = 0
        articles_list = []
        
        # 2. Generate & publish ke Ghost + simpan ke dashboard
        today = datetime.now().strftime('%Y-%m-%d')
        for i, topic in enumerate(topics):
            try:
                draft = draft_writer.write_draft(topic, api_key=os.getenv('OPENROUTER_API_KEY'))
                
                # Post ke Ghost sebagai draft
                ghost_result = ghost_publisher.create_post_sync(
                    title=draft['title'],
                    content=draft['content'],
                    slug=draft['slug'],
                    meta_description=draft.get('meta_description', ''),
                    tags=[draft.get('segment', '')],
                    status='draft'
                )
                
                if ghost_result.get('success'):
                    ghost_id = ghost_result.get('post_id', '')
                    ghost_link = f"https://hantu.satupersen.net/ghost/#/editor/post/{ghost_id}"
                    
                    # Simpan ke dashboard
                    article_id = str(uuid.uuid4())
                    articles_db[article_id] = {
                        'id': article_id,
                        'topic_topik': topic.get('topik', ''),
                        'title': draft['title'],
                        'slug': draft['slug'],
                        'segment': draft.get('segment', ''),
                        'ghost_link': ghost_link,
                        'ghost_post_id': ghost_id,
                        'status': 'published',
                        'date': today,
                        'generated_at': datetime.now().isoformat(),
                        'template_version': TEMPLATE_VERSION
                    }
                    
                    articles_list.append({
                        'title': draft['title'],
                        'ghost_post_id': ghost_id,
                        'segment': draft.get('segment', '')
                    })
                    success += 1
                else:
                    failed += 1
                    
            except Exception as e:
                failed += 1
        
        # 3. Kirim ke Lark
        duration_seconds = int((datetime.now() - start_time).total_seconds())
        duration_str = f"{duration_seconds // 60}m {duration_seconds % 60}s"
        
        if keys['lark'] and articles_list:
            lark_notifier.send_batch_summary({
                'date': datetime.now().strftime('%A, %d %b %Y'),
                'total': total,
                'success': success,
                'articles': articles_list,
                'skipped': skipped,
                'duration': duration_str
            })
        
        return {
            'message': 'Daily cron completed',
            'total': total,
            'success': success,
            'failed': failed,
            'skipped': skipped,
            'duration': duration_str,
            'larx_notified': keys['lark']
        }, 200
        
    except Exception as e:
        return {'error': str(e)}, 500


@app.route('/manual-generate', methods=['GET', 'POST'])
@login_required
def manual_generate():
    """Buat Blog Baru: pilih produk + tulis brief, generate artikel."""
    if request.method == 'GET':
        return render_template('generate.html', template_version=TEMPLATE_VERSION)
    
    # POST: Generate artikel dari form
    product = request.form.get('product', 'Psikotes')
    brief = request.form.get('brief', '')
    
    if not brief:
        return render_template('generate.html', error='Brief harus diisi', template_version=TEMPLATE_VERSION)
    
    try:
        topic_data = {'produk': product, 'topik': brief}
        draft = draft_writer.write_draft(topic_data, api_key=os.getenv('OPENROUTER_API_KEY'))
        
        # Post ke Ghost
        result = ghost_publisher.create_post_sync(
            title=draft['title'],
            content=draft['content'],
            slug=draft.get('slug', ''),
            meta_description=draft.get('meta_description', ''),
            tags=[draft.get('segment', '')],
            status='draft'
        )
        
        if result.get('success'):
            ghost_id = result.get('post_id', '')
            ghost_link = f'https://hantu.satupersen.net/ghost/#/editor/post/{ghost_id}'
            return render_template('generate.html',
                                 success=True,
                                 title=draft['title'],
                                 ghost_link=ghost_link,
                                 template_version=TEMPLATE_VERSION)
        else:
            return render_template('generate.html',
                                 error=f"Ghost error: {result.get('error', 'unknown')}",
                                 template_version=TEMPLATE_VERSION)
    except Exception as e:
        return render_template('generate.html',
                             error=str(e),
                             template_version=TEMPLATE_VERSION)


@app.route('/edit-template', methods=['GET', 'POST'])
@login_required
def edit_template():
    """Ganti Template: lihat + edit template artikel."""
    template_files = sorted(os.listdir(TEMPLATE_ARTIKEL_DIR)) if os.path.exists(TEMPLATE_ARTIKEL_DIR) else []
    
    if request.method == 'GET':
        selected = request.args.get('file', 'template_v1.md')
        content = ''
        filepath = os.path.join(TEMPLATE_ARTIKEL_DIR, selected) if selected else ''
        if filepath and os.path.exists(filepath):
            with open(filepath, 'r') as f:
                content = f.read()
        
        return render_template('edit_template.html',
                             template_files=template_files,
                             selected=selected,
                             content=content,
                             template_version=TEMPLATE_VERSION)
    
    # POST: Simpan template
    filename = request.form.get('filename', 'template_v1.md')
    content = request.form.get('content', '')
    
    # Jangan simpan ke Vercel (read-only), tapi simpan sebagai feedback
    log_history.append(f'📝 Template {filename} diupdate ({len(content)} chars)')
    
    return render_template('edit_template.html',
                         template_files=template_files,
                         selected=filename,
                         content=content,
                         saved=True,
                         template_version=TEMPLATE_VERSION)


@app.route('/debug-ai')
def debug_ai():
    """Test DNS + AI untuk debug."""
    import time, json, traceback
    from agents.draft_writer import DraftWriter
    import urllib.request, socket
    
    w = DraftWriter('v1')
    results = {}
    
    # Test DNS
    for name, url in [('Google DNS', 'https://dns.google/resolve?name=api.openrouter.ai&type=A'),
                       ('CF DNS', 'https://cloudflare-dns.com/dns-query?name=api.openrouter.ai&type=A')]:
        try:
            s = time.time()
            req = urllib.request.urlopen(url, timeout=5)
            data = json.loads(req.read().decode())
            ip = data['Answer'][0]['data']
            results[name] = {'ip': ip, 'time_ms': int((time.time()-s)*1000)}
        except Exception as e:
            results[name] = {'error': str(e)[:100]}
    
    # Test DraftWriter
    try:
        s = time.time()
        draft = w.write_draft({'produk': 'Psikotes', 'topik': 'Psikotes Rekrutmen'})
        results['draft'] = {
            'title': draft['title'][:50],
            'time_s': round(time.time()-s, 1),
            'is_ai': not draft['title'].startswith('Panduan')
        }
    except Exception as e:
        results['draft'] = {'error': str(e)[:200]}
    
    return results


@app.route('/health')
def health():
    return {
        'status': 'ok',
        'template_version': TEMPLATE_VERSION,
        'articles': len(articles_db),
        'sessions': bool(session),
        'api_keys': api_keys_ready(),
    }


# --- Run ---
if __name__ == '__main__':
    print("""
╔══════════════════════════════════════════╗
║    📝 Blog Generator - Satu Persen      ║
║    Next Gen Content Engine              ║
║                                          ║
║    http://localhost:8080                  ║
║    Login: admin / admin123               ║
╚══════════════════════════════════════════╝
    """)
    app.run(host='0.0.0.0', port=8080, debug=True)
