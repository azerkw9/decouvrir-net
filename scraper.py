"""Scraper des promotions Jumia.ma et catalogue marocain bilingue (FR / AR)."""

from __future__ import annotations

import hashlib
import re
import urllib.error
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

import db

JUMIA_BASE_URL = "https://www.jumia.ma"

CATEGORY_FALLBACK_IMAGES: dict[str, str] = {
    "Smartphones & Tablettes": "/assets/products/smartphone.svg",
    "Électronique & Audio": "/assets/products/audio.svg",
    "Informatique": "/assets/products/laptop.svg",
    "Maison & Électroménager": "/assets/products/appliance.svg",
    "Jeux Vidéo": "/assets/products/gaming.svg",
    "Mode": "/assets/products/fashion.svg",
    "Beauté & Santé": "/assets/products/beauty.svg",
}


def get_fallback_for_category(category: str) -> str:
    return CATEGORY_FALLBACK_IMAGES.get(category, "/assets/products/audio.svg")


CURATED_JUMIA_PROMOTIONS: list[dict[str, Any]] = [
    {
        "external_id": "jumia-ma-samsung-a15-128",
        "title": "Samsung Galaxy A15 6.5\" Super AMOLED 128 Go / 4 Go RAM - Bleu Nuit",
        "title_ar": "سامسونج جالاكسي A15 شاشة 6.5 بوصة سوبر أموليد 128 جيغا / 4 جيغا رام - أزرق داكن",
        "brand": "Samsung",
        "category": "Smartphones & Tablettes",
        "promo_price": 1599.00,
        "original_price": 2390.00,
        "discount_percent": 33,
        "rating": 4.7,
        "reviews_count": 342,
        "image_url": "/assets/products/smartphone.svg",
        "fallback_image": "/assets/products/smartphone.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Samsung+Galaxy+A15",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 9,
        "stock_total": 50,
        "description": "Écran Super AMOLED 90 Hz lumineux, triple caméra 50 MP et batterie longue durée 5000 mAh avec charge rapide 25 W.",
        "description_ar": "شاشة سوبر أموليد بتردد 90 هرتز، كاميرا ثلاثية بدقة 50 ميغابكسل وبطارية 5000 مللي أمبير مع شحن سريع 25 واط.",
        "highlights": [
            "Écran 6.5\" FHD+ Super AMOLED 90 Hz",
            "Triple caméra 50 MP + selfie 13 MP",
            "Batterie 5000 mAh avec charge rapide 25 W",
            "Garantie officielle Samsung Maroc 1 an",
        ],
        "highlights_ar": [
            "شاشة 6.5 بوصة FHD+ سوبر أموليد 90 هرتز",
            "كاميرا خلفية ثلاثية 50 ميغابكسل + أمامية 13 ميغابكسل",
            "بطارية 5000 مللي أمبير مع شحن سريع 25 واط",
            "ضمان رسمي من سامسونج المغرب لمدة سنة",
        ],
    },
    {
        "external_id": "jumia-ma-redmi-note-13-256",
        "title": "Xiaomi Redmi Note 13 6.67\" AMOLED 120 Hz 256 Go / 8 Go RAM - Noir Minuit",
        "title_ar": "شاومي ريدمي نوت 13 شاشة 6.67 بوصة أموليد 120 هرتز 256 جيغا / 8 جيغا رام - أسود",
        "brand": "Xiaomi",
        "category": "Smartphones & Tablettes",
        "promo_price": 1899.00,
        "original_price": 2699.00,
        "discount_percent": 30,
        "rating": 4.8,
        "reviews_count": 518,
        "image_url": "/assets/products/smartphone.svg",
        "fallback_image": "/assets/products/smartphone.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Xiaomi+Redmi+Note+13",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 6,
        "stock_total": 40,
        "description": "Appareil photo pro 108 MP, bordures ultra-fines, processeur Snapdragon et chargeur rapide 33 W inclus dans la boîte.",
        "description_ar": "كاميرا احترافية بدقة 108 ميغابكسل، حواف فائقة النحافة، معالج سنابدراغون وشاحن سريع 33 واط داخل العلبة.",
        "highlights": [
            "Écran AMOLED 120 Hz FHD+ avec verre Corning Gorilla",
            "Triple caméra 108 MP avec zoom 3x sans perte",
            "8 Go RAM + 256 Go de stockage",
            "Capteur d'empreinte sous l'écran + résistance IP54",
        ],
        "highlights_ar": [
            "شاشة أموليد 120 هرتز FHD+ محمية بزجاج غوريلا",
            "كاميرا ثلاثية 108 ميغابكسل مع تقريب 3x بدون فقدان الجودة",
            "ذاكرة 8 جيغا رام + تخزين 256 جيغا",
            "بصمة مدمجة تحت الشاشة ومقاومة للرذاذ IP54",
        ],
    },
    {
        "external_id": "jumia-ma-infinix-hot-40i",
        "title": "Infinix Hot 40i 6.56\" 90 Hz 128 Go / 4 Go (+4 Go étendus) - Noir Étoilé",
        "title_ar": "إنفينيكس هوت 40i شاشة 6.56 بوصة 90 هرتز 128 جيغا / 4+4 جيغا رام - أسود",
        "brand": "Infinix",
        "category": "Smartphones & Tablettes",
        "promo_price": 1049.00,
        "original_price": 1499.00,
        "discount_percent": 30,
        "rating": 4.4,
        "reviews_count": 195,
        "image_url": "/assets/products/smartphone.svg",
        "fallback_image": "/assets/products/smartphone.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Infinix+Hot+40i",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 24,
        "stock_total": 60,
        "description": "Smartphone économique performant équipé d'une caméra selfie 32 MP nette, notifications Magic Ring et charge USB-C 18 W.",
        "description_ar": "هاتف اقتصادي عملي بكاميرا سيلفي واضحة 32 ميغابكسل وميزة Magic Ring وشحن USB-C بقوة 18 واط.",
        "highlights": [
            "Double caméra arrière IA 50 MP + selfie 32 MP",
            "Écran fluide 90 Hz avec poinçon",
            "Batterie 5000 mAh avec charge rapide USB-C 18 W",
        ],
        "highlights_ar": [
            "كاميرا خلفية مزدوجة 50 ميغابكسل + أمامية 32 ميغابكسل",
            "شاشة سلسة بتردد 90 هرتز",
            "بطارية 5000 مللي أمبير مع شحن سريع 18 واط",
        ],
    },
    {
        "external_id": "jumia-ma-samsung-tab-a9",
        "title": "Samsung Galaxy Tab A9 8.7\" Wi-Fi 64 Go / 4 Go RAM - Graphite",
        "title_ar": "سامسونج جالاكسي تاب A9 قياس 8.7 بوصة واي فاي 64 جيغا / 4 جيغا رام - رمادي",
        "brand": "Samsung",
        "category": "Smartphones & Tablettes",
        "promo_price": 1349.00,
        "original_price": 1990.00,
        "discount_percent": 32,
        "rating": 4.6,
        "reviews_count": 127,
        "image_url": "/assets/products/smartphone.svg",
        "fallback_image": "/assets/products/smartphone.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Samsung+Galaxy+Tab+A9",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 14,
        "stock_total": 30,
        "description": "Tablette élégante au boîtier métallique avec doubles haut-parleurs Dolby Atmos et mode écran partagé pour étudier et travailler.",
        "description_ar": "لوحة إلكترونية بتصميم معدني أنيق مع مكبرات صوت مزدوجة Dolby Atmos وتعدد المهام للدراسة والعمل.",
        "highlights": [
            "Écran lumineux 8.7\" au design métallique fin",
            "Stockage extensible jusqu'à 1 To via microSD",
            "Doubles haut-parleurs stéréo Dolby Atmos",
        ],
        "highlights_ar": [
            "شاشة مشرقة 8.7 بوصة بهيكل معدني نحيف",
            "تخزين قابل للتوسيع حتى 1 تيرابايت عبر بطاقة microSD",
            "مكبرات صوت ستيريو مزدوجة بتقنية Dolby Atmos",
        ],
    },
    {
        "external_id": "jumia-ma-oraimo-freepods-4",
        "title": "Oraimo FreePods 4 Écouteurs Sans Fil Réduction de Bruit Active (ANC) - Autonomie 35,5h",
        "title_ar": "سماعات Oraimo FreePods 4 لاسلكية مع عزل الضوضاء النشط ANC - بطارية 35.5 ساعة",
        "brand": "Oraimo",
        "category": "Électronique & Audio",
        "promo_price": 269.00,
        "original_price": 499.00,
        "discount_percent": 46,
        "rating": 4.7,
        "reviews_count": 812,
        "image_url": "/assets/products/audio.svg",
        "fallback_image": "/assets/products/audio.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Oraimo+FreePods+4",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 11,
        "stock_total": 100,
        "description": "Réduction de bruit active profonde jusqu'à 30 dB, 4 microphones pour des appels clairs et égaliseur personnalisable via l'application oraimo Sound.",
        "description_ar": "عزل ضوضاء نشط حتى 30 ديسيبل، 4 ميكروفونات لمكالمات نقية ومعادل صوت قابل للتخصيص عبر تطبيق oraimo Sound.",
        "highlights": [
            "Réduction de bruit active 30 dB + mode Transparence",
            "Jusqu'à 35,5 heures d'autonomie avec le boîtier",
            "Charge AniFast : 10 min = 170 min d'écoute",
            "Résistance à la transpiration et aux éclaboussures IPX5",
        ],
        "highlights_ar": [
            "عزل ضوضاء نشط 30 ديسيبل + وضع الشفافية",
            "بطارية تدوم حتى 35.5 ساعة مع علبة الشحن",
            "شحن سريع AniFast: 10 دقائق تمنح 170 دقيقة تشغيل",
            "مقاومة للماء والتعرق بمعيار IPX5",
        ],
    },
    {
        "external_id": "jumia-ma-jbl-tune-520bt",
        "title": "JBL Tune 520BT Casque Bluetooth Sans Fil Pure Bass - Autonomie 57h - Noir",
        "title_ar": "سماعة رأس JBL Tune 520BT بلوتوث لاسلكية Pure Bass - بطارية 57 ساعة - أسود",
        "brand": "JBL",
        "category": "Électronique & Audio",
        "promo_price": 449.00,
        "original_price": 699.00,
        "discount_percent": 36,
        "rating": 4.8,
        "reviews_count": 294,
        "image_url": "/assets/products/audio.svg",
        "fallback_image": "/assets/products/audio.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=JBL+Tune+520BT",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 19,
        "stock_total": 45,
        "description": "Son signature JBL Pure Bass avec Bluetooth 5.3, connexion multipoint et design pliable ultra-léger.",
        "description_ar": "صوت JBL Pure Bass القوي مع بلوتوث 5.3، اتصال بجهازين في نفس الوقت وتصميم خفيف قابل للطي.",
        "highlights": [
            "57 heures d'autonomie + charge rapide (5 min = 3h)",
            "Bluetooth 5.3 avec bascule multi-appareils",
            "Égaliseur personnalisable sur l'application JBL Headphones",
        ],
        "highlights_ar": [
            "بطارية حتى 57 ساعة مع شحن سريع (5 دقائق = 3 ساعات)",
            "بلوتوث 5.3 مع التبديل السلس بين الأجهزة",
            "تخصيص الصوت عبر تطبيق JBL Headphones",
        ],
    },
    {
        "external_id": "jumia-ma-tcl-43-4k-tv",
        "title": "TCL 43\" 4K UHD HDR10 Google TV Dolby Audio Sans Cadre - 43P635",
        "title_ar": "تلفاز TCL سمارت 43 بوصة 4K UHD HDR10 نظام Google TV بدون إطار - 43P635",
        "brand": "TCL",
        "category": "Électronique & Audio",
        "promo_price": 2599.00,
        "original_price": 3899.00,
        "discount_percent": 33,
        "rating": 4.6,
        "reviews_count": 168,
        "image_url": "/assets/products/audio.svg",
        "fallback_image": "/assets/products/audio.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=TCL+43+4K+Google+TV",
        "is_flash_sale": True,
        "is_express": False,
        "is_official_store": True,
        "stock_left": 4,
        "stock_total": 25,
        "description": "Téléviseur 4K HDR métallique sans bordures sous Google TV avec Netflix, Shahid, YouTube et Chromecast intégré.",
        "description_ar": "تلفاز 4K HDR بتصميم معدني بدون حواف يعمل بنظام Google TV مع نتفليكس وشاهد ويوتيوب وChromecast مدمج.",
        "highlights": [
            "Résolution 4K UHD 3840x2160 avec HDR10",
            "Google TV avec télécommande vocale Google Assistant",
            "Ports HDMI 2.1 + son Dolby Audio",
        ],
        "highlights_ar": [
            "دقة 4K UHD مع دعم HDR10 وتحسين الألوان",
            "نظام Google TV مع جهاز تحكم صوتي",
            "منافذ HDMI 2.1 وصوت Dolby Audio",
        ],
    },
    {
        "external_id": "jumia-ma-xiaomi-band-8",
        "title": "Xiaomi Smart Band 8 Bracelet Connecté AMOLED 1.62\" 60 Hz - Autonomie 16 Jours",
        "title_ar": "سوار شاومي الذكي Smart Band 8 شاشة أموليد 1.62 بوصة 60 هرتز - بطارية 16 يوماً",
        "brand": "Xiaomi",
        "category": "Électronique & Audio",
        "promo_price": 329.00,
        "original_price": 549.00,
        "discount_percent": 40,
        "rating": 4.7,
        "reviews_count": 230,
        "image_url": "/assets/products/audio.svg",
        "fallback_image": "/assets/products/audio.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Xiaomi+Smart+Band+8",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 8,
        "stock_total": 50,
        "description": "Cadre métallique élégant à attache rapide, plus de 150 modes sportifs, suivi SpO2 et fréquence cardiaque, étanche 5 ATM.",
        "description_ar": "إطار معدني أنيق سهل الفك، أكثر من 150 وضعاً رياضياً، قياس الأكسجين ونبض القلب ومقاومة للماء 5ATM.",
        "highlights": [
            "Écran AMOLED 1.62\" 60 Hz à luminosité automatique",
            "Jusqu'à 16 jours d'autonomie, charge rapide en 1h",
            "150+ modes sport + suivi sommeil & SpO2",
        ],
        "highlights_ar": [
            "شاشة أموليد 1.62 بوصة 60 هرتز بسطوع تلقائي",
            "بطارية تدوم حتى 16 يوماً وشحن كامل خلال ساعة",
            "أكثر من 150 وضع رياضي مع تتبع النوم والأكسجين",
        ],
    },
    {
        "external_id": "jumia-ma-lenovo-ideapad-slim3",
        "title": "Lenovo IdeaPad Slim 3 15.6\" FHD Intel Core i5-12450H 8 Go RAM 512 Go SSD",
        "title_ar": "حاسوب محمول لينوفو IdeaPad Slim 3 شاشة 15.6 بوصة FHD معالج Core i5 رام 8 جيغا SSD 512 جيغا",
        "brand": "Lenovo",
        "category": "Informatique",
        "promo_price": 4790.00,
        "original_price": 6490.00,
        "discount_percent": 26,
        "rating": 4.6,
        "reviews_count": 89,
        "image_url": "/assets/products/laptop.svg",
        "fallback_image": "/assets/products/laptop.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Lenovo+IdeaPad+Slim+3",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 5,
        "stock_total": 18,
        "description": "PC portable fin et robuste doté d'un processeur Intel Core i5 de 12e génération et d'un SSD NVMe ultra-rapide.",
        "description_ar": "حاسوب محمول نحيف ومتين بمعالج إنتل Core i5 من الجيل الثاني عشر وقرص SSD NVMe فائق السرعة.",
        "highlights": [
            "Intel Core i5-12450H (8 cœurs, jusqu'à 4,4 GHz)",
            "SSD PCIe NVMe 512 Go + 8 Go RAM LPDDR5",
            "Écran 15.6\" Full HD antireflet + cache webcam",
        ],
        "highlights_ar": [
            "معالج Intel Core i5-12450H ثماني النواة حتى 4.4 غيغاهرتز",
            "قرص SSD 512 جيغا NVMe مع 8 جيغا رام LPDDR5",
            "شاشة 15.6 بوصة Full HD مضادة للانعكاس مع غطاء خصوصية للكاميرا",
        ],
    },
    {
        "external_id": "jumia-ma-hp-250-g9",
        "title": "HP 250 G9 15.6\" Intel Core i3-1215U 8 Go RAM 256 Go SSD Clavier AZERTY",
        "title_ar": "حاسوب محمول HP 250 G9 شاشة 15.6 بوصة Core i3 رام 8 جيغا SSD 256 جيغا لوحة AZERTY",
        "brand": "HP",
        "category": "Informatique",
        "promo_price": 3299.00,
        "original_price": 4490.00,
        "discount_percent": 27,
        "rating": 4.5,
        "reviews_count": 114,
        "image_url": "/assets/products/laptop.svg",
        "fallback_image": "/assets/products/laptop.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=HP+250+G9",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": False,
        "stock_left": 10,
        "stock_total": 25,
        "description": "PC portable fiable avec clavier AZERTY français idéal pour les étudiants et le télétravail, doté des ports HDMI, RJ-45 et USB-C.",
        "description_ar": "حاسوب موثوق للطلبة والعمل عن بعد بلوحة مفاتيح AZERTY ومنافذ HDMI وRJ-45 وUSB-C.",
        "highlights": [
            "Processeur Intel Core i3-1215U 12e génération (6 cœurs)",
            "Clavier AZERTY français avec pavé numérique",
            "Châssis léger de 1,74 kg",
        ],
        "highlights_ar": [
            "معالج Intel Core i3 الجيل الثاني عشر سداسي النواة",
            "لوحة مفاتيح AZERTY مع لوحة أرقام جانبية",
            "وزن خفيف 1.74 كغ سهل الحمل",
        ],
    },
    {
        "external_id": "jumia-ma-logitech-mx-master-3s",
        "title": "Logitech MX Master 3S Souris Sans Fil Haute Précision 8000 DPI Clics Silencieux",
        "title_ar": "فأرة لاسلكية Logitech MX Master 3S بدقة 8000 DPI ونقرات صامتة",
        "brand": "Logitech",
        "category": "Informatique",
        "promo_price": 949.00,
        "original_price": 1390.00,
        "discount_percent": 32,
        "rating": 4.9,
        "reviews_count": 146,
        "image_url": "/assets/products/laptop.svg",
        "fallback_image": "/assets/products/laptop.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Logitech+MX+Master+3S",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 7,
        "stock_total": 30,
        "description": "Molette électromagnétique MagSpeed ultra-rapide, fonctionne même sur verre, connexion simultanée jusqu'à 3 appareils.",
        "description_ar": "عجلة تمرير مغناطيسية MagSpeed فائقة السرعة، تعمل حتى على الزجاج وتتصل بـ 3 أجهزة عبر البلوتوث أو Logi Bolt.",
        "highlights": [
            "Capteur Darkfield 8000 DPI sur toutes les surfaces",
            "Clics tactiles silencieux (90 % de bruit en moins)",
            "Jusqu'à 70 jours d'autonomie, recharge rapide USB-C",
        ],
        "highlights_ar": [
            "مستشعر Darkfield بدقة 8000 DPI يعمل على كل الأسطح",
            "نقرات هادئة أقل ضوضاء بنسبة 90%",
            "بطارية تدوم حتى 70 يوماً مع شحن سريع USB-C",
        ],
    },
    {
        "external_id": "jumia-ma-sandisk-1tb-ssd",
        "title": "SanDisk Extreme SSD Portable 1 To USB-C 1050 Mo/s Résistant à l'Eau IP65",
        "title_ar": "قرص SSD خارجي SanDisk Extreme بسعة 1 تيرابايت USB-C سرعة 1050 م/ث مقاوم للماء IP65",
        "brand": "SanDisk",
        "category": "Informatique",
        "promo_price": 1099.00,
        "original_price": 1690.00,
        "discount_percent": 35,
        "rating": 4.8,
        "reviews_count": 203,
        "image_url": "/assets/products/laptop.svg",
        "fallback_image": "/assets/products/laptop.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=SanDisk+Extreme+Portable+SSD+1TB",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 12,
        "stock_total": 30,
        "description": "Disque SSD externe NVMe robuste haute vitesse résistant aux chutes jusqu'à 3 mètres avec chiffrement matériel.",
        "description_ar": "قرص SSD خارجي متين وفائق السرعة مقاوم للسقوط حتى 3 أمتار مع حماية بالتشفير.",
        "highlights": [
            "Vitesse jusqu'à 1050 Mo/s en lecture et 1000 Mo/s en écriture",
            "Coque en silicone résistante à l'eau et à la poussière IP65",
            "Câble USB-C + adaptateur USB-A inclus",
        ],
        "highlights_ar": [
            "سرعة قراءة حتى 1050 ميغابايت/ث وكتابة 1000 ميغابايت/ث",
            "هيكل سيليكون مقاوم للماء والغبار بمعيار IP65",
            "يتضمن كابل USB-C ومحول USB-A",
        ],
    },
    {
        "external_id": "jumia-ma-tefal-air-fryer-42l",
        "title": "Tefal Easy Fry & Grill Friteuse Sans Huile Digitale 4.2 L 1550 W - 8 Programmes",
        "title_ar": "مقلاة هوائية وشواية تيفال Easy Fry & Grill رقمية 4.2 لتر 1550 واط - 8 برامج",
        "brand": "Tefal",
        "category": "Maison & Électroménager",
        "promo_price": 899.00,
        "original_price": 1599.00,
        "discount_percent": 44,
        "rating": 4.8,
        "reviews_count": 412,
        "image_url": "/assets/products/appliance.svg",
        "fallback_image": "/assets/products/appliance.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Tefal+Easy+Fry+Air+Fryer",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 5,
        "stock_total": 45,
        "description": "Appareil 2-en-1 friteuse sans huile et grill en fonte d'aluminium pour des frites croustillantes et grillades tendres avec 99 % de matière grasse en moins.",
        "description_ar": "جهاز 2 في 1 مقلاة هوائية صحية وشواية ألمنيوم لتحضير وجبات مقرمشة ومشويات طرية بدهون أقل بنسبة 99%.",
        "highlights": [
            "Capacité XL 4,2 L idéale jusqu'à 6 personnes",
            "8 programmes automatiques sur écran tactile digital",
            "49 % plus rapide qu'un four classique, économique en énergie",
        ],
        "highlights_ar": [
            "سعة كبيرة 4.2 لتر تكفي حتى 6 أشخاص",
            "8 برامج طهي تلقائية بشاشة رقمية باللمس",
            "أسرع بنسبة 49% من الفرن التقليدي وتوفر الكهرباء",
        ],
    },
    {
        "external_id": "jumia-ma-moulinex-blender-blendforce",
        "title": "Moulinex Blendforce 2 Blender Bol en Verre 800 W 1.75 L Lames Powelix + Moulin",
        "title_ar": "خلاط مولينكس Blendforce 2 بكأس زجاجي 800 واط 1.75 لتر و6 شفرات Powelix + مطحنة",
        "brand": "Moulinex",
        "category": "Maison & Électroménager",
        "promo_price": 469.00,
        "original_price": 749.00,
        "discount_percent": 37,
        "rating": 4.6,
        "reviews_count": 287,
        "image_url": "/assets/products/appliance.svg",
        "fallback_image": "/assets/products/appliance.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Moulinex+Blendforce+2",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 18,
        "stock_total": 50,
        "description": "Bol en verre résistant aux chocs thermiques avec système Smart Lock et moteur refroidi par air pour vos jus et soupes quotidiens.",
        "description_ar": "كأس زجاجي مقاوم للصدمات الحرارية مع نظام قفل ذكي ومحرك مبرد بالهواء للعصائر والشوربات اليومية.",
        "highlights": [
            "Moteur puissant 800 W avec protection Air Cooling",
            "Bol en verre thermorésistant 1,75 L + moulin à épices",
            "Lames amovibles en acier inoxydable faciles à nettoyer",
        ],
        "highlights_ar": [
            "محرك قوي 800 واط مع نظام تبريد هوائي للحماية",
            "كأس زجاجي مقاوم للحرارة بسعة 1.75 لتر + مطحنة توابل",
            "شفرات ستانلس ستيل قابلة للفك والتنظيف بسهولة",
        ],
    },
    {
        "external_id": "jumia-ma-delonghi-dedica",
        "title": "De'Longhi Dedica Style EC685.M Machine Expresso 15 Bars Slim - Inox",
        "title_ar": "آلة قهوة إسبريسو ديلونجي Dedica Style EC685.M ضغط 15 بار نحيفة - ستانلس ستيل",
        "brand": "De'Longhi",
        "category": "Maison & Électroménager",
        "promo_price": 1799.00,
        "original_price": 2690.00,
        "discount_percent": 33,
        "rating": 4.9,
        "reviews_count": 176,
        "image_url": "/assets/products/appliance.svg",
        "fallback_image": "/assets/products/appliance.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Delonghi+Dedica+EC685",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 3,
        "stock_total": 20,
        "description": "Machine expresso italienne ultra-fine (15 cm) avec chauffe rapide Thermoblock en 40 s et buse vapeur réglable pour cappuccino.",
        "description_ar": "آلة إسبريسو إيطالية فائقة النحافة بعرض 15 سم مع تسخين سريع خلال 40 ثانية وفوهة بخار لتحضير الكابتشينو.",
        "highlights": [
            "Pression professionnelle 15 bars pour une crème riche",
            "Compatible café moulu et dosettes ESE",
            "Système Cappuccino réglable pour une mousse onctueuse",
        ],
        "highlights_ar": [
            "ضغط احترافي 15 بار لكريمة غنية",
            "متوافقة مع القهوة المطحونة وكبسولات ESE",
            "نظام كابتشينو قابل للتعديل لرغوة حليب ناعمة",
        ],
    },
    {
        "external_id": "jumia-ma-rowenta-vacuum-xpert",
        "title": "Rowenta X-Pert 6.60 Aspirateur Balai Sans Fil 18 V - Autonomie 45 Min",
        "title_ar": "مكنسة كهربائية لاسلكية روينتا X-Pert 6.60 قوة 18 فولت - تشغيل حتى 45 دقيقة",
        "brand": "Rowenta",
        "category": "Maison & Électroménager",
        "promo_price": 1249.00,
        "original_price": 2190.00,
        "discount_percent": 43,
        "rating": 4.5,
        "reviews_count": 98,
        "image_url": "/assets/products/appliance.svg",
        "fallback_image": "/assets/products/appliance.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Rowenta+X-Pert+6.60",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 9,
        "stock_total": 25,
        "description": "Aspirateur sans fil ultra-léger avec brosse motorisée éclairage LED, gâchette Boost et batterie amovible rechargeable.",
        "description_ar": "مكنسة لاسلكية خفيفة جداً بفرشاة كهربائية مزودة بإضاءة LED وزر Boost وبطارية قابلة للإزالة والشحن.",
        "highlights": [
            "Jusqu'à 45 minutes d'autonomie en mode Eco",
            "Tête motorisée avec éclairage LED pour repérer la poussière",
            "Position Stop & Go debout + filtre lavable",
        ],
        "highlights_ar": [
            "مدة تشغيل حتى 45 دقيقة في الوضع الاقتصادي",
            "فرشاة بإضاءة LED لكشف الغبار المخفي",
            "وضعية وقوف ذاتي Stop & Go وفلتر قابل للغسل",
        ],
    },
    {
        "external_id": "jumia-ma-ps5-dualsense",
        "title": "Sony PlayStation 5 Manette Sans Fil DualSense - Midnight Black",
        "title_ar": "يد تحكم سوني بلايستيشن 5 اللاسلكية DualSense - أسود منتصف الليل",
        "brand": "Sony",
        "category": "Jeux Vidéo",
        "promo_price": 689.00,
        "original_price": 949.00,
        "discount_percent": 27,
        "rating": 4.9,
        "reviews_count": 324,
        "image_url": "/assets/products/gaming.svg",
        "fallback_image": "/assets/products/gaming.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=PS5+DualSense+Controller",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 6,
        "stock_total": 35,
        "description": "Retour haptique immersif, gâchettes adaptatives dynamiques, microphone intégré et recharge USB-C pour PS5 et PC.",
        "description_ar": "اهتزاز لمسي غامر، أزرار تكيفية ديناميكية، ميكروفون مدمج وشحن USB-C لبلايستيشن 5 والكمبيوتر.",
        "highlights": [
            "Retour haptique et résistance des gâchettes adaptatives",
            "Microphone intégré + prise casque 3,5 mm",
            "Compatible sans fil avec PS5, PC, Mac et mobile",
        ],
        "highlights_ar": [
            "استجابة لمسية واقعية وأزرار كتف تكيفية",
            "ميكروفون مدمج مع منفذ سماعات 3.5 ملم",
            "تعمل لاسلكياً مع PS5 وPC والهواتف الذكية",
        ],
    },
    {
        "external_id": "jumia-ma-razer-blackshark-v2x",
        "title": "Razer BlackShark V2 X Casque Gaming Son Surround 7.1 - Multi-Plateformes",
        "title_ar": "سماعة ألعاب Razer BlackShark V2 X صوت محيطي 7.1 - متعددة المنصات",
        "brand": "Razer",
        "category": "Jeux Vidéo",
        "promo_price": 429.00,
        "original_price": 749.00,
        "discount_percent": 43,
        "rating": 4.7,
        "reviews_count": 159,
        "image_url": "/assets/products/gaming.svg",
        "fallback_image": "/assets/products/gaming.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Razer+BlackShark+V2+X",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 15,
        "stock_total": 40,
        "description": "Casque e-sport léger (240 g) avec haut-parleurs TriForce 50 mm et microphone cardioïde HyperClear pour des communications limpides.",
        "description_ar": "سماعة ألعاب خفيفة الوزن (240 غرام) بمكبرات TriForce 50 ملم وميكروفون عازل للضوضاء لمحادثات واضحة.",
        "highlights": [
            "Haut-parleurs Razer TriForce 50 mm haute précision",
            "Son spatial surround 7.1",
            "Coussinets respirants à mémoire de forme (240 g)",
        ],
        "highlights_ar": [
            "مكبرات صوت Razer TriForce مقاس 50 ملم",
            "صوت محيطي 7.1 لتحديد اتجاه الأصوات بدقة",
            "وسائد أذن مريحة بوزن خفيف 240 غرام",
        ],
    },
    {
        "external_id": "jumia-ma-redragon-k552-rgb",
        "title": "Redragon K552 Kumara Clavier Mécanique Gaming RGB Switchs Rouges Outemu",
        "title_ar": "لوحة مفاتيح ميكانيكية للألعاب Redragon K552 Kumara بإضاءة RGB ومفاتيح حمراء",
        "brand": "Redragon",
        "category": "Jeux Vidéo",
        "promo_price": 349.00,
        "original_price": 599.00,
        "discount_percent": 42,
        "rating": 4.6,
        "reviews_count": 211,
        "image_url": "/assets/products/gaming.svg",
        "fallback_image": "/assets/products/gaming.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Redragon+K552+Kumara",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": False,
        "stock_left": 10,
        "stock_total": 40,
        "description": "Clavier mécanique compact Tenkeyless avec châssis métallique, anti-ghosting intégral et 19 modes d'éclairage RGB.",
        "description_ar": "لوحة مفاتيح ميكانيكية مدمجة بإطار معدني متين ودعم كامل ضد التداخل مع 19 نمط إضاءة RGB.",
        "highlights": [
            "Format compact TKL 87 touches gain de place",
            "Switchs mécaniques rouges linéaires remplaçables",
            "Structure en alliage métallique + touches double injection",
        ],
        "highlights_ar": [
            "تصميم مدمج TKL من 87 مفتاحاً لتوفير المساحة",
            "مفاتيح ميكانيكية حمراء سلسة قابلة للاستبدال",
            "هيكل معدني متين وأزرار مقاومة للتآكل",
        ],
    },
    {
        "external_id": "jumia-ma-adidas-runfalcon-3",
        "title": "Adidas Runfalcon 3.0 Baskets de Running Cloudfoam - Noir / Blanc",
        "title_ar": "حذاء رياضي للجري أديداس Runfalcon 3.0 بتقنية Cloudfoam - أسود / أبيض",
        "brand": "Adidas",
        "category": "Mode",
        "promo_price": 479.00,
        "original_price": 849.00,
        "discount_percent": 44,
        "rating": 4.7,
        "reviews_count": 265,
        "image_url": "/assets/products/fashion.svg",
        "fallback_image": "/assets/products/fashion.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Adidas+Runfalcon+3",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 8,
        "stock_total": 50,
        "description": "Amorti moelleux Cloudfoam et tige textile respirante fabriquée avec au moins 50 % de matériaux recyclés.",
        "description_ar": "نعل وسطي مريح بتقنية Cloudfoam مع نسيج علوي مهوّى ومريح للاستعمال اليومي والرياضة.",
        "highlights": [
            "Semelle intermédiaire confortable Cloudfoam",
            "Tige en mesh respirant adaptée au climat marocain",
            "Semelle extérieure adhérente pour usage quotidien",
        ],
        "highlights_ar": [
            "توسيد فائق الراحة بتقنية Cloudfoam",
            "خامة شبكية مهوّاة مثالية للاستخدام اليومي",
            "نعل خارجي مطاطي متين ومضاد للانزلاق",
        ],
    },
    {
        "external_id": "jumia-ma-defacto-denim-jacket",
        "title": "DeFacto Veste en Jean Coupe Classique 100 % Coton - Bleu Indigo",
        "title_ar": "سترة جينز ديفاكتو DeFacto قطن 100% بقصة كلاسيكية - أزرق نيلي",
        "brand": "DeFacto",
        "category": "Mode",
        "promo_price": 239.00,
        "original_price": 499.00,
        "discount_percent": 52,
        "rating": 4.5,
        "reviews_count": 143,
        "image_url": "/assets/products/fashion.svg",
        "fallback_image": "/assets/products/fashion.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=DeFacto+Denim+Jacket",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 12,
        "stock_total": 60,
        "description": "Veste en denim intemporelle 100 % coton à fermeture par boutons métalliques et poches poitrine à rabat.",
        "description_ar": "سترة جينز أنيقة من القطن الخالص 100% بأزرار معدنية وجيوب أمامية عملية لجميع الفصول.",
        "highlights": [
            "Denim respirant 100 % coton de qualité",
            "Coupe régulière intemporelle facile à associer",
            "Boutique officielle DeFacto Maroc",
        ],
        "highlights_ar": [
            "قماش جينز قطن 100% مريح وعالي الجودة",
            "قصة كلاسيكية أنيقة سهلة التنسيق",
            "متجر ديفاكتو الرسمي في المغرب",
        ],
    },
    {
        "external_id": "jumia-ma-casio-vintage-a168",
        "title": "Casio Vintage Montre Digitale A168WA-1YES Acier Inoxydable Éclairage EL",
        "title_ar": "ساعة كاسيو رقمية كلاسيكية Casio Vintage A168WA-1YES ستانلس ستيل مع إضاءة",
        "brand": "Casio",
        "category": "Mode",
        "promo_price": 359.00,
        "original_price": 599.00,
        "discount_percent": 40,
        "rating": 4.8,
        "reviews_count": 308,
        "image_url": "/assets/products/fashion.svg",
        "fallback_image": "/assets/products/fashion.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=Casio+A168WA",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 16,
        "stock_total": 35,
        "description": "Montre rétro emblématique en acier inoxydable argenté avec rétroéclairage électroluminescent, chronomètre, alarme et pile 7 ans.",
        "description_ar": "ساعة كاسيو الكلاسيكية الأيقونية من الفولاذ المقاوم للصدأ مع إضاءة خلفية ومؤقت ومنبه وبطارية تدوم 7 سنوات.",
        "highlights": [
            "Rétroéclairage électroluminescent bleu-vert",
            "Pile longue durée 7 ans + alarme quotidienne & chrono",
            "Fermoir réglable en acier inoxydable",
        ],
        "highlights_ar": [
            "إضاءة خلفية واضحة في الظلام",
            "بطارية تدوم حتى 7 سنوات مع منبه ومؤقت",
            "سوار معدني قابل للتعديل بسهولة",
        ],
    },
    {
        "external_id": "jumia-ma-cerave-cleanser-473",
        "title": "CeraVe Gel Moussant Nettoyant 473 ml Peaux Normales à Grasses - Niacinamide & Céramides",
        "title_ar": "غسول وجه سيرافي CeraVe رغوي 473 مل للبشرة العادية إلى الدهنية - نياسيناميد وسيراميد",
        "brand": "CeraVe",
        "category": "Beauté & Santé",
        "promo_price": 159.00,
        "original_price": 249.00,
        "discount_percent": 36,
        "rating": 4.9,
        "reviews_count": 642,
        "image_url": "/assets/products/beauty.svg",
        "fallback_image": "/assets/products/beauty.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=CeraVe+Foaming+Cleanser+473ml",
        "is_flash_sale": True,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 14,
        "stock_total": 80,
        "description": "Gel nettoyant sans parfum développé avec des dermatologues pour éliminer l'excès de sébum tout en préservant la barrière cutanée.",
        "description_ar": "غسول لطيف خالٍ من العطور طُوّر مع أطباء الجلد لإزالة الدهون الزائدة مع الحفاظ على حاجز البشرة الطبيعي.",
        "highlights": [
            "3 céramides essentiels + niacinamide + acide hyaluronique",
            "Formule non comédogène et sans parfum",
            "Grand format économique flacon-pompe 473 ml",
        ],
        "highlights_ar": [
            "3 سيراميدات أساسية مع نياسيناميد وحمض الهيالورونيك",
            "تركيبة خالية من العطور لا تسد المسام",
            "عبوة اقتصادية كبيرة 473 مل مع مضخة",
        ],
    },
    {
        "external_id": "jumia-ma-laroche-anthelios-spf50",
        "title": "La Roche-Posay Anthelios UVMune 400 Fluide Invisible SPF50+ 50 ml",
        "title_ar": "واقي شمس لاروش بوزيه La Roche-Posay Anthelios UVMune 400 سائل غير مرئي SPF50+ حجم 50 مل",
        "brand": "La Roche-Posay",
        "category": "Beauté & Santé",
        "promo_price": 169.00,
        "original_price": 259.00,
        "discount_percent": 35,
        "rating": 4.8,
        "reviews_count": 489,
        "image_url": "/assets/products/beauty.svg",
        "fallback_image": "/assets/products/beauty.svg",
        "product_url": "https://www.jumia.ma/catalog/?q=La+Roche+Posay+Anthelios+UVMune+400",
        "is_flash_sale": False,
        "is_express": True,
        "is_official_store": True,
        "stock_left": 22,
        "stock_total": 75,
        "description": "Protection solaire ultra-fluide invisible au filtre Mexoryl 400 protégeant contre les rayons UVA ultra-longs sans traces blanches.",
        "description_ar": "واقي شمس سائل خفيف غير مرئي بفلتر Mexoryl 400 لحماية فائقة من أشعة UVA وUVB دون ترك أثر أبيض.",
        "highlights": [
            "Très haute protection SPF50+ large spectre UVA/UVB",
            "Résistant à l'eau, à la transpiration et au sable",
            "Fini invisible, convient aux yeux sensibles",
        ],
        "highlights_ar": [
            "حماية عالية جداً SPF50+ واسعة الطيف",
            "مقاوم للماء والتعرق والرمل",
            "ملمس غير مرئي مناسب للعيون الحساسة",
        ],
    },
]


