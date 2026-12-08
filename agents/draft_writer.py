"""
Draft Writer Agent
Menulis artikel menggunakan OpenRouter AI (DeepSeek) berdasarkan template + topik MPR
"""

import os
import json
import random
import requests
from datetime import datetime
from dotenv import load_dotenv

load_dotenv()

# === 100 KOTA INDONESIA ===
KOTA = [
    'Jakarta', 'Surabaya', 'Bandung', 'Medan', 'Semarang', 'Makassar', 'Palembang',
    'Tangerang', 'Depok', 'Bekasi', 'Yogyakarta', 'Solo', 'Malang', 'Denpasar',
    'Batam', 'Pekanbaru', 'Bandar Lampung', 'Padang', 'Samarinda', 'Bogor',
    'Tasikmalaya', 'Pontianak', 'Serang', 'Jambi', 'Banjarmasin', 'Manado',
    'Kupang', 'Cirebon', 'Jayapura', 'Mataram', 'Kendari', 'Palu', 'Ambon',
    'Sukabumi', 'Bengkulu', 'Gorontalo', 'Mamuju', 'Ternate', 'Tanjung Pinang',
    'Banda Aceh', 'Palangkaraya', 'Pangkalpinang', 'Manokwari', 'Tarakan',
    'Lhokseumawe', 'Binjai', 'Dumai', 'Bukittinggi', 'Lubuklinggau',
    'Prabumulih', 'Metro', 'Cilegon', 'Cikarang', 'Karawang', 'Purwakarta',
    'Cilacap', 'Magelang', 'Salatiga', 'Sleman', 'Madiun', 'Kediri',
    'Mojokerto', 'Pasuruan', 'Probolinggo', 'Banyuwangi', 'Jember',
    'Gresik', 'Lamongan', 'Sidoarjo', 'Bali', 'Kuta', 'Ubud', 'Singaraja',
    'Bitung', 'Tomohon', 'Kotamobagu', 'Baubau', 'Palopo', 'Parepare',
    'Watampone', 'Sengkang', 'Rantepao', 'Makale', 'Tana Toraja',
    'Soppeng', 'Barru', 'Pinrang', 'Enrekang', 'Mamasa', 'Majene',
    'Polman', 'Mamuju Tengah', 'Pasangkayu', 'Polewali', 'Bone Bolango',
    'Blitar', 'Tulungagung', 'Trenggalek', 'Lumajang', 'Bondowoso',
    'Situbondo', 'Bangkalan', 'Sampang', 'Pamekasan', 'Sumenep'
]


