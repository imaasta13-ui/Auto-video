"""Free Hindi script generator (no paid API required).

Strategy:
1. Try Hindi Wikipedia search & extract API (100% free, no API key) to get
   accurate Hindi facts about the topic AND an optional topic image URL.
2. Clean the text and shape it into a natural ~40-second Hindi YouTube script
   (Hook + Factual Body + Like/Subscribe Outro, targeting ~85-105 words).
3. If Hindi Wikipedia has no matching article or network is unavailable, fall
   back to a rich, category-aware built-in Hindi script generator so the daily
   automation always succeeds without any paid API.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import List, Optional
from urllib.parse import urlparse

import requests

USER_AGENT = "AutoVideoHindiBot/1.0 (https://github.com/imaasta13-ui/Auto-video)"
HI_WIKI_API = "https://hi.wikipedia.org/w/api.php"
REQUEST_TIMEOUT = 15

# Measured with edge-tts hi-IN-MadhurNeural at default rate (~2.18 words/sec):
# 89 words ~= 40.6 seconds. Target ~76-92 words for ~35-42 second narration.
TARGET_MIN_WORDS = 76
TARGET_MAX_WORDS = 92


@dataclass
class ScriptResult:
    topic: str
    title: str
    script: str
    description: str
    tags: List[str] = field(default_factory=list)
    image_url: Optional[str] = None
    source: str = "template"


def _clean_text(text: str) -> str:
    """Remove wiki artifacts, bracketed pronunciations, and normalize spaces."""
    # Remove parenthetical blocks (often English/IPA pronunciations in Hindi wiki)
    text = re.sub(r"\([^)]{0,120}\)", " ", text)
    text = re.sub(r"\[[^\]]*\]", " ", text)
    # Remove leftover wiki punctuation/formatting symbols
    text = re.sub(r"[=*_`~#<>|{}\\]", " ", text)
    text = re.sub(r"\s+([।.,!?;:])", r"\1", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text


def _split_hindi_sentences(text: str) -> List[str]:
    """Split Hindi prose into clean sentences ending with danda/period."""
    raw = re.split(r"(?<=[।!?])\s+", text)
    sentences: List[str] = []
    for s in raw:
        s = s.strip()
        if len(s.split()) < 4:
            continue
        if not s.endswith(("।", "!", "?")):
            s = s.rstrip(".") + "।"
        sentences.append(s)
    return sentences


def _is_wiki_relevant(topic: str, page_title: str, extract: str) -> bool:
    """Reject unrelated Wikipedia search hits (e.g., actor bios for generic topics)."""
    stop_words = {
        "का", "की", "के", "को", "में", "से", "पर", "और", "है", "हैं", "था", "थी",
        "थे", "क्या", "होता", "होती", "कैसे", "क्यों", "ज़रूरी", "जरूरी", "रोचक",
        "तथ्य", "इतिहास", "कहानी", "रहस्य", "विचार", "लिए", "हमारे", "दुनिया",
        "सबसे", "बड़ा", "बड़ी", "तेज़", "तेज", "अद्भुत", "बारे", "अच्छी", "अच्छा",
        "सफलता", "आदतें", "आदत", "जीवन", "तरीके", "उपाय", "फायदे", "नुकसान",
        "शरीर", "भारत", "कार्यक्रम", "लोग", "समय", "काम", "बातें", "चीजें",
    }
    keywords = [
        w.strip(".,!?;:\"'()")
        for w in re.split(r"\s+", topic.strip())
        if len(w.strip(".,!?;:\"'()")) >= 2 and w.strip(".,!?;:\"'()") not in stop_words
    ]
    if not keywords:
        return False

    title_low = page_title.lower()
    # Direct match: at least one meaningful topic keyword appears in the article title
    if any(kw.lower() in title_low for kw in keywords):
        return True

    # Secondary match: at least two distinct topic keywords appear in the intro extract
    intro_low = extract[:400].lower()
    matched = sum(1 for kw in set(keywords) if kw.lower() in intro_low)
    return matched >= 2


def _extract_wiki_keywords(topic: str) -> List[str]:
    """Build fallback search queries from a Hindi topic phrase."""
    stop_words = {
        "का", "की", "के", "को", "में", "से", "पर", "और", "है", "हैं", "था", "थी",
        "थे", "क्या", "होता", "होती", "कैसे", "क्यों", "ज़रूरी", "जरूरी", "रोचक",
        "तथ्य", "इतिहास", "कहानी", "रहस्य", "विचार", "लिए", "हमारे", "दुनिया",
        "सबसे", "बड़ा", "बड़ी", "तेज़", "तेज", "अद्भुत", "बारे",
    }
    queries = [topic.strip()]
    words = [w for w in re.split(r"\s+", topic.strip()) if len(w) > 1 and w not in stop_words]
    if words:
        joined = " ".join(words)
        if joined != topic.strip():
            queries.append(joined)
        if len(words) >= 2:
            queries.append(" ".join(words[:2]))
    return queries


def _fetch_hindi_wiki(topic: str) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Return (page_title, clean_extract, image_url) from Hindi Wikipedia."""
    headers = {"User-Agent": USER_AGENT}

    for query in _extract_wiki_keywords(topic):
        try:
            search_resp = requests.get(
                HI_WIKI_API,
                params={
                    "action": "query",
                    "list": "search",
                    "srsearch": query,
                    "srlimit": 3,
                    "format": "json",
                    "utf8": 1,
                },
                headers=headers,
                timeout=REQUEST_TIMEOUT,
            )
            search_resp.raise_for_status()
            results = search_resp.json().get("query", {}).get("search", [])
            if not results:
                continue

            for item in results:
                page_title = item["title"]
                detail_resp = requests.get(
                    HI_WIKI_API,
                    params={
                        "action": "query",
                        "prop": "extracts|pageimages",
                        "titles": page_title,
                        "exintro": 1,
                        "explaintext": 1,
                        "piprop": "original|thumbnail",
                        "pithumbsize": 1600,
                        "format": "json",
                        "utf8": 1,
                    },
                    headers=headers,
                    timeout=REQUEST_TIMEOUT,
                )
                detail_resp.raise_for_status()
                pages = detail_resp.json().get("query", {}).get("pages", {})
                if not pages:
                    continue

                page = next(iter(pages.values()))
                extract = _clean_text(page.get("extract", ""))
                if len(extract.split()) < 25:
                    continue
                if not _is_wiki_relevant(topic, page_title, extract):
                    continue

                # Prefer high-res thumbnail/original if it is a usable photo format.
                image_url = None
                thumb = page.get("thumbnail", {})
                orig = page.get("original", {})
                for candidate in (thumb.get("source"), orig.get("source")):
                    if candidate and urlparse(candidate).path.lower().endswith(
                        (".jpg", ".jpeg", ".png", ".webp")
                    ):
                        image_url = candidate
                        break

                return page_title, extract, image_url
        except Exception:
            continue

    return None, None, None


