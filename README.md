# Auto-Video: ऑटोमैटिक हिंदी इलेक्ट्रीशियन YouTube वीडियो सिस्टम

यह रिपॉज़िटरी बिना किसी paid API के, बिल्कुल फ्री टूल्स से हर रोज़ सुबह **9:00 बजे (India Time / IST)** आम आदमी और नए इलेक्ट्रीशियन के लिए एक **हिंदी एजुकेशनल YouTube वीडियो** अपने आप बनाती और अपलोड करती है।

## यह सिस्टम क्या करता है?

1. `topics.txt` से **30 इलेक्ट्रीशियन टॉपिक्स** में से ऐसा पहला टॉपिक चुनता है जो पहले इस्तेमाल नहीं हुआ (`used_topics.txt` चेक करके)।
2. हर वीडियो की हिंदी स्क्रिप्ट इस फिक्स फॉर्मेट में लिखता है:
   - **पहले ~3 सेकंड में सवाल** (hook)
   - **आसान हिंदी में जवाब** (आम आदमी और नए इलेक्ट्रीशियन के लिए)
   - **आख़िर में सेफ्टी टिप** + ज़रूरी लाइन: *"बिजली का काम करने से पहले मेन स्विच बंद करें।"*
3. **edge-tts** (`hi-IN-MadhurNeural` आवाज़) से साफ हिंदी वॉइसओवर (~35–42 सेकंड) बनाता है।
4. एक फोटो (टॉपिक से जुड़ी फोटो या `assets/` की फोटो) पर **बड़ा हिंदी टाइटल**, नीचे **सुरक्षा रिमाइंडर** और हल्का **zoom effect** लगाकर **1280×720 (HD)** वीडियो रेंडर करता है।
5. **YouTube Data API v3** से आकर्षक हिंदी टाइटल (जैसे *"MCB बार बार क्यों गिरता है? असली वजह"*), डिस्क्रिप्शन और टैग्स के साथ वीडियो अपलोड करता है।
6. सफल अपलोड के बाद उस टॉपिक को `used_topics.txt` में जोड़ देता है ताकि वही टॉपिक दोबारा न बने।
7. GitHub Actions हर रोज़ **सुबह 9:00 AM IST** (`30 3 * * *` UTC) पर यह पूरा काम अपने आप चलाता है।

---

## जरूरी GitHub Secrets कैसे डालें? (स्टेप-बाय-स्टेप गाइड)

इस सिस्टम को सिर्फ़ **2 GitHub Secrets** चाहिए:
- `YOUTUBE_CLIENT_SECRET`
- `YOUTUBE_TOKEN`

### स्टेप 1: Google Cloud Console में YouTube Data API चालू करें

