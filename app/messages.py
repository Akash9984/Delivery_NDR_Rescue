"""Keyed multilingual templates (English, Hinglish, Hindi Devanagari, Tamil)."""
from __future__ import annotations

_SLOT_LABELS = {
    "en": {"morning": "morning", "afternoon": "afternoon", "evening": "evening"},
    "hinglish": {"morning": "subah", "afternoon": "dopahar", "evening": "shaam"},
    "hi": {"morning": "सुबह", "afternoon": "दोपहर", "evening": "शाम"},
    "ta": {"morning": "காலை", "afternoon": "பிற்பகல்", "evening": "மாலை"},
}

TEMPLATES: dict[str, dict[str, str]] = {
    "OPEN_UNREACHABLE": {
        "en": "Hi! We missed you during the delivery attempt for {awb}. What date and slot works for another attempt (today to +3 days, no Sunday: morning, afternoon, or evening)?",
        "hinglish": "Hi! {awb} ki delivery attempt miss ho gayi. Re-attempt ke liye kaunsi date aur time slot theek rahega (aaj se agle 3 din, Sunday chhodkar: subah, dopahar, ya shaam)?",
        "hi": "नमस्ते! {awb} की डिलीवरी कोशिश में आपसे संपर्क नहीं हो सका। दोबारा डिलीवरी के लिए कौनसी तारीख और समय ठीक रहेगा (आज से 3 दिन तक, रविवार को छोड़कर: सुबह, दोपहर या शाम)?",
        "ta": "வணக்கம்! {awb} டெலிவரி முயற்சியின் போது உங்களை தொடர்பு கொள்ள முடியவில்லை. மீண்டும் டெலிவரிக்கு எந்த தேதி மற்றும் நேரம் வசதி (இன்று முதல் 3 நாட்கள், ஞாயிறு தவிர: காலை, பிற்பகல் அல்லது மாலை)?",
    },
    "OPEN_ADDRESS": {
        "en": "Hi! We couldn't deliver {awb} due to an address issue. Please send the corrected house/flat address, a nearby landmark, and the 6-digit pincode.",
        "hinglish": "Hi! Address issue ki wajah se {awb} deliver nahi ho saka. Please correct house/flat address, paas ka landmark aur 6-digit pincode bhej dein.",
        "hi": "नमस्ते! पते की समस्या के कारण {awb} डिलीवर नहीं हो सका। कृपया सही घर/फ्लैट का पता, पास का लैंडमार्क और 6 अंकों का पिनकोड भेजें।",
        "ta": "வணக்கம்! முகவரி சிக்கலால் {awb} டெலிவரி செய்ய முடியவில்லை. சரியான வீடு/பிளாட் முகவரி, அருகிலுள்ள அடையாளம் மற்றும் 6 இலக்க பின்கோடை அனுப்பவும்.",
    },
    "OPEN_REFUSED": {
        "en": "Hi! The courier reported that {awb} was refused or not expected. Did someone in your household place this order, or should we cancel and return it?",
        "hinglish": "Hi! Courier ke hisaab se {awb} refuse hua ya expected nahi tha. Kya ghar mein kisi ne ye order kiya tha, ya hum ise cancel karke return kar dein?",
        "hi": "नमस्ते! कूरियर के अनुसार {awb} लेने से मना किया गया या ऑर्डर पहचान में नहीं आया। क्या परिवार के किसी सदस्य ने यह ऑर्डर किया था, या इसे रद्द करके वापस भेज दें?",
        "ta": "வணக்கம்! கூரியர் தகவலின்படி {awb} மறுக்கப்பட்டது அல்லது எதிர்பார்க்கப்படவில்லை. வீட்டில் யாராவது ஆர்டர் செய்தீர்களா, அல்லது இதை ரத்து செய்து திருப்பி அனுப்பலாமா?",
    },
    "OPEN_COD": {
        "en": "Hi! We couldn't complete COD delivery for {awb}. Would you like to switch to prepaid (we'll send a payment link via TMS), or schedule another delivery slot?",
        "hinglish": "Hi! {awb} ki COD delivery complete nahi ho saki. Kya aap prepaid par switch karna chahenge (TMS payment link bhejega), ya naya delivery slot chunna chahenge?",
        "hi": "नमस्ते! {awb} की कैश ऑन डिलीवरी पूरी नहीं हो सकी। क्या आप प्रीपेड पर स्विच करना चाहेंगे (TMS भुगतान लिंक भेजेगा), या दूसरी डिलीवरी का समय चुनें?",
        "ta": "வணக்கம்! {awb} COD டெலிவரி முடியவில்லை. ப்ரீபெய்ட் முறைக்கு மாற விரும்புகிறீர்களா (TMS கட்டண இணைப்பை அனுப்பும்), அல்லது வேறு டெலிவரி நேரம் வேண்டுமா?",
    },
    "REQUEST_ADDRESS": {
        "en": "Please share the corrected house/flat address, a nearby landmark, and the complete 6-digit pincode.",
        "hinglish": "Please sahi house/flat address, paas ka landmark aur complete 6-digit pincode bhej dein.",
        "hi": "कृपया सही घर/फ्लैट का पता, पास का लैंडमार्क और पूरा 6 अंकों का पिनकोड भेजें।",
        "ta": "சரியான வீடு/பிளாட் முகவரி, அருகிலுள்ள அடையாளம் மற்றும் முழு 6 இலக்க பின்கோடை அனுப்பவும்.",
    },
    "REQUEST_ADDRESS_PARTIAL": {
        "en": "I have the pincode, but still need both the house/flat address and a nearby landmark.",
        "hinglish": "Pincode mil gaya, lekin abhi bhi house/flat address aur paas ka landmark chahiye.",
        "hi": "पिनकोड मिल गया है, लेकिन अभी भी घर/फ्लैट का पता और पास का लैंडमार्क चाहिए।",
        "ta": "பின்கோடு கிடைத்தது, ஆனால் வீடு/பிளாட் முகவரி மற்றும் அருகிலுள்ள அடையாளம் இரண்டும் தேவை.",
    },
    "INVALID_PINCODE": {
        "en": "That pincode is incomplete or not serviceable. Please check it and send a valid, serviceable 6-digit pincode.",
        "hinglish": "Ye pincode adhura hai ya serviceable nahi hai. Please check karke valid 6-digit pincode bhej dein.",
        "hi": "यह पिनकोड अधूरा है या इस पते पर सेवा उपलब्ध नहीं है। कृपया सही 6 अंकों का पिनकोड भेजें।",
        "ta": "இந்த பின்கோடு முழுமையாக இல்லை அல்லது சேவை இல்லை. தயவுசெய்து சரியான 6 இலக்க பின்கோடை அனுப்பவும்.",
    },
    "REQUEST_DATE_SLOT": {
        "en": "What date and slot works for another attempt: morning, afternoon, or evening? (Today to +3 days, excluding Sunday.)",
        "hinglish": "Kaunsi date aur slot theek rahega: subah, dopahar, ya shaam? (Aaj se 3 din tak, Sunday chhodkar.)",
        "hi": "दोबारा डिलीवरी के लिए कौनसी तारीख और समय ठीक रहेगा: सुबह, दोपहर या शाम? (आज से 3 दिन तक, रविवार को छोड़कर।)",
        "ta": "மீண்டும் டெலிவரிக்கு எந்த தேதி மற்றும் நேரம் வசதி: காலை, பிற்பகல் அல்லது மாலை? (இன்று முதல் 3 நாட்கள், ஞாயிறு தவிர.)",
    },
    "REQUEST_SLOT_ONLY": {
        "en": "Got the date ({date}). Which slot works best: morning, afternoon, or evening?",
        "hinglish": "Date ({date}) note kar li. Kaunsa slot theek rahega: subah, dopahar, ya shaam?",
        "hi": "तारीख ({date}) नोट कर ली। कौनसा समय ठीक रहेगा: सुबह, दोपहर या शाम?",
        "ta": "தேதி ({date}) குறித்துக் கொண்டேன். எந்த நேரம் வசதி: காலை, பிற்பகல் அல்லது மாலை?",
    },
    "INVALID_DATE": {
        "en": "That date is unavailable. Please choose today through the next 3 days, excluding Sunday.",
        "hinglish": "Ye date available nahi hai. Please aaj se agle 3 din mein koi date chunein (Sunday chhodkar).",
        "hi": "यह तारीख उपलब्ध नहीं है। कृपया आज से अगले 3 दिनों में से कोई तारीख चुनें (रविवार को छोड़कर)।",
        "ta": "இந்த தேதி கிடைக்கவில்லை. இன்று முதல் அடுத்த 3 நாட்களுக்குள் (ஞாயிறு தவிர) ஒரு தேதியைத் தேர்ந்தெடுக்கவும்.",
    },
    "CLARIFY_REFUSAL": {
        "en": "No problem. Did someone in your household place this order, or would you like us to cancel and return it?",
        "hinglish": "Koi baat nahi. Kya ghar mein kisi ne ye order kiya tha, ya hum ise cancel karke return kar dein?",
        "hi": "कोई बात नहीं। क्या परिवार में किसी ने यह ऑर्डर किया था, या इसे रद्द करके वापस भेज दें?",
        "ta": "பரவாயில்லை. வீட்டில் யாராவது ஆர்டர் செய்தீர்களா, அல்லது இதை ரத்து செய்து திருப்பி அனுப்பலாமா?",
    },
    "CONFIRM_REATTEMPT": {
        "en": "Please confirm: schedule delivery on {date} ({slot})? Reply yes or no.",
        "hinglish": "Please confirm karein: {date} ({slot}) ko re-attempt schedule kar doon? Haan ya nahi reply karein.",
        "hi": "कृपया पुष्टि करें: क्या {date} ({slot}) को दोबारा डिलीवरी तय कर दूँ? हाँ या नहीं लिखें।",
        "ta": "உறுதிப்படுத்தவும்: {date} ({slot}) அன்று மீண்டும் டெலிவரி பதிவு செய்யவா? ஆம் அல்லது இல்லை என பதிலளிக்கவும்.",
    },
    "CONFIRM_ADDRESS": {
        "en": "Please confirm: update address to \"{line1}\", landmark \"{landmark}\", pincode {pincode}? Reply yes or no.",
        "hinglish": "Please confirm karein: address \"{line1}\", landmark \"{landmark}\", pincode {pincode} update kar doon? Haan ya nahi reply karein.",
        "hi": "कृपया पुष्टि करें: पता \"{line1}\", लैंडमार्क \"{landmark}\", पिनकोड {pincode} अपडेट कर दूँ? हाँ या नहीं लिखें।",
        "ta": "உறுதிப்படுத்தவும்: முகவரி \"{line1}\", அடையாளம் \"{landmark}\", பின்கோடு {pincode} மாற்றவா? ஆம் அல்லது இல்லை என பதிலளிக்கவும்.",
    },
    "CONFIRM_PREPAID": {
        "en": "Please confirm: switch this order to prepaid? The TMS will send the payment link. Reply yes or no.",
        "hinglish": "Please confirm karein: is order ko prepaid par switch kar doon? Payment link TMS bhejega. Haan ya nahi reply karein.",
        "hi": "कृपया पुष्टि करें: इस ऑर्डर को प्रीपेड पर बदल दूँ? भुगतान लिंक TMS भेजेगा। हाँ या नहीं लिखें।",
        "ta": "உறுதிப்படுத்தவும்: இந்த ஆர்டரை ப்ரீபெய்ட் முறைக்கு மாற்றவா? கட்டண இணைப்பை TMS அனுப்பும். ஆம் அல்லது இல்லை என பதிலளிக்கவும்.",
    },
    "CONFIRM_RTO": {
        "en": "Please confirm: cancel this delivery and return the order? Reply yes or no.",
        "hinglish": "Please confirm karein: ye delivery cancel karke order return kar doon? Haan ya nahi reply karein.",
        "hi": "कृपया पुष्टि करें: क्या इस डिलीवरी को रद्द करके ऑर्डर वापस भेज दूँ? हाँ या नहीं लिखें।",
        "ta": "உறுதிப்படுத்தவும்: இந்த டெலிவரியை ரத்து செய்து ஆர்டரை திருப்பி அனுப்பவா? ஆம் அல்லது இல்லை என பதிலளிக்கவும்.",
    },
    "CONFIRM_CLARIFY": {
        "en": "Please reply yes to confirm or no to change that request.",
        "hinglish": "Please confirm karne ke liye haan ya badalne ke liye nahi reply karein.",
        "hi": "कृपया पुष्टि के लिए हाँ या बदलने के लिए नहीं लिखें।",
        "ta": "உறுதிப்படுத்த ஆம் அல்லது மாற்ற இல்லை என பதிலளிக்கவும்.",
    },
    "OUTCOME_DECLINED": {
        "en": "Okay, I didn't make that change. What would you like us to do instead?",
        "hinglish": "Theek hai, maine koi change nahi kiya. Aap kya karwana chahenge?",
        "hi": "ठीक है, मैंने कोई बदलाव नहीं किया है। आप क्या करना चाहेंगे?",
        "ta": "சரி, நான் எந்த மாற்றமும் செய்யவில்லை. அதற்கு பதிலாக என்ன செய்ய வேண்டும்?",
    },
    "DONE_REATTEMPT": {
        "en": "Done! Your re-attempt is scheduled for {date} ({slot}).",
        "hinglish": "Ho gaya! Aapka re-attempt {date} ({slot}) ke liye schedule ho gaya hai.",
        "hi": "हो गया! आपकी दोबारा डिलीवरी {date} ({slot}) के लिए तय हो गई है।",
        "ta": "முடிந்தது! உங்கள் மீண்டும் டெலிவரி {date} ({slot}) அன்று பதிவு செய்யப்பட்டது.",
    },
    "DONE_ADDRESS": {
        "en": "Done! Your corrected address and landmark have been saved for the courier.",
        "hinglish": "Ho gaya! Aapka corrected address aur landmark courier ke liye save kar diya hai.",
        "hi": "हो गया! आपका सुधारा हुआ पता और लैंडमार्क कूरियर के लिए सेव कर दिया गया है।",
        "ta": "முடிந்தது! உங்கள் திருத்திய முகவரி மற்றும் அடையாளம் கூரியருக்காக பதிவு செய்யப்பட்டது.",
    },
    "DONE_PREPAID": {
        "en": "Done! Payment mode is switched to prepaid. TMS will share the payment link.{link_suffix}",
        "hinglish": "Ho gaya! Payment mode prepaid par switch ho gaya hai. TMS payment link share karega.{link_suffix}",
        "hi": "हो गया! भुगतान मोड प्रीपेड पर बदल दिया गया है। TMS भुगतान लिंक भेजेगा।{link_suffix}",
        "ta": "முடிந்தது! கட்டண முறை ப்ரீபெய்டுக்கு மாற்றப்பட்டது. TMS கட்டண இணைப்பை அனுப்பும்.{link_suffix}",
    },
    "DONE_RTO": {
        "en": "Understood. I've recorded your request to cancel and return this delivery.",
        "hinglish": "Samajh gaya. Delivery cancel aur return karne ki request record kar li hai.",
        "hi": "समझ गया। मैंने इस डिलीवरी को रद्द करके वापस भेजने का अनुरोध दर्ज कर लिया है।",
        "ta": "புரிந்தது. இந்த டெலிவரியை ரத்து செய்து திருப்பி அனுப்பும் கோரிக்கையை பதிவு செய்துவிட்டேன்.",
    },
    "NO_PROMISE": {
        "en": "I can't promise any discount, refund, or free delivery. I can help schedule another attempt or record a return request.",
        "hinglish": "Main koi discount, refund ya free delivery promise nahi kar sakta. Main re-attempt schedule ya return request record karne mein help kar sakta hoon.",
        "hi": "मैं किसी छूट, रिफंड या मुफ्त डिलीवरी का वादा नहीं कर सकता। मैं दोबारा डिलीवरी या वापसी का अनुरोध दर्ज कर सकता हूँ।",
        "ta": "தள்ளுபடி, பணத்திருப்பு அல்லது இலவச டெலிவரியை உறுதி செய்ய முடியாது. மீண்டும் டெலிவரி அல்லது திருப்பி அனுப்பும் கோரிக்கையை பதிவு செய்யலாம்.",
    },
    "OFF_TOPIC": {
        "en": "I can only help with this delivery. Would you like to reschedule (share a date and slot), update the address, or cancel?",
        "hinglish": "Main sirf is delivery mein help kar sakta hoon. Re-attempt ke liye date aur slot batayein, address update karein, ya cancel karne ko bolein.",
        "hi": "मैं केवल इस डिलीवरी में मदद कर सकता हूँ। दोबारा कोशिश के लिए तारीख और समय बताएं, पता अपडेट करें, या रद्द करने को कहें।",
        "ta": "இந்த டெலிவரிக்கு மட்டுமே உதவ முடியும். மீண்டும் வர தேதி மற்றும் நேரம் சொல்லுங்கள், முகவரியை மாற்றுங்கள், அல்லது ரத்து செய்யச் சொல்லுங்கள்.",
    },
    "OPT_OUT_CONFIRM": {
        "en": "Understood. You've been opted out and we won't send any more messages about this delivery.",
        "hinglish": "Samajh gaya. Aapko opt-out kar diya hai, ab is delivery ke baare mein aur messages nahi aayenge.",
        "hi": "समझ गया। आपको मैसेज भेजना बंद कर दिया गया है और अब इस डिलीवरी से जुड़े कोई संदेश नहीं आएंगे।",
        "ta": "புரிந்தது. இனி இந்த டெலிவரி குறித்து எந்த செய்தியும் அனுப்ப மாட்டோம்.",
    },
    "ABUSE_CLOSED": {
        "en": "I'm sorry this has been frustrating. I'll end this chat politely and our delivery team is available if you need help later. Take care.",
        "hinglish": "Maafi chahta hoon aapko pareshani hui. Main yeh chat yahin close kar raha hoon; zaroorat ho to hamari delivery team madad ke liye available hai.",
        "hi": "असुविधा के लिए खेद है। मैं इस चैट को सम्मानपूर्वक यहीं बंद कर रहा हूँ; ज़रूरत पड़ने पर हमारी डिलीवरी टीम सहायता के लिए उपलब्ध है।",
        "ta": "உங்களுக்கு ஏற்பட்ட சிரமத்திற்கு வருந்துகிறேன். இந்த உரையாடலை மரியாதையுடன் முடிக்கிறேன்; உதவி தேவைப்பட்டால் எங்கள் டெலிவரி குழு உள்ளது.",
    },
    "REMINDER": {
        "en": "Just checking in about your delivery ({awb}). Reply here if you'd like to reschedule or need help. Reply STOP to opt out of messages.",
        "hinglish": "Aapki delivery ({awb}) ke baare mein chhota reminder. Re-attempt ya help ke liye yahan reply karein. Messages band karne ke liye STOP likhein.",
        "hi": "आपकी डिलीवरी ({awb}) के बारे में एक छोटा रिमाइंडर। मदद या दोबारा डिलीवरी के लिए यहां जवाब दें। संदेश बंद करने के लिए STOP लिखें।",
        "ta": "உங்கள் டெலிவரி ({awb}) பற்றிய சிறிய நினைவூட்டல். உதவி அல்லது மீண்டும் டெலிவரிக்கு இங்கே பதிலளிக்கவும். செய்திகளை நிறுத்த STOP என அனுப்பவும்.",
    },
    "TMS_WRITE_REVIEW": {
        "en": "I've saved your request for our delivery ops team to confirm shortly.",
        "hinglish": "Aapki request save kar li hai; hamari delivery ops team jaldi confirm karegi.",
        "hi": "आपका अनुरोध सुरक्षित कर लिया गया है; हमारी डिलीवरी ऑप्स टीम शीघ्र पुष्टि करेगी।",
        "ta": "உங்கள் கோரிக்கை சேமிக்கப்பட்டது; எங்கள் டெலிவரி குழு விரைவில் உறுதிப்படுத்தும்.",
    },
}


def render_message(key: str, language: str, **kwargs: str) -> str:
    lang = language if language in {"en", "hinglish", "hi", "ta"} else "en"
    if "slot" in kwargs and kwargs["slot"]:
        kwargs["slot"] = _SLOT_LABELS.get(lang, _SLOT_LABELS["en"]).get(kwargs["slot"], kwargs["slot"])
    template = TEMPLATES[key].get(lang) or TEMPLATES[key]["en"]
    return template.format(**kwargs)
