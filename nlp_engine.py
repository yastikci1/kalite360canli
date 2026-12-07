"""Kalite360 Gelişmiş Medikal NLP Motoru.

1. Cümle ve pencere bazlı negasyon (olumsuzluk) korumalı klinik & teknik risk skorlama (ISO 14971 uyumlu).
2. Müşteri beyanı (description) + Üretici laboratuvar bulgusu (action_plan) çift kaynaklı değerlendirme.
3. Türkçe <-> İngilizce çift dilli kavram eşleştirme ve önbellekli TF-IDF kosinüs anlamsal benzerlik motoru.
"""
from functools import lru_cache
import re
import numpy as np


# FDA yasal şablon cümlelerini temizleme (yanlış 'death/injury' eşleşmelerini önler)
_BOILERPLATE_SPLIT_RE = re.compile(
    r"medtronic\s+(?:submits|is\s+submitting)|"
    r"this\s+report\s+does\s+not\s+constitute|"
    r"this\s+regulatory\s+report\s+is\s+being\s+submitted|"
    r"bu\s+rapor.*?(?:kabul|mevzuat)",
    flags=re.IGNORECASE,
)

# Cümle içi sol pencere kesiciler: önceki cümledeki veya 'however/ancak' öncesindeki olumsuzluk sonraki bulguyu iptal etmesin
_CLAUSE_BREAK_RE = re.compile(
    r"[.;!?\n]|\b(?:however|but|although|though|whereas|ancak|fakat|lakin|bununla birlikte|öte yandan)\b",
    flags=re.IGNORECASE,
)

# Eşleşme ÖNCESİ negasyon kalıpları (cümle içi sol pencere sonu)
_NEG_BEFORE_RE = re.compile(
    r"(?:"
    r"\b(?:no|not|without|neither|none|never|ruled\s+out|absence\s+of|free\s+of|denies|denied)\s+"
    r"(?:(?:any|further|additional|other|known|apparent|visible|significant|observable|detectable|confirmed|reported|observed|alleged|evidence\s+of|signs?\s+of|indications?\s+of|allegations?\s+of|reports?\s+of|history\s+of|risk\s+of|patient|staff|user|operator|clinical|serious|permanent|medical|device|related|associated|death|injury|harm|burn|impact|or|and|,)\s+){0,9}"
    r"|"
    r"\b(?:hiçbir|herhangi\s+bir)\s+(?:\w+\s+){0,5}"
    r")$",
    flags=re.IGNORECASE,
)

# Eşleşme SONRASI negasyon kalıpları (cümle içi sağ pencere başı)
_NEG_AFTER_RE = re.compile(
    r"^\s*(?:(?:or|and)\s+(?:serious\s+)?(?:injury|death|harm|impact)\s+)?"
    r"(?:(?:was|were|is|are|has\s+been|have\s+been|had\s+been|could\s+be)\s+)?"
    r"(?:"
    r"not\s+(?:reported|observed|confirmed|found|noted|alleged|detected|reproduced|identified|experienced|sustained)|"
    r"ruled\s+out|absent|"
    r"yok(?:tur|tu)?|görülmedi|gözlenmedi|bildirilmedi|yaşanmadı|saptanmadı|tespit\s+edilmedi|doğrulanmadı|rastlanmadı"
    r")\b",
    flags=re.IGNORECASE,
)

# Hipotetik / şart kipi (örn. "if overheating occurs")
_HYPOTHETICAL_BEFORE_RE = re.compile(
    r"\b(?:if|should|in\s+case\s+of|potential\s+for|risk\s+of\s+potential|eğer|olası)\s+(?:\w+\s+){0,3}$",
    flags=re.IGNORECASE,
)


def strip_nlp_boilerplate(text: str) -> str:
    if not text:
        return ""
    return _BOILERPLATE_SPLIT_RE.split(str(text), maxsplit=1)[0]


def has_affirmative_match(text: str, pattern: re.Pattern) -> bool:
    """Verilen regex metinde OLUMSUZLANMADAN (negasyon dışında) geçiyorsa True döner."""
    if not text:
        return False
    for m in pattern.finditer(text):
        raw_before = text[max(0, m.start() - 110):m.start()]
        # Son cümle/bağlaç sınırından sonrasını al
        parts_b = _CLAUSE_BREAK_RE.split(raw_before)
        local_before = parts_b[-1] if parts_b else raw_before

        raw_after = text[m.end():min(len(text), m.end() + 75)]
        parts_a = _CLAUSE_BREAK_RE.split(raw_after, maxsplit=1)
        local_after = parts_a[0] if parts_a else raw_after

        if _NEG_BEFORE_RE.search(local_before):
            continue
        if _NEG_AFTER_RE.search(local_after):
            continue
        if _HYPOTHETICAL_BEFORE_RE.search(local_before):
            continue
        return True
    return False


