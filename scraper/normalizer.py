"""Veri temizleme, normalizasyon, tekilleştirme ve gizlilik doğrulama modülü.

Projede değerlendirilen 'normalizasyon kalitesi' için:
1. Türkçe / İngilizce eş anlamlı çalışma alanlarını tek standart İngilizce terimde birleştirir.
   (Örn: 'Yapay Zeka', 'Yapay Zekâ', 'AI', 'Artificial intelligence' -> 'Artificial Intelligence')
2. Aşırı genel/gürültü terimleri ('Computer Science', 'Engineering', vb.) eler.
3. Akademisyen adlarındaki TÜMÜ BÜYÜK HARF sorununu Türkçe kurallarına göre düzeltir.
4. Unvanları standartlaştırır (Prof. Dr., Doç. Dr., Dr. Öğr. Üyesi, vb.).
5. E-posta, telefon ve fotoğraf URL'si gibi kişisel verilerin çıktıya sızmasını engeller.
"""

from __future__ import annotations

import re
from collections import Counter
from typing import Any

from scraper.models import Academic

# E-posta, telefon ve URL sızıntısı yakalama desenleri
EMAIL_PATTERN = re.compile(r"\S+@\S+\.\S+")
PHONE_PATTERN = re.compile(r"(\+90|0?\s*\(?\d{3}\)?[\s.-]*\d{3}[\s.-]*\d{2}[\s.-]*\d{2})")
URL_PATTERN = re.compile(r"(https?://|www\.)", re.IGNORECASE)

# Aşırı genel veya anlamsız alan etiketleri (tüm CS hocalarını tek düğümde toplamaması için)
STOP_AREAS: set[str] = {
    "computer science",
    "computer sciences",
    "general computer science",
    "computer engineering",
    "bilgisayar mühendisliği",
    "bilgisayar bilimleri",
    "engineering",
    "general engineering",
    "mühendislik",
    "engineering, computing & technology (eng)",
    "engineering computing & technology (eng)",
    "engineering and technology",
    "mühendislik ve teknoloji",
    "physical sciences",
    "natural sciences",
    "doğa bilimleri",
    "life sciences",
    "health sciences",
    "social sciences",
    "decision sciences",
    "mathematics",
    "applied mathematics",
    "general mathematics",
    "physics",
    "physics and astronomy",
    "medicine",
    "biology",
    "chemistry",
    "business",
    "economics",
    "psychology",
    "sociology",
    "geography",
    "history",
    "philosophy",
    "political science",
    "law",
    "art",
    "geology",
    "materials science",
    "environmental science",
    "electrical and electronic engineering",
    "engineering, electrical & electronic",
    "electrical engineering",
    "information systems, communication and control engineering",
    "computer science, interdisciplinary applications",
    "computer science interdisciplinary applications",
    "computer science applications",
    "computer science (miscellaneous)",
    "engineering (miscellaneous)",
    "engineering multidisciplinary",
    "engineering, multidisciplinary",
    "multidisciplinary",
    "multidisciplinary sciences",
    "natural sciences (sci)",
    "natural sciences, general",
    "natural sciences general",
    "social sciences & humanities",
    "social sciences and humanities",
    "social sciences (soc)",
    "social sciences general",
    "social sciences, general",
    "general social sciences",
    "social sciences interdisciplinary",
    "life sciences (life)",
    "technical sciences",
    "clinical medicine (med)",
    "agriculture & environment sciences (age)",
    "agriculture and environment sciences (age)",
    "arts & humanities (ahci)",
    "arts and humanities (ahci)",
    "other",
    "diğer",
    "tasarımı",
    "geliştirilmesi",
    "öğrenme",
    "e-posta",
    "eposta",
    "email",
    "homepage",
}