1. [Google Cloud Console](https://console.cloud.google.com/) खोलें और अपने Google अकाउंट से लॉग-इन करें।
2. ऊपर **Select a project → New Project** पर क्लिक करें, नाम रखें (जैसे `auto-video`) और **Create** दबाएं।
3. बाएं मेनू से **APIs & Services → Library** में जाएं।
4. सर्च करें: **YouTube Data API v3**, उस पर क्लिक करें और **Enable** बटन दबाएं।

### स्टेप 2: OAuth Consent Screen सेट करें

1. बाएं मेनू से **APIs & Services → OAuth consent screen** (या Google Auth Platform) पर जाएं।
2. User Type में **External** चुनें और **Create** दबाएं।
3. App name (जैसे `Auto Video`), अपना Support email और Developer contact email भरकर सेव करें।
4. **Test users** (Audience) में अपना वही Gmail/Google अकाउंट जोड़ें जिस पर आपका YouTube चैनल है।

> **महत्वपूर्ण टिप (7 दिन वाली प्रॉब्लम से बचें):**
> अगर ऐप **Testing** मोड में रहता है, तो Google का refresh token हर **7 दिन** में expire हो जाता है। लगातार बिना रुके चलाने के लिए OAuth consent screen में **Publish App** बटन दबा दें (पर्सनल इस्तेमाल के लिए YouTube upload चल जाएगा, अनवेरिफ़ाइड स्क्रीन पर सिर्फ़ एक बार "Continue" करना होता है)।

### स्टेप 3: `client_secret.json` डाउनलोड करें

1. **APIs & Services → Credentials** पर जाएं।
2. ऊपर **+ Create Credentials → OAuth client ID** चुनें।
3. Application type में **Desktop app** चुनें, नाम दें (जैसे `Auto Video Desktop`) और **Create** दबाएं।
4. डाउनलोड आइकन दबाकर JSON फ़ाइल डाउनलोड करें और उसका नाम `client_secret.json` रख दें।

### स्टेप 4: `YOUTUBE_TOKEN` (token.json) बनाएं

अपने कंप्यूटर/लैपटॉप पर यह 3 कमांड चलाएं:

```bash
# 1. Repository के फोल्डर में जाएं जहाँ client_secret.json रखी है
pip install google-auth-oauthlib google-auth-httplib2 google-api-python-client

# 2. Token बनाने वाली स्क्रिप्ट चलाएं
python generate_token.py
```

1. ब्राउज़र खुलेगा — अपने YouTube चैनल वाले Google अकाउंट से लॉग-इन करें।
2. अगर *"Google hasn't verified this app"* दिखे, तो **Advanced → Go to Auto Video (unsafe)** पर क्लिक करें।
3. YouTube upload permission को **Allow / Continue** करें।
4. फोल्डर में `token.json` नाम की नई फ़ाइल बन जाएगी।

> **ध्यान दें:** `client_secret.json` और `token.json` को कभी भी GitHub पर commit या push न करें। यह पहले से `.gitignore` में ब्लॉक हैं।

### स्टेप 5: GitHub में दोनों Secrets जोड़ें

1. अपनी GitHub रिपॉज़िटरी **`imaasta13-ui/Auto-video`** खोलें।
2. ऊपर **Settings** टैब पर क्लिक करें।
3. बाएं साइडबार में **Secrets and variables → Actions** चुनें।
4. **New repository secret** बटन दबाएं और पहला secret डालें:
   - **Name:** `YOUTUBE_CLIENT_SECRET`
   - **Secret:** `client_secret.json` फ़ाइल को Notepad में खोलकर उसका **पूरा JSON टेक्स्ट** (शुरुआती `{` से आख़िरी `}` तक) कॉपी-पेस्ट करें।
   - **Add secret** पर क्लिक करें।
5. फिर से **New repository secret** दबाएं और दूसरा secret डालें:
   - **Name:** `YOUTUBE_TOKEN`
   - **Secret:** `token.json` फ़ाइल को Notepad में खोलकर उसका **पूरा JSON टेक्स्ट** (शुरुआती `{` से आख़िरी `}` तक) कॉपी-पेस्ट करें।
   - **Add secret** पर क्लिक करें।

### स्टेप 6: GitHub Actions की Write Permission चेक करें

ताकि वर्कफ़्लो `used_topics.txt` को अपने आप अपडेट कर सके:
1. GitHub रिपॉज़िटरी में **Settings → Actions → General** पर जाएं।
2. नीचे **Workflow permissions** में **Read and write permissions** चुनें और **Save** दबाएं।

---

## पहली बार टेस्ट कैसे करें?

1. रिपॉज़िटरी के **Actions** टैब पर जाएं।
2. बाईं तरफ **Daily Auto YouTube Video (9 AM IST)** चुनें।
3. **Run workflow** पर क्लिक करें:
   - पहले **dry_run** को टिक (`true`) करके चलाएं — इससे वीडियो बन जाएगा और आप उसे Artifacts से डाउनलोड करके देख सकेंगे (YouTube पर अपलोड नहीं होगा)।
   - सब ठीक लगे तो **dry_run** अनटिक (`false`) रखकर चलाएं — वीडियो सीधे आपके YouTube चैनल पर अपलोड हो जाएगा!

---

## कस्टमाइज़ेशन

- **नए टॉपिक जोड़ना:** `topics.txt` खोलें और हर लाइन में एक नया हिंदी टॉपिक लिखें।
- **अपनी बैकग्राउंड फोटो लगाना:** अपनी `jpg` या `png` फोटो `assets/` फोल्डर में डालें (जैसे `assets/default_bg.jpg`)।
  - अगर आप हमेशा अपनी `assets/` की ही फोटो इस्तेमाल करना चाहते हैं, तो `.github/workflows/daily_video.yml` में `BG_MODE: 'local'` कर दें।
- **वीडियो प्राइवेसी बदलना:** टेस्ट के लिए `.github/workflows/daily_video.yml` में `YOUTUBE_PRIVACY_STATUS: 'public'` की जगह `'unlisted'` या `'private'` रख सकते हैं।
- **समय बदलना:** अभी `cron: '30 3 * * *'` सेट है, जो भारत के समय अनुसार रोज़ **सुबह 9:00 बजे (IST)** है।

---

## फ़ाइलों का परिचय

| फ़ाइल | काम |
| --- | --- |
| `topics.txt` | आने वाले वीडियो टॉपिक्स की लिस्ट |
| `used_topics.txt` | इस्तेमाल हो चुके टॉपिक्स का रिकॉर्ड (ऑटो-अपडेट) |
| `script_generator.py` | फ्री 40-सेकंड हिंदी स्क्रिप्ट, टाइटल और डिस्क्रिप्शन बनाता है |
| `voice_generator.py` | `edge-tts` (`hi-IN-MadhurNeural`) से हिंदी आवाज़ बनाता है |
| `video_maker.py` | 1280×720 फोटो + बड़ा हिंदी टाइटल + हल्का zoom वीडियो बनाता है |
| `youtube_uploader.py` | YouTube Data API v3 से वीडियो अपलोड करता है |
| `generate_token.py` | एक बार `YOUTUBE_TOKEN` बनाने की हेल्पिंग स्क्रिप्ट |
| `main.py` | पूरी प्रोसेस को क्रम से चलाता है |
| `.github/workflows/daily_video.yml` | रोज़ सुबह 9:00 AM IST का ऑटोमैटिक GitHub Actions वर्कफ़्लो |

---

## आम समस्याएं और समाधान

- **`YOUTUBE_CLIENT_SECRET` या `YOUTUBE_TOKEN` missing error:** Secrets का नाम बिल्कुल हूबहू `YOUTUBE_CLIENT_SECRET` और `YOUTUBE_TOKEN` होना चाहिए और वैल्यू पूरा valid JSON होना चाहिए।
- **Token expired / `invalid_grant` error:** अगर OAuth consent screen **Testing** मोड में था तो 7 दिन बाद token expire हो सकता है। **Publish App** करें और `generate_token.py` दोबारा चलाकर `YOUTUBE_TOKEN` अपडेट करें।
- **Daily YouTube upload quota:** फ्री YouTube Data API v3 में रोज़ **10,000 units** मिलते हैं और 1 वीडियो अपलोड लगभग **1,600 units** लेता है — यानी रोज़ 1 वीडियो बिल्कुल फ्री है!
- **GitHub Actions scheduled run थोड़ी देर से चले:** GitHub पर cron जॉब्स कभी-कभी कुछ मिनट देरी से शुरू होते हैं, यह सामान्य बात है।