# --- 1. KLİNİK ŞİDDET KURALLARI (Hasta & Ameliyathane Güvenliği) ---
_CLINICAL_RULES = (
    (
        re.compile(r"\b(?:death|deceased|fatal(?:ity)?|patient\s+died|ölüm|vefat|ex\s+oldu|hayati\s+tehlike)\b", re.I),
        -0.66,
        "Hayati tehlike/ölüm bulgusu",
    ),
    (
        re.compile(
            r"\b(?:dural\s+tear\w*|dura\s+mater\s+(?:damage\w*|tear\w*|perforat\w*|lacerat\w*)|"
            r"(?:damaged|tore|torn|perforated|penetrated|exposed)\s+(?:the\s+)?(?:cranial\s+|spinal\s+)?dura\b|"
            r"csf\s+leak\w*|nerve\s+(?:root\s+)?(?:damage\w*|injur\w*|expos\w*|transect\w*)|"
            r"cauda\s+equina|dural\s+yırt\w*|sinir\s+(?:kökü\s+)?hasar\w*|beyin\s+zarı)\b",
            re.I,
        ),
        -0.52,
        "Dural yırtık/sinir dokusu etkisi",
    ),
    (
        re.compile(
            r"\b(?:serious\s+injury|patient\s+(?:injury|injured|harm|burned|burnt)|"
            r"thermal\s+burn\w*|(?:first|second|third)[- ]degree\s+burn\w*|"
            r"(?:tissue|skin|bone|patient)\s+burn\w*|bleeding|hemorrhag\w*|laceration|"
            r"medical\s+intervention|surgical\s+intervention|sutur(?:ed|es)|"
            r"hasta\s+yaralan\w*|yanık\s+oluş\w*|kanama|doku\s+hasar\w*)\b",
            re.I,
        ),
        -0.42,
        "Hasta yaralanması/klinik müdahale",
    ),
    (
        re.compile(
            r"\b(?:intra[- ]?operativ\w*|during\s+(?:a\s+|the\s+)?(?:[\w-]+\s+){0,2}"
            r"(?:surgery|surgical|procedure|operation|craniotomy|laminectomy|laminotomy|discectomy|trepanation|osteotomy|arthroscopy)|"
            r"on\s+the\s+patient|ameliyat\s+(?:esnasında|sırasında)|operasyon\s+sırasında|vaka\s+esnasında)\b",
            re.I,
        ),
        -0.16,
        "Ameliyat esnasında vaka",
    ),
)