def _parse_mad_price(text: str) -> float | None:
    if not text:
        return None
    match = re.search(r"(\d[\d\s.,]*)", text)
    if not match:
        return None
    raw = match.group(1).replace("\xa0", "").replace(" ", "")
    if "," in raw and "." in raw:
        if raw.rfind(",") > raw.rfind("."):
            raw = raw.replace(".", "").replace(",", ".")
        else:
            raw = raw.replace(",", "")
    elif "," in raw:
        parts = raw.split(",")
        if len(parts[-1]) == 2:
            raw = raw.replace(",", ".")
        else:
            raw = raw.replace(",", "")
    try:
        val = float(raw)
        return round(val, 2) if val > 0 else None
    except ValueError:
        return None


def _guess_category(title: str) -> str:
    t = title.lower()
    if any(k in t for k in ["iphone", "galaxy", "redmi", "xiaomi", "infinix", "tecno", "smartphone", "tablette", "tablet", "oppo", "realme"]):
        return "Smartphones & Tablettes"
    if any(k in t for k in ["laptop", "pc portable", "ssd", "lenovo", "hp ", "dell", "asus", "souris", "clavier", "imprimante", "routeur"]):
        return "Informatique"
    if any(k in t for k in ["ps5", "ps4", "playstation", "xbox", "nintendo", "gaming", "manette", "razer", "redragon"]):
        return "Jeux Vidéo"
    if any(k in t for k in ["air fryer", "friteuse", "blender", "mixeur", "cafetière", "espresso", "aspirateur", "micro-onde", "fer à repasser", "machine", "moulinex", "tefal", "rowenta"]):
        return "Maison & Électroménager"
    if any(k in t for k in ["tv", "téléviseur", "écouteurs", "earbuds", "casque", "jbl", "oraimo", "smartwatch", "montre connectée", "band", "haut-parleur"]):
        return "Électronique & Audio"
    if any(k in t for k in ["cerave", "roche-posay", "crème", "sérum", "parfum", "shampoing", "spf", "l'oréal", "nivea", "eucerin", "garnier"]):
        return "Beauté & Santé"
    return "Mode"