def _compose_from_wiki(topic: str, extract: str) -> str:
    """Turn a Wikipedia extract into a tight ~40-second Hindi narration."""
    intro = f"आइए जानते हैं {topic} से जुड़ी कुछ बेहद दिलचस्प बातें।"
    outro = (
        "उम्मीद है आपको यह जानकारी पसंद आई होगी। "
        "ऐसी ही रोज़ाना हिंदी जानकारी के लिए वीडियो को लाइक करें और चैनल को सब्सक्राइब ज़रूर करें!"
    )

    reserved_words = len(intro.split()) + len(outro.split())
    max_body_words = max(40, TARGET_MAX_WORDS - reserved_words)

    sentences = _split_hindi_sentences(extract)
    body_parts: List[str] = []
    word_count = 0

    for sentence in sentences:
        s_words = len(sentence.split())
        if body_parts and word_count + s_words > max_body_words:
            break
        # Skip overly long single sentence if we have nothing yet by trimming safely.
        if not body_parts and s_words > max_body_words + 15:
            trimmed = " ".join(sentence.split()[:max_body_words]).rstrip(",;") + "।"
            body_parts.append(trimmed)
            word_count += len(trimmed.split())
            break
        body_parts.append(sentence)
        word_count += s_words
        if word_count >= TARGET_MIN_WORDS - reserved_words and len(body_parts) >= 2:
            break

    if not body_parts:
        return _compose_fallback_script(topic)

    # Pad slightly if the wiki intro was very short.
    if reserved_words + word_count < TARGET_MIN_WORDS:
        filler = (
            f"यही वजह है कि {topic} आज भी लोगों के लिए जिज्ञासा और सीखने का एक महत्वपूर्ण विषय बना हुआ है।"
        )
        body_parts.append(filler)

    return " ".join([intro, *body_parts, outro])