# --- 2. TEKNİK ARIZA ŞİDDET KURALLARI (Müşteri Beyanı + Üretici Laboratuvar Raporu) ---
_TECHNICAL_RULES = (
    (
        re.compile(
            r"\b(?:electric(?:al)?\s+(?:shock|leakage)|hipot\s+(?:test\s+)?fail\w*|short\s+circuit|"
            r"smoke|smoking|spark(?:s|ing)?|arcing|elektrik\s+(?:çarpması|kaçağı)|kısa\s+devre|duman|kıvılcım)\b",
            re.I,
        ),
        -0.30,
        "Elektriksel güvenlik/kısa devre riski",
    ),
    (
        re.compile(
            r"\b(?:over[- ]?heat\w*|extremely\s+hot|excessive\s+heat|too\s+hot|hot\s+to\s+(?:the\s+)?touch|"
            r"scorched|melted|thermal\s+damage|aşırı\s+ısın\w*|çok\s+ısın\w*|erime)\b",
            re.I,
        ),
        -0.25,
        "Aşırı ısınma/termal risk",
    ),
    (
        re.compile(
            r"\b(?:(?:bur|burr|tip|cutter|blade|shaft|fragment|piece)\s+(?:was\s+|were\s+)?(?:broke\w*|fractur\w*|snapped|shatter\w*|flew)|"
            r"(?:broken|fractured|snapped|shattered)\s+(?:bur|burr|tip|cutter|blade|shaft|fragment|attachment)|"
            r"did\s+not\s+stop\s+after\s+drilling|moved\s+in\s+an\s+uncontrolled\s+way|"
            r"kesici\s+uç\s+kırıl\w*|parça\s+(?:koptu|kırıldı|fırladı)|kontrolsüz\s+hareket)\b",
            re.I,
        ),
        -0.24,
        "Uç/parça kırılması veya kontrol kaybı",
    ),
    (
        re.compile(
            r"\b(?:bearing\w*\s+(?:was\s+|were\s+|are\s+|found\s+|to\s+be\s+)*(?:detached|dislodged|broken|shattered|missing|fell\s+out|separated|disintegrated)|"
            r"(?:detached|dislodged|shattered|broken)\s+(?:distal\s+|proximal\s+|tube\s+|internal\s+)*bearing\w*|"
            r"rulman\w*\s+(?:dağıl\w*|yerinden\s+(?:çık\w*|ayrıl\w*)|kırıl\w*))\b",
            re.I,
        ),
        -0.15,
        "Rulman dağılması/yerinden çıkması",
    ),
    (
        re.compile(
            r"\b(?:(?:tool|bur|burr|collet|attachment|tube)\s+(?:was\s+|were\s+|is\s+)*(?:stuck|jammed|seized|locked)|"
            r"(?:unable|cannot|could\s+not|impossible)\s+to\s+(?:lock|remove|insert|extract|detach)|"
            r"bent\s+(?:leg|tube|housing|shaft)|(?:leg|tube)\s+was\s+bent|"
            r"mekanik\s+(?:sıkışma|kilitlenme)|pens\s+(?:sıkıştı|tutmuyor)|tüp\s+eğil\w*)\b",
            re.I,
        ),
        -0.12,
        "Mekanik sıkışma/kilitleme veya eğilme",
    ),
    (
        re.compile(
            r"\b(?:bearing\w*\s+(?:was\s+|were\s+)?worn|worn\s+bearing\w*|corrosion|corroded|rusted|pitting|"
            r"vibrat\w*|wobbl\w*|excessive\s+noise|abnormal\s+noise|grinding\s+noise|"
            r"loss\s+of\s+power|low\s+(?:speed|torque|power)|stopped\s+working|did\s+not\s+(?:work|run|rotate|operate)|"
            r"rulman\s+aşın\w*|korozyon|paslanma|titreşim|anormal\s+ses|güç\s+kaybı|çalışmadı)\b",
            re.I,
        ),
        -0.08,
        "Mekanik aşınma/performans kaybı",
    ),
)

# --- 3. OPERASYONEL ACİLİYET VE KLİNİK BAĞLAM DÜZELTİCİLERİ ---
_ABORTED_OR_LONG_DELAY_RE = re.compile(
    r"\b(?:aborted|cancelled|canceled|unable\s+to\s+complete\s+the\s+procedure|"
    r"delay\s+(?:in\s+procedure\s+)?(?:of\s+)?(?:[3-9]\d|\d{3,})\s*(?:min|minute)|"
    r"vaka\s+iptal|ameliyat\s+iptal|operasyon\s+yarıda\s+kaldı)\b",
    re.I,
)
_MOD_DELAY_RE = re.compile(
    r"\b(?:surgical\s+delay|procedure\s+(?:was\s+)?delayed|delay\s+in\s+(?:surgery|procedure)|prolonged\s+surgery|"
    r"ameliyat\s+uzadı|operasyon\s+gecik\w*)\b",
    re.I,
)
_SHORT_DELAY_RE = re.compile(
    r"\bdelay\s+(?:in\s+procedure\s+)?(?:of\s+)?(?:[1-9]|1[0-5])\s*(?:min|minute)s?\b",
    re.I,
)
_URGENT_TONE_RE = re.compile(
    r"\b(?:urgent|immediately|emergency|unacceptable|life[- ]threatening|acil|derhal|hemen|hat\s+durdu)\b",
    re.I,
)
_REPEAT_ISSUE_RE = re.compile(
    r"\b(?:within\s+90\s+days|repeated(?:ly)?|recurring|second\s+time|third\s+time|tekrarlayan|kronik|yeni\s+cihazda)\b",
    re.I,
)

