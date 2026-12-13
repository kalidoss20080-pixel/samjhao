import json
from typing import Any, Optional
import httpx

from app.config import settings
from app.services.rag_service import UNAVAILABLE_MESSAGE


SECTION_TITLES = {
    "en": {
        "what_says": "1. WHAT DOES THIS NOTICE SAY?",
        "why_happened": "2. WHY DID THIS HAPPEN?",
        "what_to_do": "3. WHAT SHOULD YOU DO NOW?",
        "documents": "4. WHICH DOCUMENTS ARE REQUIRED?",
        "last_date": "5. WHAT IS THE LAST DATE?",
        "where_contact": "6. WHERE SHOULD YOU CONTACT?",
        "if_nothing": "7. WHAT HAPPENS IF YOU DO NOTHING?",
    },
    "ta": {
        "what_says": "1. இந்த அறிவிப்பு என்ன சொல்கிறது?",
        "why_happened": "2. இது ஏன் நடந்தது?",
        "what_to_do": "3. நீங்கள் இப்போது என்ன செய்ய வேண்டும்?",
        "documents": "4. என்னென்ன ஆவணங்கள் தேவை?",
        "last_date": "5. கடைசி தேதி என்ன?",
        "where_contact": "6. நீங்கள் எங்கே தொடர்பு கொள்ள வேண்டும்?",
        "if_nothing": "7. நீங்கள் எதுவும் செய்யாவிட்டால் என்ன நடக்கும்?",
    },
    "hi": {
        "what_says": "1. यह नोटिस क्या कहता है?",
        "why_happened": "2. ऐसा क्यों हुआ?",
        "what_to_do": "3. अब आपको क्या करना चाहिए?",
        "documents": "4. कौन-कौन से दस्तावेज़ जरूरी हैं?",
        "last_date": "5. अंतिम तारीख क्या है?",
        "where_contact": "6. आपको कहाँ संपर्क करना चाहिए?",
        "if_nothing": "7. अगर आप कुछ नहीं करेंगे तो क्या होगा?",
    },
    "or": {
        "what_says": "1. ଏହି ନୋଟିସ୍ କ’ଣ କହୁଛି?",
        "why_happened": "2. ଏହା କାହିଁକି ହେଲା?",
        "what_to_do": "3. ବର୍ତ୍ତମାନ ଆପଣ କ’ଣ କରିବା ଉଚିତ୍?",
        "documents": "4. କେଉଁ କାଗଜପତ୍ର ଦରକାର?",
        "last_date": "5. ଶେଷ ତାରିଖ କ’ଣ?",
        "where_contact": "6. ଆପଣ କେଉଁଠାରେ ଯୋଗାଯୋଗ କରିବେ?",
        "if_nothing": "7. ଯଦି ଆପଣ କିଛି ନ କରନ୍ତି ତେବେ କ’ଣ ହେବ?",
    },
}


def _extract_evidence_quotes(masked_text: str) -> list[str]:
    lines = [ln.strip() for ln in (masked_text or "").splitlines() if len(ln.strip()) > 12]
    keywords = [
        "pension", "hold", "e-kyc", "ekyc", "kyc", "scholarship", "reject", "defective",
        "ration", "pm-kisan", "kisan", "mgnrega", "deadline", "last date", "before",
        "verify", "verification", "aadhaar", "bank", "life certificate", "stopped", "pending",
    ]
    scored = []
    for ln in lines:
        low = ln.lower()
        hits = sum(1 for kw in keywords if kw in low)
        if hits > 0:
            scored.append((hits, ln[:180]))
    scored.sort(key=lambda x: x[0], reverse=True)
    if scored:
        return [s[1] for s in scored[:4]]
    return lines[:3]


def _translate_reason_simple(reason: str, lang: str) -> str:
    low = reason.lower()
    if lang == "ta":
        if "e-kyc" in low or "kyc" in low:
            return "உங்கள் e-KYC (ஆதார் சரிபார்ப்பு) இன்னும் முடியவில்லை."
        if "life certificate" in low:
            return "உங்கள் வருடாந்திர உயிர்வாழ் சான்றிதழ் (Life Certificate) இன்னும் சமர்ப்பிக்கப்படவில்லை."
        if "npci" in low or "dbt" in low or "seeding" in low:
            return "உங்கள் வங்கி கணக்கு ஆதார் உடன் சரியாக இணைக்கப்படவில்லை (DBT/NPCI)."
        if "defective" in low or "document" in low:
            return "சில ஆவணங்கள் தெளிவாக இல்லை அல்லது விவரங்கள் பொருந்தவில்லை."
        if "land" in low:
            return "உங்கள் நில ஆவண சரிபார்ப்பு (Land Seeding) இன்னும் நிலுவையில் உள்ளது."
        return "அறிவிப்பில் குறிப்பிட்டுள்ள சரிபார்ப்பு இன்னும் முடியவில்லை."
    if lang == "hi":
        if "e-kyc" in low or "kyc" in low:
            return "आपका e-KYC (आधार सत्यापन) अभी पूरा नहीं हुआ है।"
        if "life certificate" in low:
            return "आपका जीवन प्रमाण पत्र (Life Certificate) अभी जमा नहीं हुआ है।"
        if "npci" in low or "dbt" in low or "seeding" in low:
            return "आपका बैंक खाता आधार (NPCI/DBT) से ठीक से जुड़ा नहीं है।"
        if "defective" in low or "document" in low:
            return "आपके कुछ दस्तावेज़ अधूरे हैं या उनमें जानकारी मेल नहीं खा रही है।"
        if "land" in low:
            return "आपकी जमीन के रिकॉर्ड का सत्यापन (Land Seeding) अभी बाकी है।"
        return "नोटिस में बताया गया सत्यापन अभी पूरा नहीं हुआ है।"
    if lang == "or":
        if "e-kyc" in low or "kyc" in low:
            return "ଆପଣଙ୍କର e-KYC (ଆଧାର ଯାଞ୍ଚ) ଏପର୍ଯ୍ୟନ୍ତ ସମ୍ପୂର୍ଣ୍ଣ ହୋଇନାହିଁ।"
        if "life certificate" in low:
            return "ଆପଣଙ୍କର ଜୀବନ ପ୍ରମାଣପତ୍ର (Life Certificate) ଏପର୍ଯ୍ୟନ୍ତ ଦାଖଲ ହୋଇନାହିଁ।"
        if "npci" in low or "dbt" in low or "seeding" in low:
            return "ଆପଣଙ୍କର ବ୍ୟାଙ୍କ ଖାତା ଆଧାର (NPCI/DBT) ସହିତ ଠିକ୍ ଭାବରେ ସଂଯୁକ୍ତ ହୋଇନାହିଁ।"
        if "defective" in low or "document" in low:
            return "କିଛି କାଗଜପତ୍ର ଅସମ୍ପୂର୍ଣ୍ଣ ଅଛି କିମ୍ବା ତଥ୍ୟ ମେଳ ଖାଉନାହିଁ।"
        if "land" in low:
            return "ଆପଣଙ୍କର ଜମି ରେକର୍ଡ ଯାଞ୍ଚ (Land Seeding) ବାକି ଅଛି।"
        return "ନୋଟିସ୍‌ରେ ଥିବା ଯାଞ୍ଚ ଏପର୍ଯ୍ୟନ୍ତ ସମ୍ପୂର୍ଣ୍ଣ ହୋଇନାହିଁ।"
    return reason


