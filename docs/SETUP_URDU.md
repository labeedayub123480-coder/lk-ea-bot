# LK EA BOT — Setup Guide (Urdu / Roman Urdu)

Yeh app ek hi hai. Owner (aap) login karein to **Admin panel** khulega.
Member login kare to **dashboard + robot + membership** milega.

Aapko laptop ki zaroorat nahi. APK cloud (GitHub) par banegi. Test karne
ke liye ek **Android phone** chahiye (APK iPhone par nahi chalti).

---

## Kya kya chahiye (free accounts)

1. **GitHub account** — code rakhne aur APK banane ke liye (free)
2. **Firebase account** — login + database + notifications (free tier kaafi hai)
3. **MetaApi account** — robot ko 24/7 chalane ke liye (https://metaapi.cloud,
   free trial, phir chhota monthly plan). *Yeh woh service hai jo member ke
   MT4/MT5 account ko server par trade karati hai.*
4. **Backend host** — Render.com ya Railway.app (free/sasta), jahan `server/`
   wala hissa chalega

---

## Step 1 — Code GitHub par daalein

1. GitHub par naya **private repository** banayein, naam: `lk-ea-bot`
2. Yeh poora folder us repo mein upload kar dein (website par "Add file →
   Upload files" se bhi ho sakta hai)

## Step 2 — Firebase project banayein

1. https://console.firebase.google.com par jayein → **Add project** →
   naam `LK EA BOT`
2. Left menu → **Build → Authentication → Get started → Email/Password → Enable**
3. **Build → Firestore Database → Create database → Production mode**
4. **Project settings (gear) → General → Your apps → Android app add karein**
   - Package name: `com.lkeabot.lk_ea_bot`
   - `google-services.json` download ho jayegi — ise sambhaal kar rakhein

## Step 3 — App ko Firebase se jodein

Do tareeqe:
- **Asaan:** `lib/firebase_options.dart` kholein aur `android` wale values
  (apiKey, appId, messagingSenderId, projectId) Firebase project settings se
  copy karke paste kar dein.
- **Ya** apne computer par: `dart pub global activate flutterfire_cli` phir
  `flutterfire configure` (yeh file khud bana deta hai).

## Step 4 — Firestore security rules lagayein

1. Firebase → **Firestore → Rules** tab
2. `firestore.rules` file ka poora text paste kar dein
3. Us mein `OWNER_UID` ko abhi chhor dein — Step 6 mein bharenge
4. **Publish**

## Step 5 — GitHub se APK banayein

1. `google-services.json` ko base64 mein badlein aur GitHub repo mein
   **Settings → Secrets and variables → Actions → New secret** mein daalein:
   - Name: `GOOGLE_SERVICES_JSON`
   - Value: file ka base64 text
   - (base64 banane ke liye: phone/online tool, ya `base64 google-services.json`)
2. GitHub repo → **Actions** tab → **Build Android APK** → **Run workflow**
3. 5–10 minute baad run khatam ho to usay kholein → neeche **Artifacts** se
   `LK-EA-BOT-apk` download karein → Android phone par install karein

## Step 6 — Owner (aap) ka account banayein

1. App kholein → **Create Account** → apna email/password se sign up karein
2. Firebase → **Authentication → Users** mein apna account dikhega, uska
   **User UID** copy karein
3. Yeh UID do jagah paste karein:
   - `lib/config.dart` → `ownerUid`
   - `firestore.rules` → `OWNER_UID` (phir dubara Publish)
4. GitHub par APK dubara banayein (Step 5). Ab jab aap us account se login
   karenge to seedha **Admin panel** khulega.

## Step 7 — Backend (robot bridge) chalayein

1. **MetaApi** par account banayein → **Token** copy karein
2. **Render.com** par → New → **Web Service** → apna GitHub repo chunein →
   Root directory: `server`
3. Build command: `pip install -r requirements.txt`
   Start command: `uvicorn main:app --host 0.0.0.0 --port $PORT`
4. **Environment variables** set karein:
   - `METAAPI_TOKEN` = MetaApi ka token
   - `FIREBASE_CREDENTIALS` = Firebase service-account JSON ka poora text
     (Firebase → Project settings → Service accounts → Generate new private key)
   - `FIREBASE_PROJECT_ID` = aapka project id
   - `ENCRYPTION_KEY` = ek Fernet key (niche command se banayein)
   - `OWNER_UID` = aapka Firebase UID (taake aap par koi deposit limit na ho)
   - `MIN_DEPOSIT` = `100` (members ke liye minimum $100; aap par laagoo nahi)
   - `AI_API_KEY` = (optional) chart scanner ke liye Anthropic key
5. Deploy ke baad jo URL mile (jaise `https://lk-ea-bot.onrender.com`) usay
   `lib/config.dart` → `apiBaseUrl` mein daal dein, aur APK dubara banayein

Fernet key banane ke liye (ek dafa):
```
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

## Step 8 — Branding aur payment

`lib/config.dart` mein badlein:
- `appName`, `tagline`
- `supportTelegram`, `supportWhatsapp` (members yahin payment ke liye rabta karenge)
- plan prices (Monthly / Quarterly)

Logo: `android/app/src/main/res` ke icons badal kar, ya baad mein main icon
set kar deta hoon.

---

## Rozana chalana (aap ke liye)

- **Member membership chaloo karni ho:** Admin → **Members** → us member par
  Monthly/Quarterly dabayein. App khud expiry laga degi aur date ke baad
  robot us member ke liye band ho jayega.
- **Signal bhejna:** Admin → **Signals** → BUY/SELL, levels bharein → Send.
  Sab members ko notification jayegi.
- **Member block karna:** Members → **Block**.

## Zaroori baatein

- Member apna broker **id/password** app mein daalta hai; woh seedha server
  (MetaApi) ko jata hai, phone par save nahi hota. Phir bhi member ko bata
  dein ke woh **investor/read-trade password** use kare agar broker allow kare.
- Robot har trade par **% risk se lot** nikalta hai, **SL/TP** lagata hai, aur
  **10% daily loss** par us din ke liye ruk jata hai. Martingale/grid nahi hai.
- Shuru mein **demo account** par chala kar 2–4 hafte test karein.
- Yeh educational tool hai. Koi guaranteed profit ka dawa na karein.