# Risk düşürücü / koruyucu klinik bağlamlar
_NO_PATIENT_HARM_RE = re.compile(
    r"\b(?:no\s+(?:allegation\s+of\s+)?(?:patient|staff|user)?\s*(?:death\s+or\s+)?(?:serious\s+)?(?:injury|harm|impact|consequences|adverse\s+event)|"
    r"no\s+patient\s+(?:or\s+staff\s+)?impact|no\s+health\s+consequences|without\s+(?:any\s+)?patient\s+(?:harm|injury|impact)|"
    r"no\s+patient\s+involvement|not\s+used\s+on\s+(?:a\s+)?patient|"
    r"hasta\s+(?:veya\s+personel\s+)?(?:zararı|etkisi)\s+yok|hiçbir\s+klinik\s+etki\s+bildirilmedi|yaralanma\s+yok)\b",
    re.I,
)
_PREUSE_MAINT_RE = re.compile(
    r"\b(?:preventive\s+maintenance|scheduled\s+maintenance|routine\s+inspection|"
    r"prior\s+to\s+(?:use|surgery|procedure)|before\s+(?:use|surgery|procedure)|pre[- ]?op(?:erative)?\s+check|"
    r"out\s+of\s+(?:the\s+)?box|during\s+(?:cleaning|sterilization|inspection)|"
    r"periyodik\s+bakım|kullanım\s+öncesi|ameliyat\s+öncesi\s+kontrol|sterilizasyon\s+sırasında)\b",
    re.I,
)
_COSMETIC_ONLY_RE = re.compile(
    r"\b(?:(?:laser\s+)?marking\w*\s+(?:was\s+|were\s+)?(?:faded|illegible|worn)|illegible\s+marking\w*|color\s+band\s+faded|lazer\s+markalama\s+silin\w*)\b",
    re.I,
)
_UNCONFIRMED_LAB_RE = re.compile(
    r"\b(?:no\s+defect\s+found|no\s+fault\s+found|within\s+specification\w*|met\s+(?:all\s+)?specification\w*|"
    r"meets\s+specification\w*|operated\s+as\s+intended|şartnamelere\s+uygun|kusur\s+bulunmadı)\b",
    re.I,
)