def _build_local_sections(analysis: dict[str, Any], lang: str) -> dict[str, str]:
    category = analysis["notice_category"]
    scheme = analysis["scheme_name"]
    reason = analysis["hold_or_rejection_reason"]
    docs = analysis["required_documents"]
    deadline = analysis["deadline_text"]
    rag_status = analysis["rag_verification_status"]
    sources = analysis["rag_sources"]
    top_source = sources[0] if sources else None
    contact_office = (
        top_source["official_contact_office"]
        if top_source
        else analysis["issuing_department"]
    )
    ocr_unreadable = bool(analysis.get("ocr_unreadable"))
    ocr_low = analysis["confidence_breakdown"]["ocr_extraction"] < settings.ocr_confidence_threshold

    if ocr_unreadable:
        if lang == "ta":
            what_says = "பதிவேற்றப்பட்ட படம் அல்லது PDF-இல் உள்ள எழுத்துகளைத் தெளிவாகப் படிக்க முடியவில்லை. தவறான தகவலைத் தவிர்க்க தானியங்கி விளக்கம் நிறுத்தப்பட்டுள்ளது."
            why_happened = "படம் மங்கலாகவோ, வெளிச்சம் குறைவாகவோ அல்லது படிக்க முடியாத ஸ்கேன் ஆகவோ இருக்கலாம்."
            what_to_do = "தயவுசெய்து தெளிவான, வெளிச்சமான புகைப்படம் அல்லது டிஜிட்டல் PDF-ஐ மீண்டும் பதிவேற்றவும், அல்லது மனித உதவியாளர் சரிபார்ப்புக்காகக் காத்திருக்கவும்."
            documents = "அறிவிப்பு படிக்க முடியாததால் தேவையான ஆவணங்கள் உறுதிப்படுத்தப்படவில்லை."
            last_date = "அறிவிப்பு படிக்க முடியாததால் கடைசி தேதி உறுதிப்படுத்தப்படவில்லை."
            where_contact = "அருகிலுள்ள அரசு அலுவலகம் / e-Sevai / CSC மையம்"
            if_nothing = "தெளிவான அறிவிப்பை மீண்டும் பதிவேற்றாவிட்டால் சரியான நடவடிக்கை எடுக்கத் தாமதமாகலாம்."
        elif lang == "hi":
            what_says = "अपलोड की गई फ़ोटो या PDF से टेक्स्ट स्पष्ट रूप से पढ़ा नहीं जा सका। गलत जानकारी से बचने के लिए स्वचालित व्याख्या रोक दी गई है।"
            why_happened = "फ़ोटो धुंधली, कम रोशनी वाली या अस्पष्ट स्कैन हो सकती है।"
            what_to_do = "कृपया एक साफ़, अच्छी रोशनी वाली फ़ोटो या डिजिटल PDF दोबारा अपलोड करें, या सत्यापित मानवीय सहायक की जांच का इंतज़ार करें।"
            documents = "नोटिस स्पष्ट न होने के कारण आवश्यक दस्तावेज़ों की पुष्टि नहीं हो सकी।"
            last_date = "नोटिस स्पष्ट न होने के कारण अंतिम तारीख की पुष्टि नहीं हो सकी।"
            where_contact = "नज़दीकी सरकारी कार्यालय / CSC केंद्र"
            if_nothing = "साफ़ नोटिस दोबारा अपलोड किए बिना सही कदम तय करने में देरी हो सकती है।"
        elif lang == "or":
            what_says = "ଅପଲୋଡ୍ ହୋଇଥିବା ଫଟୋ କିମ୍ବା PDF ରୁ ଲେଖା ସ୍ପଷ୍ଟ ଭାବରେ ପଢ଼ାଯାଇପାରିଲା ନାହିଁ। ଭୁଲ୍ ତଥ୍ୟ ରୋକିବା ପାଇଁ ସ୍ୱୟଂଚାଳିତ ବ୍ୟାଖ୍ୟା ବନ୍ଦ କରାଯାଇଛି।"
            why_happened = "ଫଟୋଟି ଝାପ୍ସା, କମ୍ ଆଲୋକ ଥିବା କିମ୍ବା ଅସ୍ପଷ୍ଟ ସ୍କାନ୍ ହୋଇଥାଇପାରେ।"
            what_to_do = "ଦୟାକରି ଏକ ସ୍ପଷ୍ଟ ଫଟୋ କିମ୍ବା ଡିଜିଟାଲ୍ PDF ପୁନଃ ଅପଲୋଡ୍ କରନ୍ତୁ, କିମ୍ବା ସହାୟକଙ୍କ ଯାଞ୍ଚ ପାଇଁ ଅପେକ୍ଷା କରନ୍ତୁ।"
            documents = "ନୋଟିସ୍ ପଢ଼ି ନହେବାରୁ ଆବଶ୍ୟକ କାଗଜପତ୍ର ନିଶ୍ଚିତ ହୋଇନାହିଁ।"
            last_date = "ନୋଟିସ୍ ପଢ଼ି ନହେବାରୁ ଶେଷ ତାରିଖ ନିଶ୍ଚିତ ହୋଇନାହିଁ।"
            where_contact = "ନିକଟସ୍ଥ ସରକାରୀ କାର୍ଯ୍ୟାଳୟ / CSC କେନ୍ଦ୍ର"
            if_nothing = "ସ୍ପଷ୍ଟ ନୋଟିସ୍ ପୁନଃ ଅପଲୋଡ୍ ନକଲେ ସଠିକ୍ ପଦକ୍ଷେପ ନେବାରେ ବିଳମ୍ବ ହୋଇପାରେ।"
        else:
            what_says = "SAMJHAO could not reliably read text from the uploaded image or PDF. To prevent misleading explanations, no automated scheme interpretation was generated."
            why_happened = "The uploaded file appears blank, blurry, rotated, low-contrast, or an unreadable scan."
            what_to_do = "Please upload a clearer, well-lit photo or digital PDF, paste the notice text manually, or wait for a verified human helper to review this case."
            documents = "Required documents cannot be confirmed until readable notice text is extracted."
            last_date = "Deadline cannot be confirmed because the document text could not be read."
            where_contact = "Nearest Authorized Government Office / CSC / e-Sevai Centre"
            if_nothing = "Without re-uploading a clearer copy or consulting a helper, you may miss important verification steps."
        titles = SECTION_TITLES.get(lang, SECTION_TITLES["en"])
        return {
            "language": lang,
            "sections": [
                {"key": "what_says", "heading": titles["what_says"], "content": what_says},
                {"key": "why_happened", "heading": titles["why_happened"], "content": why_happened},
                {"key": "what_to_do", "heading": titles["what_to_do"], "content": what_to_do},
                {"key": "documents", "heading": titles["documents"], "content": documents},
                {"key": "last_date", "heading": titles["last_date"], "content": last_date},
                {"key": "where_contact", "heading": titles["where_contact"], "content": where_contact},
                {"key": "if_nothing", "heading": titles["if_nothing"], "content": if_nothing},
            ],
        }

    if rag_status == "unavailable":
        unavail_ta = "அதிகாரப்பூர்வ அரசு விதி சரிபார்ப்பு கிடைக்கவில்லை. தயவுசெய்து அரசு அலுவலகம் அல்லது சரிபார்க்கப்பட்ட உதவியாளரை தொடர்பு கொள்ளவும்."
        unavail_hi = "आधिकारिक सरकारी नियम सत्यापन उपलब्ध नहीं है। कृपया किसी सरकारी कार्यालय या सत्यापित सहायक से संपर्क करें।"
        unavail_or = "ସରକାରୀ ନିୟମ ଯାଞ୍ଚ ଉପଲବ୍ଧ ନାହିଁ। ଦୟାକରି ସରକାରୀ କାର୍ଯ୍ୟାଳୟ କିମ୍ବା ଯାଞ୍ଚ ହୋଇଥିବା ସହାୟକଙ୍କ ସହ ଯୋଗାଯୋଗ କରନ୍ତୁ।"
    else:
        unavail_ta = unavail_hi = unavail_or = ""

    docs_str = ", ".join(docs) if docs else "Not confirmed from notice / official rules"

    if lang == "ta":
        if ocr_low:
            what_says = f"இந்தப் படம் தெளிவாக இல்லை. கிடைத்த தகவலின்படி இது '{category}' ({scheme}) தொடர்பான அறிவிப்பாகத் தெரிகிறது. தெளிவான படத்தை மீண்டும் பதிவேற்றவும் அல்லது மனித உதவியாளர் சரிபார்ப்புக்காக காத்திருக்கவும்."
        else:
            what_says = f"இது '{scheme}' திட்டத்தின் கீழ் வந்த '{category}' அறிவிப்பு ஆகும். உங்கள் உதவித் தொகை அல்லது விண்ணப்பம் தற்காலிகமாக நிறுத்தி வைக்கப்பட்டுள்ளது."
        why_happened = _translate_reason_simple(reason, "ta")
        if rag_status == "unavailable":
            what_to_do = unavail_ta
        else:
            what_to_do = f"அருகிலுள்ள {contact_office} அல்லது அங்கீகரிக்கப்பட்ட e-Sevai / CSC மையத்திற்குச் சென்று உங்கள் சரிபார்ப்பை முடிக்கவும். இடைத்தரகர்களுக்கு பணம் கொடுக்க வேண்டாம்."
        documents = (
            f"சரிபார்க்கப்பட்ட ஆவணங்கள்: {', '.join(docs)}."
            if docs
            else "இந்த அறிவிப்பிற்கு தேவையான ஆவணங்கள் உறுதிப்படுத்தப்படவில்லை. அரசு அலுவலகத்தில் சரிபார்க்கவும்."
        )
        last_date = (
            "அறிவிப்பில் கடைசி தேதி குறிப்பிடப்படவில்லை. கூடிய விரைவில் முடிக்கவும்."
            if deadline == "Not specified in notice"
            else f"அறிவிப்பில் உள்ள தேதி தகவல்: {deadline}."
        )
        where_contact = f"{contact_office}" + (f" (அதிகாரப்பூர்வ தளம்: {top_source['official_url']})" if top_source else "")
        if_nothing = "நீங்கள் சரிபார்ப்பை முடிக்காவிட்டால், உங்கள் ஓய்வூதியம் அல்லது அரசு உதவித் தொகை தொடர்ந்து நிறுத்தப்படலாம் அல்லது தாமதமாகலாம்."
    elif lang == "hi":
        if ocr_low:
            what_says = f"तस्वीर पूरी तरह साफ नहीं है। उपलब्ध जानकारी के अनुसार यह '{category}' ({scheme}) से जुड़ा नोटिस लगता है। कृपया साफ फोटो अपलोड करें या सहायक की जांच का इंतजार करें।"
        else:
            what_says = f"यह '{scheme}' योजना के अंतर्गत '{category}' से जुड़ा सरकारी नोटिस है। अभी आपका भुगतान या आवेदन अस्थायी रूप से रोका गया है।"
        why_happened = _translate_reason_simple(reason, "hi")
        if rag_status == "unavailable":
            what_to_do = unavail_hi
        else:
            what_to_do = f"अपने नजदीकी {contact_office} या अधिकृत CSC केंद्र पर जाकर आवश्यक सत्यापन पूरा करें। किसी भी दलाल को पैसे न दें।"
        documents = (
            f"जरूरी दस्तावेज़: {', '.join(docs)}।"
            if docs
            else "आवश्यक दस्तावेज़ों की पुष्टि नहीं हो सकी। कृपया संबंधित सरकारी कार्यालय से पूछें।"
        )
        last_date = (
            "नोटिस में कोई अंतिम तारीख नहीं दी गई है। कृपया इसे जल्द से जल्द पूरा करें।"
            if deadline == "Not specified in notice"
            else f"नोटिस में दी गई तारीख: {deadline}।"
        )
        where_contact = f"{contact_office}" + (f" (आधिकारिक वेबसाइट: {top_source['official_url']})" if top_source else "")
        if_nothing = "यदि आप समय पर सत्यापन पूरा नहीं करते हैं, तो आपका लाभ या पेंशन भुगतान रुका रह सकता है या देरी हो सकती है।"
    elif lang == "or":
        if ocr_low:
            what_says = f"ଏହି ଫଟୋଟି ସ୍ପଷ୍ଟ ନୁହେଁ। ମିଳିଥିବା ତଥ୍ୟ ଅନୁଯାୟୀ ଏହା '{category}' ({scheme}) ସମ୍ପର୍କିତ ନୋଟିସ୍ ପରି ଲାଗୁଛି। ଦୟାକରି ସ୍ପଷ୍ଟ ଫଟୋ ଅପଲୋଡ୍ କରନ୍ତୁ କିମ୍ବା ସହାୟକଙ୍କ ଯାଞ୍ଚ ପାଇଁ ଅପେକ୍ଷା କରନ୍ତୁ।"
        else:
            what_says = f"ଏହା '{scheme}' ଯୋଜନା ଅଧୀନରେ '{category}' ସମ୍ବନ୍ଧୀୟ ସରକାରୀ ନୋଟିସ୍ ଅଟେ। ବର୍ତ୍ତମାନ ଆପଣଙ୍କର ସହାୟତା କିମ୍ବା ଆବେଦନ ଅସ୍ଥାୟୀ ଭାବରେ ଅଟକାଯାଇଛି।"
        why_happened = _translate_reason_simple(reason, "or")
        if rag_status == "unavailable":
            what_to_do = unavail_or
        else:
            what_to_do = f"ନିକଟସ୍ଥ {contact_office} କିମ୍ବା ସ୍ୱୀକୃତିପ୍ରାପ୍ତ CSC କେନ୍ଦ୍ରକୁ ଯାଇ ଯାଞ୍ଚ ସମ୍ପୂର୍ଣ୍ଣ କରନ୍ତୁ। ମଧ୍ୟସ୍ଥିଙ୍କୁ ଟଙ୍କା ଦିଅନ୍ତୁ ନାହିଁ।"
        documents = (
            f"ଆବଶ୍ୟକ କାଗଜପତ୍ର: {', '.join(docs)}।"
            if docs
            else "ଆବଶ୍ୟକ କାଗଜପତ୍ର ନିଶ୍ଚିତ ହୋଇନାହିଁ। ସରକାରୀ କାର୍ଯ୍ୟାଳୟରେ ପଚାରନ୍ତୁ।"
        )
        last_date = (
            "ନୋଟିସ୍‌ରେ ଶେଷ ତାରିଖ ଉଲ୍ଲେଖ ନାହିଁ। ଦୟାକରି ଶୀଘ୍ର ସମ୍ପୂର୍ଣ୍ଣ କରନ୍ତୁ।"
            if deadline == "Not specified in notice"
            else f"ନୋଟିସ୍‌ରେ ଥିବା ତାରିଖ: {deadline}।"
        )
        where_contact = f"{contact_office}" + (f" (ସରକାରୀ ୱେବସାଇଟ୍: {top_source['official_url']})" if top_source else "")
        if_nothing = "ଯଦି ଆପଣ କିଛି ନ କରନ୍ତି, ତେବେ ଆପଣଙ୍କର ପେନସନ୍ କିମ୍ବା ସରକାରୀ ସହାୟତା ଅଟକି ରହିପାରେ କିମ୍ବା ବିଳମ୍ବ ହୋଇପାରେ।"
    else:  # English simple language
        if ocr_low:
            what_says = (
                f"The uploaded image text is unclear (low OCR confidence). Based on partial text, this appears to be a '{category}' notice for '{scheme}'. Please upload a clearer photo or wait for a verified human helper."
            )
        else:
            what_says = (
                f"This is a '{category}' notice under '{scheme}'. Your benefit payment or application is currently paused until verification is completed."
            )
        why_happened = f"The notice indicates: {reason}."
        if rag_status == "unavailable":
            what_to_do = UNAVAILABLE_MESSAGE
        else:
            what_to_do = (
                f"Check your status and complete the pending verification at your nearest {contact_office}. "
                f"Keep your reference number ({analysis['application_number']}) ready. Do not pay middlemen."
            )
        documents = (
            f"Verified documents to carry: {docs_str}."
            if docs
            else "Required documents could not be verified automatically. Confirm with the issuing office."
        )
        last_date = (
            "No specific last date was found in this notice. Complete this as soon as possible."
            if deadline == "Not specified in notice"
            else f"Deadline / date warning from notice: {deadline}."
        )
        where_contact = f"{contact_office}" + (f" | Official portal: {top_source['official_url']}" if top_source else "")
        if_nothing = "If you do nothing, your benefit payment or application processing may remain on hold or face cancellation after official cutoff dates."

    titles = SECTION_TITLES.get(lang, SECTION_TITLES["en"])
    return {
        "language": lang,
        "sections": [
            {"key": "what_says", "heading": titles["what_says"], "content": what_says},
            {"key": "why_happened", "heading": titles["why_happened"], "content": why_happened},
            {"key": "what_to_do", "heading": titles["what_to_do"], "content": what_to_do},
            {"key": "documents", "heading": titles["documents"], "content": documents},
            {"key": "last_date", "heading": titles["last_date"], "content": last_date},
            {"key": "where_contact", "heading": titles["where_contact"], "content": where_contact},
            {"key": "if_nothing", "heading": titles["if_nothing"], "content": if_nothing},
        ],
    }