class DraftWriter:
    def __init__(self, template_version='v1', template_dir=None):
        self.template_version = template_version
        if template_dir:
            self.template_dir = template_dir
        else:
            self.template_dir = os.path.join(os.path.dirname(__file__), '..', 'templates_artikel')
        self.api_key = os.getenv('OPENROUTER_API_KEY', '')
        self.model = os.getenv('AI_MODEL', 'deepseek/deepseek-v4-flash')
    
    def pick_city(self):
        return random.choice(KOTA)
    
    def _pick_product_info(self, product):
        info = {
            'Psikotes': {
                'segment': 'psikotes', 'banner': 'Psikotest.png',
                'cta_title': 'Konsultasi Gratis Kebutuhan Psikotes Perusahaan',
                'cta_wa': 'https://wa.me/6285150793079',
                'cta_form': 'https://forms.satupersen.net/asesmenb2b',
                'tone': 'Profesional, berbasis data',
                'target': 'HR dan Talent Manager'
            },
            'IHT': {
                'segment': 'iht', 'banner': 'IHT_SP.png',
                'cta_title': 'Diskusikan Kebutuhan Training untuk Tim Anda',
                'cta_wa': 'https://wa.me/6285150793079',
                'cta_form': 'https://forms.satupersen.net/iht',
                'tone': 'Hangat, kolaboratif',
                'target': 'Manager dan HR Development'
            },
            'SE': {
                'segment': 'se', 'banner': 'SE_SP.png',
                'cta_title': 'Undang Pembicara Satu Persen ke Acara Anda',
                'cta_wa': 'https://wa.me/6285150793079',
                'cta_form': 'https://forms.satupersen.net/needspeaker',
                'tone': 'Energik, inspiratif',
                'target': 'Event Organizer dan HR'
            }
        }
        for key in info:
            if key.lower() in product.lower():
                return info[key]
        return info['Psikotes']
    
    def _build_prompt(self, topic, product, city, product_info):
        """Buat prompt untuk AI."""
        if self.template_version == 'v1':
            return f"""Kamu adalah penulis blog B2B untuk Satu Persen, perusahaan psikologi dan pengembangan diri di Indonesia.

Tulis artikel blog B2B dalam Bahasa Indonesia dengan ketentuan WAJIB berikut:

TOPIK: {topic}
SEGMEN: {product}
KOTA: {city}
TEMPLATE: Direct Answer (paragraf 1 langsung jawab pertanyaan)

STRUKTUR WAJIB:
1. JUDUL (55-70 karakter) — masukkan keyword "{topic.lower()}" secara natural
2. META DESCRIPTION (120-150 karakter)
3. Paragraf 1 — jawab pertanyaan inti dalam 2-3 kalimat (DIRECT ANSWER)
4. H2: subjudul natural (bukan label template)
5. H2: subjudul natural — sertakan 1 sitasi dengan nama peneliti/buku/jurnal
6. H2: subjudul natural
7. FAQ — 3-5 pertanyaan dengan jawaban singkat
8. Kesimpulan

ATURAN:
- Gaya bahasa: {product_info['tone']}, sasaran: {product_info['target']}
- JANGAN gunakan label template seperti "Key Takeaways", "Pembukaan", "Identifikasi Masalah", "USP", "Pain Point"
- JANGAN tulis promosi atau CTA — CTA akan ditempel otomatis
- JANGAN buat testimoni palsu
- Panjang: 800-1.200 kata
- Bahasa Indonesia natural

Output: JSON dengan format:
{{{{
  "title": "judul artikel",
  "meta_description": "meta description",
  "content": "<p>paragraf 1</p><h2>subjudul</h2><p>isi</p>...",
  "slug": "slug-tanpa-kata-sambung"
}}}}
Hanya output JSON, tanpa teks lain."""
        
        else:
            return f"""Kamu adalah penulis blog B2B untuk Satu Persen, perusahaan psikologi dan pengembangan diri di Indonesia.

Tulis artikel blog B2B dalam Bahasa Indonesia dengan ketentuan WAJIB berikut:

TOPIK: {topic}
SEGMEN: {product}
KOTA: {city}
TEMPLATE: Problem-Solution (ceritakan masalah dulu, baru solusi)

STRUKTUR WAJIB:
1. JUDUL (50-65 karakter) — pakai format [Masalah]? [Solusi] untuk [Target]
2. META DESCRIPTION (120-150 karakter) — mulai dengan masalah, akhiri solusi
3. Paragraf 1 — gambarkan masalah relatable, fakta/statistik
4. H2: [masalah 1] — kenapa ini terjadi + data/sitasi
5. H2: [masalah 2] — dampak pada target
6. H2: [masalah 3] — yang sering terlewat
7. H2: Solusi — pendekatan yang terbukti efektif
8. FAQ — 3-5 pertanyaan (fokus pertanyaan yang menandakan minat beli)
9. Kesimpulan

ATURAN:
- Gaya bahasa: {product_info['tone']}, sasaran: {product_info['target']}
- Sertakan 1 sitasi konkret dengan nama peneliti/buku/jurnal
- JANGAN gunakan label template
- JANGAN tulis promosi atau CTA
- Panjang: 800-1.200 kata
- Bahasa Indonesia natural

Output: JSON dengan format:
{{{{
  "title": "judul artikel",
  "meta_description": "meta description",
  "content": "<p>...</p><h2>...</h2><p>...</p>...",
  "slug": "slug-tanpa-kata-sambung"
}}}}
Hanya output JSON, tanpa teks lain."""
    
    def write_draft(self, topic_data, api_key=None):
        """Tulis artikel via OpenRouter AI atau fallback."""
        product = topic_data.get('produk', topic_data.get('product', 'Psikotes'))
        topic = topic_data.get('topik', topic_data.get('topic', ''))
        city = self.pick_city()
        product_info = self._pick_product_info(product)
        
        # Coba pake AI
        key = api_key or self.api_key
        if key and key != 'sk-or-v1-isi-nanti':
            try:
                return self._call_ai(topic, product, city, product_info, key)
            except Exception as e:
                print(f"AI call failed: {e}, fallback to placeholder")
        
        # Fallback: placeholder
        return self._placeholder(topic, product, city, product_info)
    
    def _call_ai(self, topic, product, city, product_info, api_key):
        """Panggil OpenRouter API."""
        prompt = self._build_prompt(topic, product, city, product_info)
        
        response = requests.post(
            'https://api.openrouter.ai/v1/chat/completions',
            headers={
                'Authorization': f'Bearer {api_key}',
                'Content-Type': 'application/json',
                'HTTP-Referer': 'https://satupersen.net',
                'X-Title': 'Blog Generator Satu Persen'
            },
            json={
                'model': self.model,
                'messages': [
                    {'role': 'system', 'content': 'Kamu adalah penulis blog profesional. Output HANYA JSON. Tidak ada teks lain.'},
                    {'role': 'user', 'content': prompt}
                ],
                'temperature': 0.7,
                'max_tokens': 3000
            },
            timeout=120
        )
        
        if response.status_code != 200:
            raise Exception(f"OpenRouter API {response.status_code}: {response.text[:200]}")
        
        result = response.json()
        content = result['choices'][0]['message']['content']
        
        # Parse JSON dari response
        content = content.strip()
        if content.startswith('```'):
            content = content.split('\n', 1)[1]
            content = content.rsplit('```', 1)[0]
        content = content.strip()
        
        article = json.loads(content)
        
        return {
            'title': article.get('title', f'{topic} untuk {city}'),
            'meta_description': article.get('meta_description', f'Panduan {topic.lower()} untuk perusahaan di {city}.'),
            'content': article.get('content', '<p>Artikel sedang digenerate...</p>'),
            'slug': article.get('slug', f'{topic.lower().replace(" ", "-")}-{city.lower().replace(" ", "-")}'),
            'city': city,
            'segment': product_info['segment'],
            'banner': product_info['banner'],
            'cta_wa': product_info['cta_wa'],
            'cta_form': product_info['cta_form'],
            'product': product,
            'topic': topic,
            'generated_at': datetime.now().isoformat(),
            'template_version': self.template_version
        }
    
    def _placeholder(self, topic, product, city, product_info):
        """Fallback ketika AI tidak tersedia."""
        title = f'{topic} untuk Perusahaan di {city} — Panduan Lengkap'
        slug = f'{topic.lower().replace(" ", "-")}-{city.lower().replace(" ", "-")}'
        
        content = f"""<p>{topic} adalah layanan penting bagi perusahaan yang ingin meningkatkan kualitas SDM di {city}. Dengan pendekatan yang tepat, perusahaan bisa mendapatkan hasil maksimal dari investasi pengembangan karyawan.</p>

<h2>Apa Itu {topic}?</h2>
<p>{topic} adalah layanan profesional yang membantu perusahaan di {city} mengidentifikasi, mengukur, dan mengembangkan potensi karyawan secara objektif.</p>

<h2>Kenapa {topic} Penting untuk Perusahaan di {city}?</h2>
<p>{city} sebagai pusat bisnis yang berkembang membutuhkan SDM berkualitas. Tanpa {topic.lower()}, perusahaan berisiko kehilangan talenta terbaik.</p>

<h2>Manfaat {topic}</h2>
<ul>
<li>Meningkatkan kualitas rekrutmen dan seleksi karyawan</li>
<li>Mengidentifikasi potensi kepemimpinan di dalam tim</li>
<li>Mengurangi turnover karyawan</li>
<li>Meningkatkan produktivitas dan engagement tim</li>
</ul>

<h2>FAQ</h2>
<h3>Berapa biaya {topic.lower()}?</h3>
<p>Biaya bervariasi tergantung kebutuhan. Konsultasi gratis dengan tim Satu Persen.</p>

<h3>Berapa lama prosesnya?</h3>
<p>Disesuaikan dengan jadwal perusahaan Anda.</p>

<h3>Apakah bisa dilakukan secara online?</h3>
<p>Ya, Satu Persen menyediakan opsi online, hybrid, dan offline.</p>

<h2>Kesimpulan</h2>
<p>{topic} adalah investasi strategis untuk pengembangan SDM perusahaan di {city}.</p>"""
        
        return {
            'title': title, 'meta_description': f'Panduan lengkap {topic.lower()} untuk perusahaan di {city}.',
            'content': content, 'slug': slug, 'city': city, 'segment': product_info['segment'],
            'banner': product_info['banner'], 'cta_wa': product_info['cta_wa'],
            'cta_form': product_info['cta_form'], 'product': product, 'topic': topic,
            'generated_at': datetime.now().isoformat(), 'template_version': self.template_version
        }


if __name__ == '__main__':
    writer = DraftWriter('v1')
    draft = writer.write_draft({'produk': 'Psikotes', 'topik': 'Psikotes Rekrutmen'})
    print(f"Judul: {draft['title']}")
    print(f"Kota: {draft['city']}")
    print(f"Panjang: {len(draft['content'])} chars")