def calculate_nlp_priority(description="", findings="", requested="", urgent=False, action_plan="", validity=""):
    """ISO-14971 uyumlu, negasyon korumalı ve çift kaynaklı (Beyan + Üretici Raporu) Medikal NLP Risk Skorlaması."""
    desc_clean = strip_nlp_boilerplate(description)
    fnd_clean = strip_nlp_boilerplate(findings)
    req_clean = strip_nlp_boilerplate(requested)
    plan_clean = strip_nlp_boilerplate(action_plan)

    combined_report = f"{desc_clean} {fnd_clean} {req_clean}".strip()
    if not combined_report and not plan_clean:
        return 0.20, 40.0, "Düşük", "Metin belirtilmemiş"

    reasons = []
    penalties = []

    # Yapılandırılmış FDA olay türü kontrolü (findings içinde 'Olay Türü: Death / Serious Injury')
    fnd_low = fnd_clean.lower()
    structured_death = "olay türü: death" in fnd_low
    structured_injury = ("olay türü: serious injury" in fnd_low) or ("olay türü: injury" in fnd_low)

    # 1. Klinik Şiddet Analizi (Negasyon Korumalı)
    has_real_clinical_harm = False
    for idx, (pat, weight, label) in enumerate(_CLINICAL_RULES):
        matched = has_affirmative_match(desc_clean, pat) or has_affirmative_match(plan_clean, pat)
        if idx == 0 and structured_death:
            matched = True
        elif idx == 2 and structured_injury and not has_real_clinical_harm:
            matched = True
        if matched:
            penalties.append(weight)
            reasons.append(label)
            if idx <= 2:
                has_real_clinical_harm = True

    # 2. Teknik Arıza Şiddeti Analizi (Beyan + Üretici Laboratuvar Bulgusu)
    confirmed_tech_hits = 0
    for pat, weight, label in _TECHNICAL_RULES:
        in_desc = has_affirmative_match(desc_clean, pat) or has_affirmative_match(req_clean, pat)
        in_plan = has_affirmative_match(plan_clean, pat)
        if in_desc or in_plan:
            # Üretici laboratuvarında da doğrulandıysa %15 ek ağırlık
            eff_w = weight * 1.15 if in_plan else weight
            penalties.append(eff_w)
            reasons.append(label)
            if in_plan:
                confirmed_tech_hits += 1

    if confirmed_tech_hits >= 3:
        penalties.append(-0.07)
        reasons.append("Çoklu yapısal hasar doğrulandı")

    # 3. Operasyonel Gecikme ve Aciliyet Tonu
    full_blob = f"{combined_report} {plan_clean}"
    if has_affirmative_match(full_blob, _ABORTED_OR_LONG_DELAY_RE):
        penalties.append(-0.22)
        reasons.append("Vaka iptali / uzun operasyon gecikmesi")
    elif has_affirmative_match(full_blob, _SHORT_DELAY_RE):
        penalties.append(-0.06)
        reasons.append("Kısa süreli operasyon gecikmesi")
    elif has_affirmative_match(full_blob, _MOD_DELAY_RE):
        penalties.append(-0.13)
        reasons.append("Operasyon gecikmesi")

    if has_affirmative_match(combined_report, _URGENT_TONE_RE):
        penalties.append(-0.18)
        reasons.append("Yüksek aciliyet bildirimi")
    if has_affirmative_match(full_blob, _REPEAT_ISSUE_RE):
        penalties.append(-0.09)
        reasons.append("Tekrarlayan/erken dönem arıza")
    if urgent:
        penalties.append(-0.16)
        reasons.append("Acil geri dönüş talebi")

    # Azalan marjinal etki ile toplam negatif risk hesabı (en ağır bulgu tam, ikincil bulgular %65 ağırlıkla)
    if penalties:
        penalties_sorted = sorted(penalties)  # en negatif ilk sırada
        raw_risk = penalties_sorted[0] + sum(p * 0.62 for p in penalties_sorted[1:])
    else:
        raw_risk = -0.04 if _COSMETIC_ONLY_RE.search(full_blob) else -0.06

    # 4. Koruyucu / Düşürücü Klinik ve Laboratuvar Faktörleri
    mitigation = 0.0
    mitigation_notes = []

    is_preuse = bool(_PREUSE_MAINT_RE.search(combined_report))
    if is_preuse and not has_real_clinical_harm:
        mitigation += 0.15
        mitigation_notes.append("bakım/kullanım öncesi tespit")

    has_no_harm_stmt = bool(_NO_PATIENT_HARM_RE.search(full_blob))
    if has_no_harm_stmt and not has_real_clinical_harm:
        mitigation += 0.13
        mitigation_notes.append("hasta zararı yok")

    val_norm = str(validity or "").strip().lower()
    is_not_returned = bool(re.search(r"\b(?:not\s+returned|was\s+not\s+received|no\s+evaluation\s+was\s+performed|iade\s+edilmedi)\b", plan_clean, re.I))
    is_unconfirmed = (
        val_norm in ("şikâyet yanlış", "yersiz / yanlış şikâyet")
        or (confirmed_tech_hits == 0 and bool(_UNCONFIRMED_LAB_RE.search(plan_clean)))
    )
    if is_unconfirmed and not has_real_clinical_harm:
        mitigation += 0.26
        mitigation_notes.append("testlerde kusur doğrulanmadı")
    elif is_not_returned and not has_real_clinical_harm and confirmed_tech_hits == 0 and len(penalties) <= 1:
        mitigation += 0.08
        mitigation_notes.append("cihaz iade edilmedi")

    # Nihai Compound Skor (-0.98 .. +0.75)
    score = round(max(-0.98, min(0.75, raw_risk + mitigation)), 2)

    # 0..100 Öncelik Skoru (ISO-14971 kalibreli ölçek)
    rank = round(max(8.0, min(99.0, 50.0 - (score * 64.0))), 1)

    if rank >= 78.0 or (has_real_clinical_harm and rank >= 72.0):
        prio_label = "Kritik"
    elif rank >= 62.0:
        prio_label = "Yüksek"
    elif rank >= 46.0:
        prio_label = "Orta"
    else:
        prio_label = "Düşük"

    # Okunaklı, kanıta dayalı gerekçe özeti
    unique_reasons = list(dict.fromkeys(reasons))[:2]
    unique_mitigations = list(dict.fromkeys(mitigation_notes))[:2]
    summary_parts = unique_reasons + unique_mitigations
    if not summary_parts:
        summary_parts = ["Yüzeysel/kozmetik bildirim"] if _COSMETIC_ONLY_RE.search(full_blob) else ["Standart teknik bildirim"]
    reason_str = ", ".join(summary_parts)

    return score, rank, prio_label, reason_str


# ============================================================================
# 3. ÇİFT DİLLİ (TR <-> EN) KAVRAM HARİTASI VE TF-IDF ANLAMSAL BENZERLİK MOTORU
# ============================================================================