def _try_external_llm_summary(
    analysis: dict[str, Any], preferred_language: str, allow_external_llm: bool
) -> Optional[str]:
    """Calls configured external LLM ONLY if API key exists, user gave consent, OCR is readable, and RAG verified rules."""
    if (
        not allow_external_llm
        or not settings.llm_api_key
        or analysis.get("ocr_unreadable")
        or analysis.get("rag_verification_status") == "unavailable"
    ):
        return None
    try:
        top_src = analysis["rag_sources"][0] if analysis.get("rag_sources") else None
        src_line = (
            f"{top_src['source_name']} ({top_src['official_url']})"
            if top_src
            else "None"
        )
        prompt = (
            "You are SAMJHAO, an AI helping Indian citizens understand government notices. "
            "Use ONLY the extracted masked notice excerpt and verified official facts below. "
            "Never fabricate deadlines, rules, schemes, or URLs.\n"
            f"Write a short, warm, simple-language 3-sentence summary in language code '{preferred_language}'.\n"
            f"Masked Notice Excerpt:\n{(analysis.get('masked_text') or '')[:800]}\n\n"
            f"Scheme: {analysis['scheme_name']}\n"
            f"Category: {analysis['notice_category']}\n"
            f"Reason: {analysis['hold_or_rejection_reason']}\n"
            f"Deadline: {analysis['deadline_text']}\n"
            f"Verified Documents: {', '.join(analysis['required_documents']) or 'Unconfirmed'}\n"
            f"Official Source: {src_line}\n"
            f"Rule Verification Status: {analysis['rag_verification_status']}"
        )
        headers = {
            "Authorization": f"Bearer {settings.llm_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": settings.llm_model,
            "messages": [{"role": "user", "content": prompt}],
            "temperature": 0.2,
            "max_tokens": 250,
        }
        with httpx.Client(timeout=12.0) as client:
            resp = client.post(
                f"{settings.llm_base_url.rstrip('/')}/chat/completions",
                headers=headers,
                json=payload,
            )
            if resp.status_code == 200:
                data = resp.json()
                return data["choices"][0]["message"]["content"].strip()
    except Exception:
        return None
    return None