# Türkçe -> İngilizce ve eş anlamlı -> standart terim eşleştirme sözlüğü
# Anahtarlar küçük harfe indirgenmiş (casefold/lower) biçimdedir.
AREA_SYNONYMS: dict[str, str] = {
    # Yapay Zeka & Makine Öğrenmesi
    "yapay zeka": "Artificial Intelligence",
    "yapay zekâ": "Artificial Intelligence",
    "ai": "Artificial Intelligence",
    "artificial intelligence": "Artificial Intelligence",
    "computer science, artificial intelligence": "Artificial Intelligence",
    "computer science artificial intelligence": "Artificial Intelligence",
    "artificial intelligence, computer learning and pattern recognition": "Artificial Intelligence",
    "computer science, cybernetics": "Cybernetics",
    "computer science cybernetics": "Cybernetics",
    "computer science, theory & methods": "Computational Theory",
    "computer science theory & methods": "Computational Theory",
    "computer science software engineering": "Software Engineering",
    "computer science information systems": "Information Systems",
    "computer science hardware & architecture": "Computer Architecture",
    "information security and reliability": "Cybersecurity",
    "makine öğrenmesi": "Machine Learning",
    "makine öğrenimi": "Machine Learning",
    "yapay öğrenme": "Machine Learning",
    "uygulamalı makine öğrenmesi": "Machine Learning",
    "ml": "Machine Learning",
    "machine learning": "Machine Learning",
    "computer learning": "Machine Learning",
    "bilgisayarda öğrenme": "Machine Learning",
    "statistical machine learning": "Machine Learning",
    "federe öğrenme": "Federated Learning",
    "federated learning": "Federated Learning",
    "trustworthy ai": "Trustworthy AI",
    "üretici modeller": "Generative AI",
    "uçta yapay zeka": "Edge AI",
    "bilgisayar oyunlarında yapay zeka": "Artificial Intelligence",
    "derin öğrenme": "Deep Learning",
    "deep learning": "Deep Learning",
    "dl": "Deep Learning",
    "yapay sinir ağları": "Neural Networks",
    "yapay sinir ağları algoritmaları": "Neural Networks",
    "artificial neural networks": "Neural Networks",
    "neural networks": "Neural Networks",
    "pekiştirmeli öğrenme": "Reinforcement Learning",
    "pekistirmeli ögrenme": "Reinforcement Learning",
    "reinforcement learning": "Reinforcement Learning",
    "örüntü tanıma": "Pattern Recognition",
    "pattern recognition": "Pattern Recognition",
    "pattern recognition and analysis": "Pattern Recognition",
    "statistical and structural pattern recognition": "Pattern Recognition",
    "akıllı sistemler": "Intelligent Systems",
    "intelligent systems": "Intelligent Systems",
    "uzman sistemler": "Expert Systems",
    "expert systems": "Expert Systems",
    "bulanık mantık": "Fuzzy Logic",
    "fuzzy logic": "Fuzzy Logic",
    "fuzzy sets and systems": "Fuzzy Logic",
    "evrimsel hesaplama": "Evolutionary Computation",
    "evrimsel algoritmalar": "Evolutionary Computation",
    "genetik algoritmalar": "Evolutionary Computation",
    "evolutionary computation": "Evolutionary Computation",
    "evolutionary computing": "Evolutionary Computation",
    "evolutionary algorithms": "Evolutionary Computation",
    "genetic algorithms": "Evolutionary Computation",
    "metaheuristic": "Optimization",
    "metaheuristics": "Optimization",
    "heuristic methods": "Optimization",
    "sezgisel optimizasyon": "Optimization",
    "optimizasyon": "Optimization",
    "mathematical optimization": "Optimization",
    "optimization": "Optimization",
    "optimization theory and methods": "Optimization",
    "multiobjective optimization": "Optimization",
    "global optimization": "Optimization",
    "bilişsel hesaplama": "Cognitive Computing",
    "cognitive computing": "Cognitive Computing",
    # Bilgisayarlı Görü & Görüntü/Sinyal İşleme
    "bilgisayarlı görü": "Computer Vision",
    "bilgisayarlı görme": "Computer Vision",
    "bilgisayarla görü": "Computer Vision",
    "computer vision": "Computer Vision",
    "computer vision and pattern recognition": "Computer Vision",
    "vision and graphics": "Computer Vision",
    "cv": "Computer Vision",
    "görüntü işleme": "Image Processing",
    "sayısal görüntü işleme": "Image Processing",
    "yüz görüntüsü işleme": "Image Processing",
    "image processing": "Image Processing",
    "image and video processing": "Image Processing",
    "digital image processing": "Image Processing",
    "biomedical image processing": "Biomedical Image Processing",
    "medikal görüntü analizi": "Biomedical Image Processing",
    "sinyal işleme": "Signal Processing",
    "işaret işleme": "Signal Processing",
    "signal processing": "Signal Processing",
    "signal processing theory and methods": "Signal Processing",
    "biosignal processing": "Biosignal Processing",
    "biyomedikal sinyal işleme": "Biosignal Processing",
    "ses işleme": "Speech Processing",
    "konuşma işleme": "Speech Processing",
    "konuşma tanıma": "Speech Processing",
    "türkçe konuşmada sesbirim sürekliliği": "Speech Processing",
    "speech processing": "Speech Processing",
    "speech recognition": "Speech Processing",
    "speech analysis and processing techniques": "Speech Processing",
    "remote sensing": "Remote Sensing",
    "bilgisayar grafikleri": "Computer Graphics",
    "bilgisayar grafiği": "Computer Graphics",
    "computer graphics": "Computer Graphics",
    "computer graphics and computer-aided design": "Computer Graphics",
    "sanal gerçeklik": "Virtual and Augmented Reality",
    "artırılmış gerçeklik": "Virtual and Augmented Reality",
    "virtual reality": "Virtual and Augmented Reality",
    "augmented reality": "Virtual and Augmented Reality",
    # Doğal Dil İşleme & Bilgi Erişimi
    "doğal dil işleme": "Natural Language Processing",
    "bilişimsel dilbilim": "Natural Language Processing",
    "nlp": "Natural Language Processing",
    "natural language processing": "Natural Language Processing",
    "computational linguistics": "Natural Language Processing",
    "language and linguistics": "Natural Language Processing",
    "metin madenciliği": "Text Mining",
    "text mining": "Text Mining",
    "text/document processing": "Natural Language Processing",
    "bilgi erişimi": "Information Retrieval",
    "bilgi erişim": "Information Retrieval",
    "information retrieval": "Information Retrieval",
    "information storage and retrieval": "Information Retrieval",
    "anlamsal web": "Semantic Web",
    "semantic web": "Semantic Web",
    "bilgi grafikleri": "Knowledge Graphs",
    "knowledge graphs": "Knowledge Graphs",
    "large language models": "Large Language Models",
    "büyük dil modelleri": "Large Language Models",
    "büyük dil modelleri & otonom ajanlar": "Large Language Models",
    "rag tabanlı sistemler": "Large Language Models",
    # Veri Bilimi & Veri Tabanları
    "veri madenciliği": "Data Mining",
    "kümeleme algoritmaları": "Data Mining",
    "data mining": "Data Mining",
    "veri bilimi": "Data Science",
    "data science": "Data Science",
    "veri analizi": "Data Analytics",
    "veri analitiği": "Data Analytics",
    "data analytics": "Data Analytics",
    "büyük veri": "Big Data",
    "big data": "Big Data",
    "veri tabanı": "Database Systems",
    "veri tabanları": "Database Systems",
    "veritabanı": "Database Systems",
    "veritabanı sistemleri": "Database Systems",
    "veri tabanı sistemleri": "Database Systems",
    "dağıtık veritabanı sistemleri": "Database Systems",
    "data representation and storage": "Database Systems",
    "database": "Database Systems",
    "databases": "Database Systems",
    "database systems": "Database Systems",
    "data management": "Database Systems",
    "öneri sistemleri": "Recommender Systems",
    "recommender systems": "Recommender Systems",
    "sosyal ağ analizi": "Social Network Analysis",
    "social network analysis": "Social Network Analysis",
    "karmaşık ağlar": "Complex Networks",
    "complex networks": "Complex Networks",
    # Siber Güvenlik & Kriptografi & Ağlar
    "siber güvenlik": "Cybersecurity",
    "bilgi güvenliği": "Cybersecurity",
    "ağ güvenliği": "Cybersecurity",
    "bilgisayar güvenliği": "Cybersecurity",
    "computer security": "Cybersecurity",
    "computer security and reliability": "Cybersecurity",
    "information security": "Cybersecurity",
    "information system reliability": "Cybersecurity",
    "network security": "Cybersecurity",
    "cybersecurity": "Cybersecurity",
    "cyber security": "Cybersecurity",
    "hiding information": "Information Hiding",
    "kriptografi": "Cryptography",
    "şifreleme": "Cryptography",
    "kaotik şifreleme": "Cryptography",
    "cryptography": "Cryptography",
    "applied cryptography": "Cryptography",
    "gizlilik": "Privacy",
    "data privacy": "Privacy",
    "privacy": "Privacy",
    "blokzincir": "Blockchain",
    "blok zincir": "Blockchain",
    "blockchain": "Blockchain",
    "bilgisayar ağları": "Computer Networks",
    "bilgisayar aglari": "Computer Networks",
    "computer networks": "Computer Networks",
    "computer networks and communications": "Computer Networks",
    "communications and network protocols": "Computer Networks",
    "communication networks": "Computer Networks",
    "network architecture": "Computer Networks",
    "data routing": "Computer Networks",
    "kablosuz ağlar": "Wireless Networks",
    "kablosuz algılayıcı ağlar": "Wireless Networks",
    "wireless networks": "Wireless Networks",
    "wireless communication": "Wireless Networks",
    "wireless sensor networks": "Wireless Networks",
    "telecommunications": "Telecommunications",
    "telecommunication applications": "Telecommunications",
    "communication engineering": "Telecommunications",
    "communication system theory": "Telecommunications",
    "haberleşme": "Telecommunications",
    "nesnelerin interneti": "Internet of Things",
    "iot": "Internet of Things",
    "internet of things": "Internet of Things",
    # Sistemler, Mimari, Paralel & Dağıtık Hesaplama
    "dağıtık sistemler": "Distributed Systems",
    "distributed systems": "Distributed Systems",
    "distributed computing": "Distributed Systems",
    "paralel hesaplama": "Parallel Computing",
    "paralel ve dağıtık hesaplama": "Parallel Computing",
    "paralel computing": "Parallel Computing",
    "parallel computing": "Parallel Computing",
    "parallel algorithms": "Parallel Computing",
    "high performance computing": "High Performance Computing",
    "yüksek başarımlı hesaplama": "High Performance Computing",
    "hpc": "High Performance Computing",
    "bulut bilişim": "Cloud Computing",
    "cloud computing": "Cloud Computing",
    "uç hesaplama": "Edge Computing",
    "edge computing": "Edge Computing",
    "gömülü sistemler": "Embedded Systems",
    "embedded systems": "Embedded Systems",
    "bilgisayar mimarisi": "Computer Architecture",
    "bilgisayar donanımı": "Computer Architecture",
    "computer architecture": "Computer Architecture",
    "processor architectures": "Computer Architecture",
    "application based architecture": "Computer Architecture",
    "mikroişlemciler": "Computer Architecture",
    "hardware and architecture": "Computer Architecture",
    "equipment": "Computer Hardware",
    "computer hardware": "Computer Hardware",
    "memory and storage": "Computer Hardware",
    "input/output": "Computer Hardware",
    "sayısal tasarım": "Digital Logic Design",
    "logic design": "Digital Logic Design",
    "yeniden yapılandırılabilen bilişim": "Reconfigurable Computing",
    "computer science, hardware & architecture": "Computer Architecture",
    "işletim sistemleri": "Operating Systems",
    "operating systems": "Operating Systems",
    "gerçek zamanlı sistemler": "Real-Time Systems",
    "real-time systems": "Real-Time Systems",
    "kuantum hesaplama": "Quantum Computing",
    "quantum computing": "Quantum Computing",
    "quantum calculation": "Quantum Computing",
    # Yazılım Mühendisliği & Algoritmalar
    "yazılım mühendisliği": "Software Engineering",
    "yazılım analizi": "Software Engineering",
    "yazılım geliştirme metodolojileri": "Software Engineering",
    "yazılımda süreç iyileştirme standartları": "Software Engineering",
    "ampirik yazılım mühendisliği": "Software Engineering",
    "amprik yazılım mühendisliği": "Software Engineering",
    "software engineering": "Software Engineering",
    "software management": "Software Engineering",
    "software": "Software Engineering",
    "computer science, software engineering": "Software Engineering",
    "yazılım testi": "Software Testing",
    "software testing": "Software Testing",
    "nesneye dayalı sistemler": "Object-Oriented Systems",
    "programlama": "Programming Languages",
    "programlama dilleri": "Programming Languages",
    "grafik tabanlı programlama dilleri": "Programming Languages",
    "programming languages": "Programming Languages",
    "biçimsel doğrulama": "Formal Verification",
    "formal verification": "Formal Verification",
    "formal methods": "Formal Methods",
    "algoritmalar": "Algorithms",
    "algorithm": "Algorithms",
    "algorithms": "Algorithms",
    "algoritma analizi": "Algorithms",
    "veri yapıları": "Data Structures",
    "data structures": "Data Structures",
    "graf teorisi": "Graph Theory",
    "çizge kuramı": "Graph Theory",
    "graph theory": "Graph Theory",
    "hesaplama teorisi": "Computational Theory",
    "computational theory and mathematics": "Computational Theory",
    "theoretical computer science": "Computational Theory",
    "discrete mathematics": "Discrete Mathematics",
    "discrete mathematics and combinatorics": "Discrete Mathematics",
    "ayrık matematik": "Discrete Mathematics",
    # Robotik, İEB, Biyoinformatik, Çoklu Etmen & Diğer Standartlaştırmalar
    "robotik": "Robotics",
    "robotics": "Robotics",
    "robotics and mechatronics systems": "Robotics",
    "mechatronics": "Robotics",
    "mechatronic systems": "Robotics",
    "humanoid robots": "Robotics",
    "human and robot interaction": "Human-Robot Interaction",
    "otonom sistemler": "Autonomous Systems",
    "autonomous systems": "Autonomous Systems",
    "insan bilgisayar etkileşimi": "Human-Computer Interaction",
    "insan-bilgisayar etkileşimi": "Human-Computer Interaction",
    "hci": "Human-Computer Interaction",
    "human-computer interaction": "Human-Computer Interaction",
    "human computer interaction": "Human-Computer Interaction",
    "biyoinformatik": "Bioinformatics",
    "biyoenformatik": "Bioinformatics",
    "biocomputing": "Bioinformatics",
    "bioinformatics": "Bioinformatics",
    "computational biology": "Bioinformatics",
    "computational biology and bioinformatics": "Bioinformatics",
    "biyomedikal": "Biomedical Informatics",
    "biyomedikal mühendisliği": "Biomedical Informatics",
    "sağlık bilişimi": "Biomedical Informatics",
    "tıp bilişimi": "Biomedical Informatics",
    "tele-tıp": "Biomedical Informatics",
    "telemedicine": "Biomedical Informatics",
    "biomedical engineering": "Biomedical Informatics",
    "engineering, biomedical": "Biomedical Informatics",
    "engineering biomedical": "Biomedical Informatics",
    "bioengineering": "Biomedical Informatics",
    "biomedical technologies": "Biomedical Informatics",
    "health informatics": "Biomedical Informatics",
    "health information management": "Biomedical Informatics",
    "çok etmenli sistemler": "Multi-Agent Systems",
    "multi-agent systems": "Multi-Agent Systems",
    "bilgi sistemleri": "Information Systems",
    "bilgi sistemleri geliştirme": "Information Systems",
    "information systems": "Information Systems",
    "information systems and management": "Information Systems",
    "information technologies": "Information Systems",
    "informatics": "Information Systems",
    "computer science, information systems": "Information Systems",
    "management information systems": "Information Systems",
    "modelleme ve simülasyon": "Modeling and Simulation",
    "simulation": "Modeling and Simulation",
    "simülasyon": "Modeling and Simulation",
    "modeling and simulation": "Modeling and Simulation",
    "simulation and modelling": "Modeling and Simulation",
    "simulation, modelling and identification": "Modeling and Simulation",
    "performance modelling and evaluation": "Modeling and Simulation",
    "control and systems engineering": "Control Systems",
    "control and system engineering": "Control Systems",
    "automation & control systems": "Control Systems",
    "system theory: control": "Control Systems",
    "optimal control": "Control Systems",
    "controllers": "Control Systems",
    "endüstriyel kontrol": "Control Systems",
    "control systems": "Control Systems",
    "kontrol sistemleri": "Control Systems",
    "electrical and electronics engineering": "Electrical and Electronics Engineering",
    "engineering electrical & electronic": "Electrical and Electronics Engineering",
    "electronic": "Electrical and Electronics Engineering",
    "statistics, probability and uncertainty": "Statistics and Probability",
    "statistics & probability": "Statistics and Probability",
    "statistical analysis and applications": "Statistics and Probability",
    "statistics": "Statistics and Probability",
    "mathematics, applied": "Applied Mathematics",
    "mathematics applied": "Applied Mathematics",
    "mathematics, interdisciplinary applications": "Applied Mathematics",
    "mathematics interdisciplinary applications": "Applied Mathematics",
    "computational mathematics": "Applied Mathematics",
    "engineering, industrial": "Industrial Engineering",
    "engineering industrial": "Industrial Engineering",
    "education, scientific disciplines": "Science Education",
    "education scientific disciplines": "Science Education",
    "zaman serisi": "Time Series Analysis",
    "zaman serileri": "Time Series Analysis",
    "time series": "Time Series Analysis",
    "time series analysis": "Time Series Analysis",
    "otomasyon": "Control Systems",
    "biyomedikal teknolojileri": "Biomedical Informatics",
    "adli bilimler-kriminalistik": "Forensic Science",
    "physics, mathematical": "Mathematical Physics",
    "oyun-tabanlı öğrenme": "Game-Based Learning",
    "oyun tabanlı öğrenme": "Game-Based Learning",
    "endüstri 4.0": "Industry 4.0",
    "kestirimci bakım": "Predictive Maintenance",
    "proje yönetimi": "Project Management",
    "üretim planlaması": "Production Planning",
    "prosedürel üretim": "Procedural Generation",
    "uncertainity management": "Uncertainty Management",
    "3d impressions": "3D Printing",
}