_BILINGUAL_CONCEPTS = (
    ("concept_bearing_detach", re.compile(r"\b(?:bearing\w*[^.;\n]{0,45}(?:detach\w*|dislodg\w*|fell|separat\w*)|(?:detached|dislodged)\s+(?:\w+\s+){0,2}bearing\w*|rulman\w*[^.;\n]{0,35}(?:ayrıl\w*|çık\w*|dağıl\w*))\b", re.I)),
    ("concept_bearing_wear", re.compile(r"\b(?:bearing\w*[^.;\n]{0,35}(?:worn|wear|rough|corrod\w*)|worn\s+bearing\w*|rulman\w*[^.;\n]{0,30}(?:aşın\w*|korozyon|pürüz\w*))\b", re.I)),
    ("concept_overheat", re.compile(r"\b(?:over[- ]?heat\w*|extremely\s+hot|excessive\s+heat|thermal|scorched|aşırı\s+ısın\w*|çok\s+ısın\w*|ısındı|termal|sıcaklık)\b", re.I)),
    ("concept_collet_lock", re.compile(r"\b(?:collet|chuck|unable\s+to\s+(?:lock|insert|remove)|could\s+not\s+(?:lock|secure)|stuck\s+(?:bur|tool)|pens\w*|kilitlenm\w*|uç\s+(?:kilit\w*|takıl\w*|çıkarıl\w*|sıkış\w*))\b", re.I)),
    ("concept_tube_bent", re.compile(r"\b(?:bent\s+(?:leg|tube|housing)|(?:leg|tube)\s+was\s+bent|deformed\s+tube|tüp\w*\s+(?:eğil\w*|yamul\w*|deform\w*)|gövde\s+eğil\w*)\b", re.I)),
    ("concept_bur_break", re.compile(r"\b(?:(?:bur|burr|tip|cutter|shaft)\s+(?:broke\w*|fractur\w*|snapped)|broken\s+(?:bur|burr|tip)|kesici\s+uç\s+kırıl\w*|frez\s+kırıl\w*|mil\s+kırıl\w*)\b", re.I)),
    ("concept_intraop", re.compile(r"\b(?:intra[- ]?operativ\w*|during\s+(?:a\s+|the\s+)?(?:surgery|procedure|operation)|ameliyat\s+(?:sırasında|esnasında)|operasyon\s+sırasında|vaka\s+sırasında)\b", re.I)),
    ("concept_dural_nerve", re.compile(r"\b(?:dural\s+tear|dura\s+mater|csf\s+leak|nerve\s+root|dural\s+yırt\w*|sinir\s+hasar\w*)\b", re.I)),
    ("concept_electric", re.compile(r"\b(?:short\s+circuit|hipot|electric\w*\s+(?:shock|leak\w*)|smoke|spark\w*|kablo|konnektör|kısa\s+devre|elektrik\s+kaça\w*|duman)\b", re.I)),
    ("concept_vibration_noise", re.compile(r"\b(?:vibrat\w*|wobbl\w*|run[- ]?out|grinding\s+noise|abnormal\s+noise|titreşim|salgı|yalpala\w*|anormal\s+ses|gürültü)\b", re.I)),
    ("concept_power_stall", re.compile(r"\b(?:stopped\s+working|stalled|loss\s+of\s+power|low\s+torque|did\s+not\s+(?:work|rotate)|çalışmadı|ani\s+durma|güç\s+kaybı|devir\s+düş\w*)\b", re.I)),
    ("concept_laser_mark", re.compile(r"\b(?:illegible\s+marking\w*|laser\s+marking\w*|faded\s+marking\w*|lazer\s+markalama|işaret\w*\s+silin\w*|renk\s+halkası)\b", re.I)),
    ("concept_not_returned", re.compile(r"\b(?:not\s+returned|was\s+not\s+received|iade\s+edilmedi|gönderilmedi)\b", re.I)),
    ("concept_within_spec", re.compile(r"\b(?:no\s+defect|within\s+specification|met\s+specification|operated\s+as\s+intended|şartnamelere\s+uygun|kusur\s+bulunmadı)\b", re.I)),
)


def _extract_concept_vector(text_blob: str) -> np.ndarray:
    vec = np.zeros(len(_BILINGUAL_CONCEPTS), dtype=np.float32)
    for idx, (_, rx) in enumerate(_BILINGUAL_CONCEPTS):
        if rx.search(text_blob):
            vec[idx] = 1.0
    norm = float(np.linalg.norm(vec))
    if norm > 0.0:
        vec /= norm
    return vec


def build_semantic_doc(description: str, tr_description: str, action_plan: str) -> tuple[str, np.ndarray]:
    """TR ve EN metinler için hem temizlenmiş TF-IDF dokümanı hem de L2-normlu çift dilli kavram vektörü üretir."""
    d_clean = strip_nlp_boilerplate(description)
    tr_clean = str(tr_description or "").strip()
    p_clean = strip_nlp_boilerplate(action_plan)
    base = f"{d_clean} {tr_clean} {p_clean}".lower()
    c_vec = _extract_concept_vector(base)
    return base.strip(), c_vec


_TFIDF_MEM_CACHE = {"token": None, "data": None}