def generate_full_explanations(
    analysis: dict[str, Any],
    preferred_language: str,
    allow_external_llm: bool = False,
) -> dict[str, Any]:
    """Generates multilingual 7-section explanations, highlights, and 'Why SAMJHAO Says This'."""
    by_language = {}
    for lang in ["en", "ta", "hi", "or"]:
        by_language[lang] = _build_local_sections(analysis, lang)

    llm_summary = _try_external_llm_summary(analysis, preferred_language, allow_external_llm)
    reasoning_engine = (
        f"external-llm ({settings.llm_model}) + rag-grounded"
        if llm_summary
        else "local-rule-grounded-engine (offline-ready)"
    )

    evidence_quotes = _extract_evidence_quotes(analysis["masked_text"])
    sources = analysis["rag_sources"]
    top_rule = sources[0] if sources else None

    explainability = {
        "title": "Why SAMJHAO Says This",
        "extracted_evidence": evidence_quotes,
        "relevant_official_rule": (
            f"{top_rule['source_name']} ({top_rule['rule_id']}): {top_rule['summary']}"
            if top_rule
            else UNAVAILABLE_MESSAGE
        ),
        "matching_explanation": (
            f"Matched '{top_rule['scheme_name']}' with FAISS similarity {top_rule['vector_similarity']} "
            f"and combined rule score {top_rule['match_score']} based on scheme terms and extracted notice entities."
            if top_rule
            else "No curated official rule met the minimum similarity threshold; escalated for human verification."
        ),
        "supporting_sources": [
            {
                "source_name": s["source_name"],
                "official_url": s["official_url"],
                "published_date": s["published_date"],
                "is_outdated": s["is_outdated"],
                "freshness_note": s["freshness_note"],
            }
            for s in sources
        ],
        "unverified_information": analysis["unverified_fields"],
    }

    highlights = [
        {"label": "Scheme", "value": analysis["scheme_name"]},
        {"label": "Reason", "value": analysis["hold_or_rejection_reason"]},
        {"label": "Reference / App ID", "value": analysis["application_number"]},
        {"label": "Last Date", "value": analysis["deadline_text"]},
        {"label": "Verification", "value": analysis["rag_verification_status"].replace("_", " ").title()},
    ]

    return {
        "preferred_language": preferred_language,
        "reasoning_engine": reasoning_engine,
        "llm_enhanced_summary": llm_summary,
        "simplified_english": by_language["en"],
        "local_languages": by_language,
        "highlights": highlights,
        "why_samjhao_says_this": explainability,
    }