def _compose_fallback_script(topic: str) -> str:
    """Generate a natural ~40-second Hindi script when Wikipedia has no match."""
    t = topic.strip()
    if any(k in t for k in ("विचार", "सफलता", "मोटिवेशन", "जीवन", "आदत", "लक्ष्य")):
        return (
            f"क्या आप जानते हैं कि {t} आपकी सोच और जीवन को एक नई दिशा दे सकते हैं? "
            "हर बड़े बदलाव की शुरुआत एक छोटे से सही कदम से होती है। "
            "जब हम रोज़ अपने लक्ष्य पर थोड़ा-थोड़ा ध्यान देते हैं, तो कठिन से कठिन रास्ता भी आसान लगने लगता है। "
            "असफलता से घबराने के बजाय उससे सीखना ही असली समझदारी है। "
            "खुद पर भरोसा रखें, मेहनत जारी रखें, और सकारात्मक सोच के साथ आगे बढ़ें। "
            "ऐसी ही प्रेरणादायक हिंदी वीडियो के लिए लाइक करें और चैनल को सब्सक्राइब ज़रूर करें!"
        )
    if any(k in t for k in ("नींद", "स्वास्थ्य", "शरीर", "सेहत", "योग", "भोजन", "दिमाग")):
        return (
            f"क्या आपने कभी सोचा है कि {t} हमारी रोज़मर्रा की ज़िंदगी में कितनी बड़ी भूमिका निभाता है? "
            "हमारा शरीर और दिमाग एक बेहतरीन मशीन की तरह काम करते हैं, जिसे सही देखभाल और समय पर आराम की ज़रूरत होती है। "
            "जब हम इसे संतुलित दिनचर्या, पर्याप्त पानी और सही पोषण देते हैं, तो हमारी याददाश्त, ऊर्जा और एकाग्रता तेज़ी से बढ़ती है। "
            "छोटी-छोटी अच्छी आदतें ही लंबे समय तक स्वस्थ रहने का सबसे बड़ा राज़ हैं। "
            "अगर यह जानकारी उपयोगी लगी हो, तो वीडियो को लाइक करें और चैनल को सब्सक्राइब ज़रूर करें!"
        )
    if any(k in t for k in ("अंतरिक्ष", "ग्रह", "तारा", "सूर्य", "चंद्र", "ब्लैक", "विज्ञान", "इसरो")):
        return (
            f"क्या आप {t} के बारे में जानते हैं? विज्ञान और अंतरिक्ष की दुनिया अनगिनत रहस्यों से भरी हुई है। "
            "हर खोज हमें यह समझाती है कि यह ब्रह्मांड कितना विशाल, अद्भुत और रोमांचक है। "
            "वैज्ञानिक लगातार आधुनिक तकनीक और मिशनों की मदद से नए तथ्य सामने ला रहे हैं, "
            "जिनसे हमें अपनी पृथ्वी और भविष्य को बेहतर ढंग से समझने में मदद मिलती है। "
            f"यही कारण है कि {t} आज भी हर उम्र के लोगों को रोमांचित करता है। "
            "ऐसी ही शानदार विज्ञान जानकारी के लिए वीडियो को लाइक करें और चैनल को सब्सक्राइब ज़रूर करें!"
        )
    if any(k in t for k in ("इतिहास", "गुफा", "किला", "ताजमहल", "भारत", "रेलवे", "कहानी")):
        return (
            f"आज हम जानेंगे {t} से जुड़ी कुछ बेहद खास बातें। "
            "इतिहास सिर्फ़ पुरानी तारीख़ों का नाम नहीं है, बल्कि यह हमें हमारी संस्कृति, मेहनत और विरासत की झलक दिखाता है। "
            "बीते समय के अद्भुत निर्माण, साहसिक फैसले और अनोखी परंपराएं आज भी हमें प्रेरित करती हैं। "
            f"{t} जैसी कहानियां बताती हैं कि इंसान की कल्पना और लगन से क्या कुछ संभव है। "
            "अपनी विरासत को जानना और उसे संजोए रखना हम सबके लिए गर्व की बात है। "
            "ऐसी ही रोचक हिंदी जानकारी के लिए वीडियो को लाइक करें और चैनल को सब्सक्राइब ज़रूर करें!"
        )
    return (
        f"क्या आप {t} के बारे में यह दिलचस्प जानकारी जानते हैं? आइए आज इसी विषय को आसान शब्दों में समझते हैं। "
        f"{t} एक ऐसा विषय है जिसके बारे में हर किसी को बुनियादी बातें पता होनी चाहिए। "
        "जब हम चीज़ों को गहराई से और आसान उदाहरणों के साथ देखते हैं, तो वे न सिर्फ़ आसानी से याद रहती हैं, "
        "बल्कि हमारा ज्ञान और नज़रिया भी और बेहतर होता है। "
        "सीखने की कोई उम्र नहीं होती, हर दिन एक नई बात जानना ही सबसे बड़ी ताकत है। "
        "अगर आपको यह वीडियो पसंद आया हो, तो लाइक करें, शेयर करें और चैनल को सब्सक्राइब ज़रूर करें!"
    )