TITLE_NORMALIZATION: list[tuple[re.Pattern[str], str]] = [
    # Önce daha spesifik unvanlar (Assoc./Asst./Doç./Dr. Öğr. Üyesi), en son Prof. Dr. kontrol edilmeli
    (re.compile(r"\b(doç\.?\s*dr\.?|assoc\.?\s*prof\.?|associate\s+professor|doçent)\b", re.I), "Doç. Dr."),
    (re.compile(r"\b(dr\.?\s*öğr\.?\s*üyesi|doktor\s+öğretim\s+üyesi|yrd\.?\s*doç|assist\.?\s*prof\.?|asst\.?\s*prof\.?|assistant\s+professor)\b", re.I), "Dr. Öğr. Üyesi"),
    (re.compile(r"\b(prof\.?\s*dr\.?|full\s+professor|professor|prof\.?|profesör)\b", re.I), "Prof. Dr."),
    (re.compile(r"\b(öğr\.?\s*gör\.?|öğretim\s+görevlisi|instructor|lecturer)\b", re.I), "Öğr. Gör."),
    (re.compile(r"\b(arş\.?\s*gör\.?|araştırma\s+görevlisi|research\s+assistant)\b", re.I), "Arş. Gör."),
    (re.compile(r"\b(faculty\s+member)\b", re.I), "Öğretim Üyesi"),
    (re.compile(r"\b(dr\.?)\b", re.I), "Dr."),
]