def generate_action_plan_steps(analysis: dict[str, Any]) -> list[dict[str, Any]]:
    """Generates a verified, step-by-step personalized action plan."""
    sources = analysis["rag_sources"]
    top_rule = sources[0] if sources else None
    deadline = analysis["deadline_text"]
    docs = analysis["required_documents"]
    cat = analysis["notice_category"].lower()

    if analysis["rag_verification_status"] == "unavailable" or analysis["confidence_breakdown"]["ocr_extraction"] < settings.ocr_confidence_threshold:
        return [
            {
                "step_order": 1,
                "title": "Await Human Helper Verification or Re-upload Clear Notice",
                "description": (
                    "SAMJHAO flagged this notice for human verification because either image clarity or official rule matching was below safety thresholds."
                ),
                "required_documents": docs,
                "source_reference": "SAMJHAO Safety Escalation Policy",
                "priority": "HIGH",
                "deadline_text": deadline,
            },
            {
                "step_order": 2,
                "title": "Keep Your Original Notice and ID Ready",
                "description": (
                    "Do not discard the SMS or letter. Keep your Reference/Application ID and government ID card ready when visiting an authorized office."
                ),
                "required_documents": docs,
                "source_reference": analysis["issuing_department"],
                "priority": "MEDIUM",
                "deadline_text": deadline,
            },
            {
                "step_order": 3,
                "title": "Contact Authorized Government Office Directly",
                "description": UNAVAILABLE_MESSAGE,
                "required_documents": [],
                "source_reference": analysis["issuing_department"],
                "priority": "HIGH",
                "deadline_text": deadline,
            },
        ]

    src_ref = f"{top_rule['source_name']} ({top_rule['official_url']}, updated {top_rule['published_date']})"

    if "pension" in cat:
        return [
            {
                "step_order": 1,
                "title": "Understand Your Pension Hold Status",
                "description": f"Your pension payment is currently marked as held ({analysis['hold_or_rejection_reason']}).",
                "required_documents": [],
                "source_reference": src_ref,
                "priority": "HIGH",
                "deadline_text": deadline,
            },
            {
                "step_order": 2,
                "title": "Confirm Pending Verification Requirement",
                "description": "The notice mentions pending e-KYC or annual Life Certificate verification for your pension ID.",
                "required_documents": [],
                "source_reference": src_ref,
                "priority": "HIGH",
                "deadline_text": deadline,
            },
            {
                "step_order": 3,
                "title": "Check Official e-KYC / Jeevan Pramaan Process",
                "description": f"Review the official verification procedure for {top_rule['scheme_name']} on {top_rule['official_url']} or via Jeevan Pramaan.",
                "required_documents": [],
                "source_reference": src_ref,
                "priority": "MEDIUM",
                "deadline_text": deadline,
            },
            {
                "step_order": 4,
                "title": "Keep Verified Documents Ready",
                "description": "Gather only the documents listed in the verified official source before visiting the office or CSC.",
                "required_documents": docs,
                "source_reference": src_ref,
                "priority": "HIGH",
                "deadline_text": deadline,
            },
            {
                "step_order": 5,
                "title": "Complete Verification at Authorized Office",
                "description": f"Visit {top_rule['official_contact_office']} to complete biometric/OTP e-KYC and verify your DBT bank mapping.",
                "required_documents": docs,
                "source_reference": src_ref,
                "priority": "HIGH",
                "deadline_text": deadline,
            },
            {
                "step_order": 6,
                "title": "Track Resolution Using Your Unique Case ID",
                "description": "Save your SAMJHAO Case ID and your official CSC/office acknowledgement receipt to monitor payment release.",
                "required_documents": [],
                "source_reference": "SAMJHAO Case Tracking System",
                "priority": "MEDIUM",
                "deadline_text": deadline,
            },
        ]

    # General verified workflow for Scholarship, PM-KISAN, Ration Card, MGNREGA, State Welfare
    return [
        {
            "step_order": 1,
            "title": f"Review Verified Notice Reason ({analysis['notice_category']})",
            "description": f"Your {top_rule['scheme_name']} record requires attention due to: {analysis['hold_or_rejection_reason']}.",
            "required_documents": [],
            "source_reference": src_ref,
            "priority": "HIGH",
            "deadline_text": deadline,
        },
        {
            "step_order": 2,
            "title": "Prepare Verified Supporting Documents",
            "description": "Keep originals and clear copies of the documents specified by the official scheme guidelines.",
            "required_documents": docs,
            "source_reference": src_ref,
            "priority": "HIGH",
            "deadline_text": deadline,
        },
        {
            "step_order": 3,
            "title": "Verify Official Rule & Portal Status",
            "description": f"Check your application status ({analysis['application_number']}) directly on {top_rule['official_url']} or at {top_rule['official_contact_office']}.",
            "required_documents": docs,
            "source_reference": src_ref,
            "priority": "MEDIUM",
            "deadline_text": deadline,
        },
        {
            "step_order": 4,
            "title": "Submit Clarification / Complete e-KYC & Keep Receipt",
            "description": f"Submit the required update at {top_rule['official_contact_office']} and track your SAMJHAO Case ID until resolved.",
            "required_documents": docs,
            "source_reference": src_ref,
            "priority": "HIGH",
            "deadline_text": deadline,
        },
    ]