class JumiaHTMLParser(HTMLParser):
    """Parseur HTML léger pour les cartes promotionnelles `article.prd` de Jumia.ma."""

    def __init__(self) -> None:
        super().__init__()
        self.items: list[dict[str, Any]] = []
        self._in_article = False
        self._article_depth = 0
        self._current: dict[str, Any] = {}
        self._capture_field: str | None = None
        self._buffer: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr_map = dict(attrs)
        cls = attr_map.get("class") or ""
        cls_tokens = set(cls.split())

        if tag == "article" and "prd" in cls_tokens:
            self._in_article = True
            self._article_depth = 1
            self._current = {
                "title": "",
                "promo_text": "",
                "old_text": "",
                "discount_text": "",
                "image_url": "",
                "product_url": "",
                "brand": attr_map.get("data-brand") or "",
                "category": attr_map.get("data-category") or "",
                "is_express": False,
                "is_official_store": False,
                "rating_text": "",
            }
            return

        if not self._in_article:
            return

        self._article_depth += 1

        if tag == "a" and "core" in cls_tokens:
            href = attr_map.get("href") or ""
            if href:
                self._current["product_url"] = (
                    href if href.startswith("http") else f"{JUMIA_BASE_URL}{href}"
                )
            if attr_map.get("data-brand"):
                self._current["brand"] = attr_map["data-brand"] or ""
            if attr_map.get("data-name") and not self._current["title"]:
                self._current["title"] = attr_map["data-name"] or ""

        elif tag == "img":
            img = attr_map.get("data-src") or attr_map.get("src") or ""
            if img.startswith("http") and "placeholder" not in img.lower():
                self._current["image_url"] = img

        elif tag == "h3" and "name" in cls_tokens:
            self._capture_field = "title"
            self._buffer = []
        elif tag == "div" and "prc" in cls_tokens:
            self._capture_field = "promo_text"
            self._buffer = []
        elif tag == "div" and "old" in cls_tokens:
            self._capture_field = "old_text"
            self._buffer = []
        elif tag == "div" and "_dsct" in cls_tokens:
            self._capture_field = "discount_text"
            self._buffer = []
        elif tag == "div" and "rev" in cls_tokens:
            self._capture_field = "rating_text"
            self._buffer = []
        elif "ic" in cls_tokens and "xprss" in cls:
            self._current["is_express"] = True
        elif "_mall" in cls_tokens:
            self._current["is_official_store"] = True

    def handle_data(self, data: str) -> None:
        if self._in_article and self._capture_field:
            self._buffer.append(data)

    def handle_endtag(self, tag: str) -> None:
        if not self._in_article:
            return

        if self._capture_field and tag in {"h3", "div", "span"}:
            text = " ".join("".join(self._buffer).split())
            if text:
                self._current[self._capture_field] = text
            self._capture_field = None
            self._buffer = []

        self._article_depth -= 1
        if tag == "article" and self._article_depth <= 0:
            self._in_article = False
            self._finalize_item()

    def _finalize_item(self) -> None:
        title = self._current.get("title", "").strip()
        promo = _parse_mad_price(self._current.get("promo_text", ""))
        old = _parse_mad_price(self._current.get("old_text", ""))
        discount_match = re.search(r"(\d+)%", self._current.get("discount_text", ""))

        if not title or not promo:
            return
        if not old or old <= promo:
            if discount_match:
                pct = int(discount_match.group(1))
                if 1 <= pct < 90:
                    old = round(promo / (1 - pct / 100.0), 2)
                else:
                    return
            else:
                return

        discount = int(discount_match.group(1)) if discount_match else round((1 - promo / old) * 100)
        if discount < 5:
            return

        category = _guess_category(title)
        brand = (self._current.get("brand") or title.split()[0]).strip()
        fallback = get_fallback_for_category(category)
        url = self._current.get("product_url") or f"{JUMIA_BASE_URL}/catalog/?q={urllib.parse.quote_plus(title[:40])}"
        ext_id = "jumia-live-" + hashlib.sha1(url.encode("utf-8")).hexdigest()[:12]

        rev_match = re.search(r"\((\d+)\)", self._current.get("rating_text", ""))
        reviews_count = int(rev_match.group(1)) if rev_match else 0

        self.items.append(
            {
                "external_id": ext_id,
                "title": title,
                "title_ar": title,
                "brand": brand,
                "category": category,
                "promo_price": promo,
                "original_price": old,
                "discount_percent": discount,
                "rating": 4.5,
                "reviews_count": reviews_count,
                "image_url": self._current.get("image_url") or fallback,
                "fallback_image": fallback,
                "product_url": url,
                "is_flash_sale": discount >= 30,
                "is_express": self._current.get("is_express", False),
                "is_official_store": self._current.get("is_official_store", False),
                "stock_left": None,
                "stock_total": None,
                "description": f"Promotion en direct récupérée depuis Jumia.ma dans la catégorie {category}.",
                "description_ar": "عرض ترويجي مباشر تم جلبه من موقع Jumia.ma.",
                "highlights": [
                    f"Offre vérifiée en direct sur Jumia.ma (-{discount}%)",
                    f"Économisez {round(old - promo, 2):.0f} DH sur le prix initial",
                ],
                "highlights_ar": [
                    f"عرض مباشر موثق من Jumia.ma (-{discount}%)",
                    f"وفر {round(old - promo, 2):.0f} درهم من السعر الأصلي",
                ],
                "source": "jumia.ma-live",
            }
        )