def turkish_lower(text: str) -> str:
    """Türkçe İ/I harflerini bozmadan küçük harfe çevirir."""
    return text.replace("İ", "i").replace("I", "ı").lower()


def turkish_title_case(name: str) -> str:
    """'BURAK FERİT AKTAN' gibi tamamı büyük isimleri Türkçe kurallarıyla biçimlendirir."""
    # Başta kalan '(Dr.)' gibi parantez içi unvan artıklarını temizle
    cleaned = re.sub(r"^\(\s*dr\.?\s*\)\s*", "", name, flags=re.IGNORECASE)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return ""
    words = cleaned.split(" ")
    fixed: list[str] = []
    for w in words:
        # Eğer kelime zaten karma büyüklükteyse (ör. 'McDonald' veya 'Özbayoğlu') koru,
        # tamamı büyük veya tamamı küçükse düzelt
        if w.isupper() or w.islower():
            low = turkish_lower(w)
            if not low:
                continue
            first = "İ" if low[0] == "i" else ("I" if low[0] == "ı" else low[0].upper())
            fixed.append(first + low[1:])
        else:
            fixed.append(w)
    return " ".join(fixed)


def normalize_title(raw_title: str) -> str:
    """Unvanları standart Türkçe akademik unvan biçimine çevirir."""
    cleaned = re.sub(r"\s+", " ", raw_title).strip()
    if not cleaned:
        return "Öğretim Üyesi"
    for pattern, canonical in TITLE_NORMALIZATION:
        if pattern.search(cleaned):
            return canonical
    return cleaned