def generate_reply_draft(case_id: str, analysis: dict[str, Any], preferred_language: str) -> dict[str, str]:
    if analysis.get("ocr_unreadable"):
        return {
            "subject": f"Verification Request (Pending Clear Notice Upload) – Case {case_id}",
            "draft_text": (
                "NOTE: SAMJHAO could not extract readable text from your uploaded file.\n"
                "Please re-upload a clearer image/PDF or replace the placeholders below after confirming your notice details:\n\n"
                "To,\nThe Nodal / Welfare Officer,\n[Insert Issuing Office / Department]\n\n"
                "Subject: Request for Clarification & Verification (Ref: [Insert Application / Beneficiary ID])\n\n"
                "Respected Sir/Madam,\n\n"
                "I, [Insert Beneficiary Full Name], am writing regarding the notice received for [Insert Scheme Name] "
                "(Reference/ID: [Insert Application / Beneficiary ID]). Kindly advise on the required verification steps "
                "and supporting documents.\n\n"
                f"Yours faithfully,\n[Insert Beneficiary Full Name]\nSAMJHAO Assistance Reference: {case_id}"
            ),
            "explanation_local": (
                "அறிவிப்பு தெளிவாகப் படிக்கப்படாததால், விவரங்களைச் சரிபார்த்து நிரப்பிய பின்னரே இந்தக் கடிதத்தைப் பயன்படுத்தவும்."
                if preferred_language == "ta"
                else "नोटिस स्पष्ट न पढ़े जाने के कारण, कृपया विवरण भरने और जांचने के बाद ही इस पत्र का उपयोग करें।"
                if preferred_language == "hi"
                else "ନୋଟିସ୍ ସ୍ପଷ୍ଟ ପଢ଼ାଯାଇ ନଥିବାରୁ ଦୟାକରି ତଥ୍ୟ ପୂରଣ ଓ ଯାଞ୍ଚ କରିବା ପରେ ଏହି ଚିଠି ବ୍ୟବହାର କରନ୍ତୁ।"
                if preferred_language == "or"
                else "Because the uploaded notice could not be read reliably, please fill in and verify the bracketed details before using this draft."
            ),
        }

    app_no = analysis["application_number"]
    if app_no == "Unconfirmed":
        app_no = "[Insert Application / Beneficiary ID]"
    b_name = analysis["beneficiary_name"]
    if b_name == "Unconfirmed":
        b_name = "[Insert Beneficiary Full Name]"

    dept = analysis["issuing_department"]
    scheme = analysis["scheme_name"]
    reason = analysis["hold_or_rejection_reason"]
    docs = analysis["required_documents"]
    docs_bullets = "\n".join(f"  - {d}" for d in docs) if docs else "  - [Attach applicable supporting document]"

    subject = f"Request for Verification & Release of Benefit – {scheme} (Ref: {app_no})"
    draft_text = (
        f"To,\n"
        f"The Nodal / Welfare Officer,\n"
        f"{dept}\n\n"
        f"Subject: {subject}\n\n"
        f"Respected Sir/Madam,\n\n"
        f"I, {b_name}, am a beneficiary/applicant under the {scheme} (Reference/ID: {app_no}). "
        f"I recently received a notice indicating: \"{reason}\".\n\n"
        f"I am submitting this response along with the relevant supporting documents listed below to complete the required verification:\n"
        f"{docs_bullets}\n\n"
        f"Kindly verify my details and update the status so that my eligible benefit may be processed at the earliest. "
        f"Please inform me if any further biometric or physical verification is required.\n\n"
        f"Yours faithfully,\n"
        f"{b_name}\n"
        f"SAMJHAO Assistance Reference: {case_id} (Drafted for Citizen Review)"
    )

    local_explanations = {
        "en": "This formal letter politely asks the issuing government office to review your documents and release your held benefit or update your application.",
        "ta": "இந்த அதிகாரப்பூர்வ கடிதம், உங்கள் ஆவணங்களைச் சரிபார்த்து நிறுத்தி வைக்கப்பட்ட உதவித்தொகை அல்லது விண்ணப்பத்தை மீண்டும் செயல்படுத்த அரசு அலுவலகத்தைக் கோருகிறது.",
        "hi": "यह औपचारिक पत्र संबंधित सरकारी कार्यालय से आपके दस्तावेज़ों की जांच कर रोके गए लाभ या आवेदन को पुनः शुरू करने का अनुरोध करता है।",
        "or": "ଏହି ଆନୁଷ୍ଠାନିକ ଚିଠିଟି ସରକାରୀ କାର୍ଯ୍ୟାଳୟକୁ ଆପଣଙ୍କର କାଗଜପତ୍ର ଯାଞ୍ଚ କରି ଅଟକିଥିବା ସହାୟତା କିମ୍ବା ଆବେଦନକୁ ପୁନଃ ଚାଲୁ କରିବାକୁ ଅନୁରୋଧ କରୁଛି।",
    }

    return {
        "subject": subject,
        "draft_text": draft_text,
        "explanation_local": local_explanations.get(preferred_language, local_explanations["en"]),
    }


