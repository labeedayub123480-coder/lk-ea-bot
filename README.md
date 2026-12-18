# LK EA BOT

All-in-one Android trading app: one app with a member side (24/7 robot,
AI scanner, signals, Monthly/Quarterly membership) and a hidden **owner
admin panel** (members, activations, broadcasts) — gated by the owner's UID.

## What's inside

```
lib/                 Flutter app (member + owner in ONE app)
  main.dart          auth gate -> member shell or owner shell
  config.dart        owner UID, backend URL, plans, branding
  models/            user, bot state, signal
  services/          auth, firestore, bot bridge client
  screens/
    auth/            login, signup
    member/          dashboard, robot control (scalping/sniper), scanner,
                     signals, subscription, account
    owner/           admin overview, members, broadcast signals
server/              Python FastAPI bridge that runs the robot 24/7
  main.py            API the app calls
  trade_engine.py    MetaApi executor + risk engine (one worker per account)
  strategy.py        your own strategy (risk-based lots, SL/TP, no martingale)
  ai_scanner.py      AI chart screenshot -> BUY/SELL + levels
  store.py           Firestore + password encryption helpers
firestore.rules      Firestore security (members can't self-upgrade)
.github/workflows/   builds the APK in the cloud (no laptop needed)
docs/SETUP_URDU.md   step-by-step setup in Urdu
```

## How it runs (why a server is needed)

An Android phone cannot run an MT5 Expert Advisor 24/7. So the robot runs
on a small cloud service (`server/`) through **MetaApi**, which connects to
the member's broker. The phone only sends commands (start / stop / settings)
and shows live balance, equity and P/L. If the phone is off, trading
continues on the server.

## Safety model

- Risk-based position sizing; **every trade has SL + TP**; min reward:risk.
- No martingale, grid, or averaging; one position per symbol.
- Daily loss lock (default 10%) and max trades/day — enforced on the server.
- Broker password goes to the server over HTTPS only; never stored on the
  phone; optionally encrypted at rest with a Fernet key.
- Members cannot change their own plan/expiry (Firestore rules + server).

## Setup

Fastest path (Urdu, owner one-time): **docs/FAST_START_URDU.md**.
Full details: **docs/SETUP_URDU.md**. Short version:
1. Push to a GitHub repo.
2. Create Firebase (Auth + Firestore), paste config into `firebase_options.dart`.
3. Publish `firestore.rules`.
4. Run the GitHub Action to get the APK.
5. Sign up once, put your UID in `config.dart` + `firestore.rules`.
6. Deploy `server/` on Render/Railway with MetaApi + Firebase creds, set
   `apiBaseUrl`.

> Educational use. Not financial advice. Test on a demo account first.