def _build_title(topic: str) -> str:
    """Create a clean, punchy YouTube title within the 100-char limit."""
    suffix = " | रोचक जानकारी"
    max_topic_len = 100 - len(suffix)
    clean_topic = topic.strip()
    if len(clean_topic) <= max_topic_len:
        return f"{clean_topic}{suffix}"
    return clean_topic[:97].rstrip() + "..."


def _build_description(topic: str, script: str, source: str) -> str:
    """Create an SEO-friendly Hindi YouTube description."""
    source_line = (
        "\n\nस्रोत: हिंदी विकिपीडिया (संपादित सारांश)" if source == "hindi_wikipedia" else ""
    )
    return (
        f"{topic} के बारे में जानें सिर्फ़ 40 सेकंड में!\n\n"
        f"{script}"
        f"{source_line}\n\n"
        "अगर वीडियो पसंद आए तो Like करें, Comment में अपना अगला topic लिखें, "
        "और रोज़ाना ऐसी ही हिंदी जानकारी के लिए Channel को Subscribe ज़रूर करें!\n\n"
        "#Hindi #Facts #Knowledge #Shorts #Education #AutoVideo"
    )


def _build_tags(topic: str) -> List[str]:
    """Generate relevant Hindi + general YouTube tags."""
    base_tags = [
        topic.strip()[:40],
        "Hindi Facts",
        "रोचक तथ्य",
        "Hindi Knowledge",
        "General Knowledge Hindi",
        "Education",
        "India",
    ]
    # Add short meaningful keywords from the topic itself.
    for word in topic.split():
        clean = word.strip(".,!?;:\"'()")
        if len(clean) >= 3 and clean not in base_tags:
            base_tags.append(clean[:30])
        if len(base_tags) >= 12:
            break
    return base_tags


def generate_script(topic: str) -> ScriptResult:
    """Generate a ~40-second Hindi script and YouTube metadata for `topic`."""
    topic = topic.strip()
    if not topic:
        raise ValueError("Topic khali nahi ho sakta.")

    wiki_title, extract, image_url = _fetch_hindi_wiki(topic)
    if extract:
        script = _compose_from_wiki(topic, extract)
        source = "hindi_wikipedia"
        print(f"[Script] Hindi Wikipedia article mila: '{wiki_title}'")
    else:
        script = _compose_fallback_script(topic)
        source = "template"
        print("[Script] Wikipedia match nahi mila — built-in Hindi script generator use hua.")

    word_count = len(script.split())
    print(f"[Script] Total words: {word_count} (target ~40 sec narration)")

    return ScriptResult(
        topic=topic,
        title=_build_title(topic),
        script=script,
        description=_build_description(topic, script, source),
        tags=_build_tags(topic),
        image_url=image_url,
        source=source,
    )