def _get_or_build_tfidf_index(all_df, cache_token: tuple):
    """Yalnızca cache_token değiştiğinde TF-IDF + Çift Dilli Kavram indeksini kurar; diske de önbellekler."""
    from pathlib import Path
    import pickle

    tok = tuple(cache_token) if cache_token is not None else (len(all_df),)
    if _TFIDF_MEM_CACHE["token"] == tok and _TFIDF_MEM_CACHE["data"] is not None:
        return _TFIDF_MEM_CACHE["data"]

    disk_path = Path(__file__).resolve().parent / "data" / "tfidf_cache.pkl"
    try:
        if disk_path.is_file():
            saved = pickle.loads(disk_path.read_bytes())
            if isinstance(saved, dict) and saved.get("token") == tok and saved.get("ver") == "v2":
                _TFIDF_MEM_CACHE["token"] = tok
                _TFIDF_MEM_CACHE["data"] = saved["data"]
                return saved["data"]
    except Exception:
        pass

    from sklearn.feature_extraction.text import TfidfVectorizer

    ids_list = [int(x) for x in all_df["id"].tolist()]
    descs = all_df["description"].fillna("").astype(str).tolist()
    tr_descs = all_df["tr_description"].fillna("").astype(str).tolist() if "tr_description" in all_df.columns else [""] * len(ids_list)
    plans = all_df["action_plan"].fillna("").astype(str).tolist() if "action_plan" in all_df.columns else [""] * len(ids_list)

    docs = []
    c_vecs = []
    for d, tr, p in zip(descs, tr_descs, plans):
        doc_str, cv = build_semantic_doc(d, tr, p)
        docs.append(doc_str)
        c_vecs.append(cv)

    concept_matrix = np.vstack(c_vecs) if c_vecs else np.zeros((0, len(_BILINGUAL_CONCEPTS)), dtype=np.float32)
    vec = TfidfVectorizer(
        ngram_range=(1, 2),
        min_df=1,
        max_features=10000,
        sublinear_tf=True,
        token_pattern=r"(?u)\b[a-zA-ZçğıöşüÇĞİÖŞÜ]{3,}\b",
    )
    tfidf_matrix = vec.fit_transform(docs)
    id_to_idx = {cid: idx for idx, cid in enumerate(ids_list)}
    data = (vec, tfidf_matrix, concept_matrix, id_to_idx)
    _TFIDF_MEM_CACHE["token"] = tok
    _TFIDF_MEM_CACHE["data"] = data
    try:
        disk_path.parent.mkdir(exist_ok=True)
        disk_path.write_bytes(pickle.dumps({"ver": "v2", "token": tok, "data": data}, protocol=pickle.HIGHEST_PROTOCOL))
    except Exception:
        pass
    return data


def get_semantic_cosine_scores(all_df, target_row: dict, candidate_ids: list, cache_token: tuple) -> dict:
    """Hedef şikâyet ile aday şikâyetler arasındaki hibrit (TF-IDF + Çift Dilli Kavram) kosinüs benzerliğini (0.0..1.0) hesaplar."""
    if all_df is None or all_df.empty or not candidate_ids:
        return {}
    try:
        from sklearn.metrics.pairwise import linear_kernel

        vec, mat, c_mat, id_to_idx = _get_or_build_tfidf_index(all_df, cache_token)

        target_id = int(target_row.get("id") or -1)
        if target_id in id_to_idx:
            t_idx = id_to_idx[target_id]
            t_vec = mat[t_idx]
            t_cvec = c_mat[t_idx]
        else:
            t_doc, t_cvec = build_semantic_doc(
                target_row.get("description") or "",
                target_row.get("tr_description") or "",
                target_row.get("action_plan") or "",
            )
            t_vec = vec.transform([t_doc])

        valid_cids = [int(cid) for cid in candidate_ids if int(cid) in id_to_idx]
        if not valid_cids:
            return {}
        cand_indices = [id_to_idx[cid] for cid in valid_cids]

        lex_sims = linear_kernel(t_vec, mat[cand_indices]).ravel()
        concept_sims = c_mat[cand_indices].dot(t_cvec)
        # Aynı dilde hem kelime hem kavram örtüşmesi, farklı dilde (TR <-> EN) kavram kosinüsü devreye girer
        hybrid_sims = np.maximum(0.65 * lex_sims + 0.35 * concept_sims, 0.80 * concept_sims)
        return {cid: float(np.clip(sim, 0.0, 1.0)) for cid, sim in zip(valid_cids, hybrid_sims)}
    except Exception:
        return {}


# ============================================================================
# 4. NLP SKOR ÖLÇEKLENDİRME, RENKLENDİRME VE AÇIKLANABİLİRLİK YARDIMCILARI
# ============================================================================

def format_nlp_score(score: float) -> str:
    """NLP skorunu (-1.00 .. +1.00) işaretli ve nötr sıfır ('0.00') duyarlı biçimde formatlar."""
    try:
        val = float(score)
        if np.isnan(val):
            val = 0.0
    except Exception:
        val = 0.0
    val = max(-1.0, min(1.0, val))
    rounded = round(val, 2)
    if abs(rounded) < 0.005:
        return "0.00"
    return f"{rounded:+.2f}"