def is_private_data(text: str) -> bool:
    """Metnin e-posta, telefon numarası veya URL içerip içermediğini kontrol eder."""
    return bool(
        EMAIL_PATTERN.search(text)
        or PHONE_PATTERN.search(text)
        or URL_PATTERN.search(text)
    )


def normalize_area_token(raw_area: str) -> list[str]:
    """Tek bir ham çalışma alanı metnini temizler, gerekirse böler ve standartlaştırır."""
    text = re.sub(r"\s+", " ", raw_area).strip(" .,:;-–—")
    if not text or len(text) < 2 or len(text) > 120:
        return []
    if is_private_data(text):
        return []

    # "Derin Öğrenme ve Makine Öğrenmesi" veya "Artificial Intelligence and Machine Learning"
    # gibi bileşik ifadeleri (sözlükte tam eşleşmesi yoksa) böl
    subparts = [text]
    en_low_full = text.lower()
    tr_low_full = turkish_lower(text)
    if en_low_full not in AREA_SYNONYMS and tr_low_full not in AREA_SYNONYMS:
        if " ve " in tr_low_full:
            candidate_parts = re.split(r"\s+ve\s+", text, flags=re.IGNORECASE)
            if all(len(p.strip()) >= 4 for p in candidate_parts):
                subparts = candidate_parts
        elif " and " in en_low_full and en_low_full not in STOP_AREAS:
            candidate_parts = re.split(r"\s+and\s+", text, flags=re.IGNORECASE)
            # Sadece her iki parça da bilinen bir alan veya makul uzunlukta ise böl
            if all(p.strip().lower() in AREA_SYNONYMS for p in candidate_parts):
                subparts = candidate_parts

    normalized_items: list[str] = []
    for part in subparts:
        clean = re.sub(r"\s+", " ", part).strip(" .,:;-–—")
        en_low = clean.lower()
        tr_low = turkish_lower(clean)
        if not clean or len(clean) < 2:
            continue

        # Doğrudan eş anlamlı sözlüğünde varsa (İngilizce veya Türkçe anahtarla) standart karşılığını al
        if en_low in AREA_SYNONYMS:
            normalized_items.append(AREA_SYNONYMS[en_low])
            continue
        if tr_low in AREA_SYNONYMS:
            normalized_items.append(AREA_SYNONYMS[tr_low])
            continue

        # Aşırı genel stop-word ise atla
        if en_low in STOP_AREAS or tr_low in STOP_AREAS:
            continue

        # Genel '&' -> 'and' standartlaştırması (örn. 'Astronomy & Astrophysics' -> 'Astronomy and Astrophysics')
        was_all_upper = clean.isupper()
        if "&" in clean:
            clean = re.sub(r"\s*&\s*", " and ", clean)
            en_low = clean.lower()
            tr_low = turkish_lower(clean)
            if en_low in AREA_SYNONYMS:
                normalized_items.append(AREA_SYNONYMS[en_low])
                continue
            if tr_low in AREA_SYNONYMS:
                normalized_items.append(AREA_SYNONYMS[tr_low])
                continue
            if en_low in STOP_AREAS or tr_low in STOP_AREAS:
                continue

        # "Computer Science, Artificial Intelligence" gibi WoS kalıplarından son kısmı al
        if en_low.startswith("computer science,"):
            sub = clean.split(",", 1)[1].strip()
            sub_en = sub.lower()
            sub_tr = turkish_lower(sub)
            if sub_en in AREA_SYNONYMS:
                normalized_items.append(AREA_SYNONYMS[sub_en])
            elif sub_tr in AREA_SYNONYMS:
                normalized_items.append(AREA_SYNONYMS[sub_tr])
            elif sub_en not in STOP_AREAS and len(sub) >= 3:
                normalized_items.append(sub.title())
            continue

        # Genel temiz başlık biçimi ('and'/'of' gibi bağlaçlar küçük kalır)
        if clean.islower() or clean.isupper() or was_all_upper:
            words = clean.title().split()
            minor = {"And", "Of", "In", "For", "On", "To", "With", "The"}
            clean = " ".join(
                w.lower() if (i > 0 and w in minor) else w
                for i, w in enumerate(words)
            )
        normalized_items.append(clean)

    return normalized_items