def answer_voice_question(
    question: str,
    language: str,
    case_data: Optional[dict[str, Any]] = None,
) -> dict[str, Any]:
    """Answers citizen voice/typed questions grounded strictly in verified case data & official rules."""
    q = (question or "").lower()

    if not case_data:
        generic = {
            "en": "Please select or upload a government notice first so SAMJHAO can give you verified answers based on your exact notice and official rules.",
            "ta": "தயவுசெய்து முதலில் உங்கள் அரசு அறிவிப்பை பதிவேற்றவும் அல்லது தேர்ந்தெடுக்கவும். அதன் பிறகே சரியான விவரங்களைச் சொல்ல முடியும்.",
            "hi": "कृपया पहले अपना सरकारी नोटिस अपलोड करें या चुनें, ताकि मैं आपको सही और सत्यापित जानकारी दे सकूं।",
            "or": "ଦୟାକରି ପ୍ରଥମେ ଆପଣଙ୍କର ସରକାରୀ ନୋଟିସ୍ ଅପଲୋଡ୍ କରନ୍ତୁ କିମ୍ବା ବାଛନ୍ତୁ, ଯାହାଫଳରେ ମୁଁ ସଠିକ୍ ତଥ୍ୟ ଦେଇପାରିବି।",
        }
        return {
            "answer": generic.get(language, generic["en"]),
            "grounded_in_case": False,
            "citations": [],
        }

    reason = case_data.get("hold_or_rejection_reason", "Verification pending")
    docs = case_data.get("required_documents", [])
    deadline = case_data.get("deadline_text", "Not specified in notice")
    rag_status = case_data.get("rule_verification_status", "unavailable")
    sources = case_data.get("rag_sources", [])
    top_source = sources[0] if sources else None

    if rag_status == "unavailable" and (
        case_data.get("scheme_name") == "Unconfirmed Scheme"
        or any(w in q for w in ["rule", "document", "do", "next", "carry", "தெரிய", "ஆவண", "करना", "दस्तावेज़"])
    ):
        unavail_map = {
            "en": UNAVAILABLE_MESSAGE,
            "ta": "அதிகாரப்பூர்வ விதி அல்லது அறிவிப்புத் தகவல் உறுதிப்படுத்தப்படவில்லை. தயவுசெய்து தெளிவான அறிவிப்பைப் பதிவேற்றவும் அல்லது அரசு அலுவலகம் / உதவியாளரைத் தொடர்பு கொள்ளவும்.",
            "hi": "आधिकारिक नियम या नोटिस विवरण की पुष्टि नहीं हो सकी। कृपया साफ़ नोटिस दोबारा अपलोड करें या सरकारी कार्यालय / सत्यापित सहायक से संपर्क करें।",
            "or": "ସରକାରୀ ନିୟମ କିମ୍ବା ନୋଟିସ୍ ତଥ୍ୟ ନିଶ୍ଚିତ ହୋଇପାରିଲା ନାହିଁ। ଦୟାକରି ସ୍ପଷ୍ଟ ନୋଟିସ୍ ଅପଲୋଡ୍ କରନ୍ତୁ କିମ୍ବା ସରକାରୀ କାର୍ଯ୍ୟାଳୟ / ସହାୟକଙ୍କ ସହ ଯୋଗାଯୋଗ କରନ୍ତୁ।",
        }
        return {
            "answer": unavail_map.get(language, UNAVAILABLE_MESSAGE),
            "grounded_in_case": True,
            "citations": [],
        }

    # Intent matching across English + transliterated/native keywords
    if any(w in q for w in ["why", "stop", "hold", "reason", "reject", "ஏன்", "நிறுத்த", "क्यों", "रोका", "କାହିଁକି", "ଅଟକି"]):
        ans = {
            "en": f"Your notice shows the following reason: {reason}. ({case_data.get('scheme_name')})",
            "ta": f"உங்கள் அறிவிப்பின்படி காரணம்: {_translate_reason_simple(reason, 'ta')}",
            "hi": f"आपके नोटिस के अनुसार कारण यह है: {_translate_reason_simple(reason, 'hi')}",
            "or": f"ଆପଣଙ୍କ ନୋଟିସ୍ ଅନୁଯାୟୀ କାରଣ ହେଉଛି: {_translate_reason_simple(reason, 'or')}",
        }
    elif any(w in q for w in ["document", "carry", "paper", "bring", "ஆவண", "கொண்டு", "दस्तावेज़", "कागज", "କାଗଜ", "କଣ ନେବି"]):
        doc_list = ", ".join(docs) if docs else "Unconfirmed — please check with the issuing office"
        ans = {
            "en": f"Based on verified official guidelines, you should carry: {doc_list}.",
            "ta": f"சரிபார்க்கப்பட்ட விதிகளின்படி நீங்கள் எடுத்துச் செல்ல வேண்டிய ஆவணங்கள்: {doc_list}.",
            "hi": f"सत्यापित नियमों के अनुसार आपको ये दस्तावेज़ ले जाने चाहिए: {doc_list}।",
            "or": f"ସରକାରୀ ନିୟମ ଅନୁଯାୟୀ ଆପଣଙ୍କୁ ଏହି କାଗଜପତ୍ର ନେବାକୁ ହେବ: {doc_list}।",
        }
    elif any(w in q for w in ["date", "deadline", "last", "when", "தேதி", "கடைசி", "तारीख", "कब", "ତାରିଖ", "ଶେଷ"]):
        ans = {
            "en": f"Deadline status from your notice: {deadline}.",
            "ta": f"உங்கள் அறிவிப்பில் உள்ள கடைசி தேதி விவரம்: {deadline}.",
            "hi": f"आपके नोटिस में अंतिम तारीख की जानकारी: {deadline}।",
            "or": f"ଆପଣଙ୍କ ନୋଟିସ୍‌ରେ ଶେଷ ତାରିଖ ସୂଚନା: {deadline}।",
        }
    else:
        office = top_source["official_contact_office"] if top_source else case_data.get("issuing_department")
        ans = {
            "en": f"Next step: Visit {office} with your Reference ID ({case_data.get('application_number')}) and verified documents to resolve '{reason}'.",
            "ta": f"அடுத்த கட்டம்: உங்கள் பதிவு எண் ({case_data.get('application_number')}) மற்றும் ஆவணங்களுடன் {office} சென்று சரிபார்ப்பை முடிக்கவும்.",
            "hi": f"अगला कदम: अपने संदर्भ नंबर ({case_data.get('application_number')}) और दस्तावेज़ों के साथ {office} जाकर सत्यापन पूरा करें।",
            "or": f"ପରବର୍ତ୍ତୀ ପଦକ୍ଷେପ: ଆପଣଙ୍କର ରେଫରେନ୍ସ ନମ୍ବର ({case_data.get('application_number')}) ଏବଂ କାଗଜପତ୍ର ସହିତ {office} କୁ ଯାଇ ଯାଞ୍ଚ ସମ୍ପୂର୍ଣ୍ଣ କରନ୍ତୁ।",
        }

    citations = [
        {"source_name": s["source_name"], "official_url": s["official_url"], "published_date": s["published_date"]}
        for s in sources[:2]
    ]
    return {
        "answer": ans.get(language, ans["en"]),
        "grounded_in_case": True,
        "citations": citations,
    }