def _lerp_hex(hex_a: str, hex_b: str, t: float) -> str:
    t = max(0.0, min(1.0, float(t)))
    ra, ga, ba = int(hex_a[1:3], 16), int(hex_a[3:5], 16), int(hex_a[5:7], 16)
    rb, gb, bb = int(hex_b[1:3], 16), int(hex_b[3:5], 16), int(hex_b[5:7], 16)
    r = int(round(ra + (rb - ra) * t))
    g = int(round(ga + (gb - ga) * t))
    b = int(round(ba + (bb - ba) * t))
    return f"#{r:02x}{g:02x}{b:02x}"


def describe_nlp_score(score: float) -> dict:
    """
    -1 (Negatif / Kırmızı), 0 (Nötr / Gri), +1 (Pozitif / Yeşil) ölçeğine göre
    NLP skorunun anlam etiketini, renk paletini ve ölçek konumunu döndürür.
    """
    try:
        raw = float(score)
        if np.isnan(raw):
            raw = 0.0
    except Exception:
        raw = 0.0

    clamped = max(-1.0, min(1.0, raw))
    rounded = round(clamped, 2)
    if abs(rounded) < 0.005:
        rounded = 0.0

    formatted = format_nlp_score(rounded)
    scale_pct = round((clamped + 1.0) * 50.0, 1)
    # calculate_nlp_priority içindeki (50.0 - score * 64.0) formülündeki baz etki karşılığı
    priority_delta = round(-clamped * 64.0, 1)
    if abs(priority_delta) < 0.05:
        priority_delta = 0.0

    if rounded <= -0.50:
        polarity = "Negatif"
        label = "Belirgin negatif"
        color_family = "red"
        text_hex, bg_hex, border_hex, dark_text_hex = "#b91c1c", "#fee2e2", "#fca5a5", "#f87171"
    elif rounded <= -0.15:
        polarity = "Negatif"
        label = "Hafif negatif"
        color_family = "red"
        text_hex, bg_hex, border_hex, dark_text_hex = "#dc2626", "#fef2f2", "#fecaca", "#fca5a5"
    elif rounded < -0.02:
        polarity = "Negatif"
        label = "Nötre yakın negatif"
        color_family = "red"
        text_hex, bg_hex, border_hex, dark_text_hex = "#be123c", "#fff1f2", "#fecdd3", "#fda4af"
    elif rounded <= 0.02:
        polarity = "Nötr"
        label = "Nötr"
        color_family = "gray"
        text_hex, bg_hex, border_hex, dark_text_hex = "#475569", "#f1f5f9", "#cbd5e1", "#cbd5e1"
    elif rounded < 0.18:
        polarity = "Pozitif"
        label = "Nötre yakın pozitif"
        color_family = "green"
        text_hex, bg_hex, border_hex, dark_text_hex = "#15803d", "#f0fdf4", "#bbf7d0", "#86efac"
    elif rounded < 0.50:
        polarity = "Pozitif"
        label = "Hafif pozitif"
        color_family = "green"
        text_hex, bg_hex, border_hex, dark_text_hex = "#15803d", "#dcfce7", "#86efac", "#4ade80"
    else:
        polarity = "Pozitif"
        label = "Belirgin pozitif"
        color_family = "green"
        text_hex, bg_hex, border_hex, dark_text_hex = "#166534", "#dcfce7", "#4ade80", "#4ade80"

    if rounded < -0.02:
        # 0.00 (Gri #64748b) -> -1.00 (Kırmızı #dc2626), düşük değerlerde de belirgin kırmızı tonu koru
        t = min(1.0, 0.32 + abs(clamped) * 0.68)
        marker_hex = _lerp_hex("#64748b", "#dc2626", t)
    elif rounded > 0.02:
        # 0.00 (Gri #64748b) -> +1.00 (Yeşil #16a34a), düşük pozitif değerlerde de seçilebilir yeşil tonu koru
        t = min(1.0, 0.34 + abs(clamped) * 0.66)
        marker_hex = _lerp_hex("#64748b", "#16a34a", t)
    else:
        marker_hex = "#64748b"

    return {
        "score": rounded,
        "formatted": formatted,
        "polarity": polarity,
        "label": label,
        "color_family": color_family,
        "hex": marker_hex,
        "text_hex": text_hex,
        "bg_hex": bg_hex,
        "border_hex": border_hex,
        "dark_text_hex": dark_text_hex,
        "scale_pct": scale_pct,
        "priority_delta": priority_delta,
    }