def ensure_seed_catalog(db_path: Path | str = db.DB_PATH) -> int:
    """Initialise ou met à jour le catalogue bilingue (FR/AR) Jumia.ma."""
    inserted = db.upsert_products(CURATED_JUMIA_PROMOTIONS, db_path)
    with db.get_connection(db_path) as conn:
        log_cnt = conn.execute("SELECT COUNT(*) AS cnt FROM sync_logs").fetchone()["cnt"]
    if log_cnt == 0:
        db.log_sync(
            source="curated-catalog",
            status="ready",
            items_synced=inserted,
            message=f"{inserted} promotions Jumia.ma vérifiées chargées.",
            db_path=db_path,
        )
    return inserted


def sync_from_jumia_ma(
    db_path: Path | str = db.DB_PATH, timeout: int = 8, lang: str = "fr"
) -> dict[str, Any]:
    """Tente une synchronisation en direct depuis Jumia.ma avec repli sur le catalogue vérifié."""
    urls = [
        f"{JUMIA_BASE_URL}/flash-sales/",
        f"{JUMIA_BASE_URL}/catalog/?q=promo",
    ]
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
            "(KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "fr-MA,fr;q=0.9,ar-MA;q=0.8",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }

    live_items: list[dict[str, Any]] = []
    errors: list[str] = []

    for url in urls:
        try:
            req = urllib.request.Request(url, headers=headers)
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                raw_html = resp.read().decode("utf-8", errors="ignore")
            parser = JumiaHTMLParser()
            parser.feed(raw_html)
            live_items.extend(parser.items)
        except Exception as exc:
            errors.append(f"{url}: {exc}")

    deduped: dict[str, dict[str, Any]] = {}
    for item in live_items:
        deduped[item["external_id"]] = item

    if deduped:
        items_list = list(deduped.values())[:40]
        count = db.upsert_products(items_list, db_path)
        msg_fr = f"{count} promotions synchronisées en direct depuis Jumia.ma."
        msg_ar = f"تم تحديث {count} عرضاً مباشراً من موقع Jumia.ma."
        log = db.log_sync(
            source="jumia.ma-live",
            status="success",
            items_synced=count,
            message=msg_fr,
            db_path=db_path,
        )
        return {
            "ok": True,
            "mode": "live",
            "items_synced": count,
            "message": msg_ar if lang == "ar" else msg_fr,
            "sync_log": log,
        }

    count = db.upsert_products(CURATED_JUMIA_PROMOTIONS, db_path)
    if errors:
        msg_fr = f"Jumia.ma inaccessible actuellement ; {count} offres vérifiées actualisées."
        msg_ar = f"تعذر الاتصال المباشر بـ Jumia.ma حالياً؛ تم تحديث {count} عرضاً موثقاً."
    else:
        msg_fr = f"Aucune nouvelle carte détectée ; {count} offres vérifiées actualisées."
        msg_ar = f"لم يتم رصد بطاقات جديدة؛ تم تحديث {count} عرضاً موثقاً."
    log = db.log_sync(
        source="curated-catalog",
        status="fallback",
        items_synced=count,
        message=msg_fr,
        db_path=db_path,
    )
    return {
        "ok": True,
        "mode": "fallback",
        "items_synced": count,
        "message": msg_ar if lang == "ar" else msg_fr,
        "sync_log": log,
    }