class DataNormalizer:
    """Ham akademisyen listesini temizler, normalleştirir, tekilleştirir ve raporlar."""

    def normalize(
        self, academics: list[Academic], drop_empty_areas: bool = True
    ) -> tuple[list[Academic], dict[str, Any]]:
        merged: dict[tuple[str, str], Academic] = {}
        stats: dict[str, Any] = {
            "raw_records": len(academics),
            "duplicates_merged": 0,
            "dropped_invalid_name": 0,
            "dropped_no_areas": 0,
            "privacy_filtered_tokens": 0,
            "final_records": 0,
        }

        for ac in academics:
            if not ac.name or is_private_data(ac.name):
                stats["dropped_invalid_name"] += 1
                continue

            clean_name = turkish_title_case(ac.name)
            clean_title = normalize_title(ac.title)
            if is_private_data(clean_title):
                clean_title = "Öğretim Üyesi"

            clean_areas: list[str] = []
            seen_areas: set[str] = set()
            for raw_a in ac.research_areas:
                if is_private_data(raw_a):
                    stats["privacy_filtered_tokens"] += 1
                    continue
                for norm_a in normalize_area_token(raw_a):
                    key = norm_a.lower()
                    if key not in seen_areas:
                        seen_areas.add(key)
                        clean_areas.append(norm_a)

            dedup_key = (ac.university.lower(), turkish_lower(clean_name))
            if dedup_key in merged:
                existing = merged[dedup_key]
                stats["duplicates_merged"] += 1
                existing_keys = {a.lower() for a in existing.research_areas}
                for area in clean_areas:
                    if area.lower() not in existing_keys:
                        existing.research_areas.append(area)
                        existing_keys.add(area.lower())
                if existing.title == "Öğretim Üyesi" and clean_title != "Öğretim Üyesi":
                    existing.title = clean_title
            else:
                merged[dedup_key] = Academic(
                    id=ac.id,
                    name=clean_name,
                    title=clean_title,
                    university=ac.university,
                    department=ac.department,
                    research_areas=clean_areas,
                    raw_areas=list(ac.raw_areas),
                    source=ac.source,
                )

        final_list: list[Academic] = []
        for ac in merged.values():
            if drop_empty_areas and not ac.research_areas:
                stats["dropped_no_areas"] += 1
                continue
            final_list.append(ac)

        # Sıralama ve temiz ID ataması (üniversite + ada göre deterministik)
        final_list.sort(key=lambda a: (a.university, a.name))
        uni_counters: Counter[str] = Counter()
        for ac in final_list:
            prefix = ac.id.split("_")[0]
            uni_counters[prefix] += 1
            ac.id = f"{prefix}_{uni_counters[prefix]:03d}"

        stats["final_records"] = len(final_list)
        return final_list, stats
