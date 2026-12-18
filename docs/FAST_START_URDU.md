# LK EA BOT — Sabse Asaan Setup (Fast Start)

Yeh sirf aap (owner) ke liye hai, ek dafa. Member ko kuch nahi karna —
woh app mein bas id/pass daal kar Start dabata hai.

Kul 5 cheezein. Har ek free/sasta. Laptop sirf pehli upload ke liye
(kisi ka bhi chalega), baqi sab phone se.

---

### 1) GitHub (code ka ghar) — 3 minute
- github.com par account banayein
- Naya **private repo** banayein: naam `lk-ea-bot`
- Is zip ke saare files us repo mein **Upload files** se daal dein

### 2) Firebase (login + database) — 5 minute
- console.firebase.google.com → **Add project** → `LK EA BOT`
- **Authentication → Email/Password → Enable**
- **Firestore Database → Create → Production mode**
- **Settings → Android app add** → package: `com.lkeabot.lk_ea_bot`
  → `google-services.json` download karein
- `firestore.rules` file ka text Firebase → Firestore → **Rules** mein paste → Publish

### 3) APK banayein — khud banta hai
- GitHub repo → **Settings → Secrets → Actions → New secret**
  - Name: `GOOGLE_SERVICES_JSON`, Value: us file ka base64
- GitHub → **Actions → Build Android APK → Run workflow**
- 10 min baad APK download → Android phone par install

### 4) Owner ban jayein — 2 minute
- App kholein → apna email se **sign up**
- Firebase → Authentication → Users → apna **UID** copy
- Woh UID yahan daalein: `lib/config.dart` → `ownerUid`,
  aur `firestore.rules` → `OWNER_UID`
- GitHub par APK dubara banayein → ab login par seedha **Admin panel** khulega

### 5) Robot engine chaloo karein (MetaApi + host) — 10 minute
- metaapi.cloud par account → **Token** copy
- render.com → **New → Blueprint** → apna repo chunein (file `server/render.yaml`
  khud sab set kar degi)
- Sirf yeh secrets bharein (baqi khud set hain):
  - `METAAPI_TOKEN` = MetaApi token
  - `FIREBASE_CREDENTIALS` = Firebase service-account JSON ka text
  - `FIREBASE_PROJECT_ID` = aapka project id
  - `OWNER_UID` = aapka UID (taake aap par deposit limit na ho)
  - `ENCRYPTION_KEY` = yeh command se banayein:
    `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`
- Deploy ke baad jo URL mile woh `lib/config.dart` → `apiBaseUrl` mein daal
  dein → APK aakhri baar dubara banayein

---

**Bas. Ho gaya.** Ab member app install kare, broker id/pass daale, mode
(Scalping/Sniper) aur risk % chune, Start dabaye — robot 24/7 chalne lagega.

Member ke liye minimum $100. Aap par koi limit nahi.
Demo account par pehle 2–4 hafte test zaroor karein.
