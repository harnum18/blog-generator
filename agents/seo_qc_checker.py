"""
SEO & QC Checker Agent
Memeriksa kualitas artikel sebelum publish
"""

import re

class SEOQCChecker:
    def __init__(self):
        self.seo_dimensions = {
            'keyword_di_judul': {'weight': 20, 'label': 'Keyword di judul'},
            'keyword_di_100_kata_pertama': {'weight': 20, 'label': 'Keyword di 100 kata pertama'},
            'meta_description': {'weight': 15, 'label': 'Meta description (120-150 karakter)'},
            'keyword_density': {'weight': 15, 'label': 'Keyword density 1-3%'},
            'faq_ada': {'weight': 15, 'label': 'FAQ minimal 3 pertanyaan'},
            'internal_link': {'weight': 10, 'label': 'Minimal 1 internal link'},
            'panjang_artikel': {'weight': 5, 'label': 'Panjang 800-1.500 kata'},
        }
        
        self.qc_dimensions = {
            'relevansi_topik': 'Konten sesuai dengan topik MPR',
            'tidak_ada_label_template': 'Tidak ada label template seperti "Key Takeaways"',
            'tidak_ada_cta_ai': 'AI tidak menulis promosi/CTA',
            'bahasa_sesuai_segmen': 'Gaya bahasa sesuai segmen (B2B/B2C)',
            'slug_valid': 'Slug lowercase, hyphens, tanpa kata sambung',
        }
    
    def check_seo(self, title, meta_description, content, keyword):
        """Check SEO 6 dimensi. Return score dan details."""
        scores = {}
        total_score = 0
        details = []
        
        # 1. Keyword di judul
        if keyword.lower() in title.lower():
            scores['keyword_di_judul'] = self.seo_dimensions['keyword_di_judul']['weight']
            details.append('✅ Keyword ditemukan di judul')
        else:
            scores['keyword_di_judul'] = 0
            details.append(f'❌ Keyword "{keyword}" tidak ada di judul')
        
        # 2. Keyword di 100 kata pertama
        first_100_words = ' '.join(content.split()[:100])
        if keyword.lower() in first_100_words.lower():
            scores['keyword_di_100_kata_pertama'] = self.seo_dimensions['keyword_di_100_kata_pertama']['weight']
            details.append('✅ Keyword ditemukan di 100 kata pertama')
        else:
            scores['keyword_di_100_kata_pertama'] = 0
            details.append('❌ Keyword tidak ada di 100 kata pertama')
        
        # 3. Meta description
        if meta_description and 120 <= len(meta_description) <= 155:
            scores['meta_description'] = self.seo_dimensions['meta_description']['weight']
            details.append(f'✅ Meta description: {len(meta_description)} karakter')
        else:
            scores['meta_description'] = 0
            length = len(meta_description) if meta_description else 0
            details.append(f'❌ Meta description {length} karakter (target: 120-150)')
        
        # 4. Keyword density
        word_count = len(content.split())
        keyword_count = content.lower().count(keyword.lower())
        density = (keyword_count / word_count * 100) if word_count > 0 else 0
        if 1 <= density <= 3:
            scores['keyword_density'] = self.seo_dimensions['keyword_density']['weight']
            details.append(f'✅ Keyword density: {density:.1f}% (target 1-3%)')
        else:
            scores['keyword_density'] = min(self.seo_dimensions['keyword_density']['weight'], max(0, self.seo_dimensions['keyword_density']['weight'] * (1 - abs(density - 2) / 2)))
            details.append(f'⚠️ Keyword density: {density:.1f}% (target 1-3%)')
        
        # 5. FAQ
        faq_count = len(re.findall(r'<h3>|##\s*FAQ|Q:|Pertanyaan', content))
        if faq_count >= 3:
            scores['faq_ada'] = self.seo_dimensions['faq_ada']['weight']
            details.append(f'✅ FAQ: {faq_count} pertanyaan')
        else:
            scores['faq_ada'] = self.seo_dimensions['faq_ada']['weight'] * (faq_count / 3)
            details.append(f'⚠️ FAQ: {faq_count} pertanyaan (minimal 3)')
        
        # 6. Internal link
        internal_links = len(re.findall(r'/blog/', content))
        if internal_links >= 1:
            scores['internal_link'] = self.seo_dimensions['internal_link']['weight']
            details.append(f'✅ Internal link: {internal_links} buah')
        else:
            scores['internal_link'] = 0
            details.append('❌ Tidak ada internal link (/blog/)')
        
        # 7. Panjang artikel
        if 800 <= word_count <= 1500:
            scores['panjang_artikel'] = self.seo_dimensions['panjang_artikel']['weight']
            details.append(f'✅ Panjang: {word_count} kata')
        else:
            scores['panjang_artikel'] = 0
            details.append(f'⚠️ Panjang: {word_count} kata (target 800-1.500)')
        
        total_score = sum(scores.values())
        
        return {
            'score': total_score,
            'max_score': sum(d['weight'] for d in self.seo_dimensions.values()),
            'details': details,
            'dimensions': scores,
            'passed': total_score >= 70
        }
    
    def check_qc(self, content, topic, segment='B2B'):
        """Check kualitas konten."""
        issues = []
        passed = True
        
        # 1. Tidak ada label template
        template_labels = ['Key Takeaways', 'Pembukaan', 'Identifikasi Masalah', 
                          'USP', 'Unique Selling Points', 'Pain Point', 'Section']
        for label in template_labels:
            if label.lower() in content.lower():
                issues.append(f'❌ Label template ditemukan: "{label}"')
                passed = False
        
        if not any(label.lower() in content.lower() for label in template_labels):
            issues.append('✅ Tidak ada label template')
        
        # 2. Tidak ada promosi/CTA dari AI
        promo_words = ['hubungi kami sekarang', 'daftar sekarang', 'promo terbatas',
                      'diskon', 'gratis konsultasi']
        found_promo = [w for w in promo_words if w in content.lower()]
        if found_promo:
            issues.append(f'⚠️ Promosi ditemukan: {found_promo}')
        
        # 3. Relevansi topik
        if topic.lower() in content.lower():
            issues.append(f'✅ Topik "{topic}" relevan dengan konten')
        else:
            issues.append(f'⚠️ Topik "{topic}" tidak ditemukan di konten')
        
        # 4. Slug check done elsewhere
        
        return {
            'passed': passed,
            'issues': issues,
            'needs_revision': not passed
        }
    
    def check_all(self, title, meta_description, content, keyword, topic, segment='B2B'):
        """Full SEO + QC check."""
        seo = self.check_seo(title, meta_description, content, keyword)
        qc = self.check_qc(content, topic, segment)
        
        return {
            'seo': seo,
            'qc': qc,
            'overall_passed': seo['passed'] and qc['passed'],
            'recommendations': seo['details'] + qc['issues']
        }


if __name__ == '__main__':
    checker = SEOQCChecker()
    title = "Psikotes Rekrutmen untuk HR di Jakarta"
    meta = "Panduan psikotes rekrutmen untuk HR: jenis, manfaat, biaya, dan cara memilih vendor."
    content = "Psikotes rekrutmen adalah serangkaian tes psikologi..." * 50
    result = checker.check_all(title, meta, content, 'psikotes rekrutmen', 'Psikotes Rekrutmen')
    print(f"SEO Score: {result['seo']['score']}/{result['seo']['max_score']}")
    print(f"QC Passed: {result['qc']['passed']}")
    print(f"Overall: {'✅ PASS' if result['overall_passed'] else '❌ NEEDS REVISION'}")
