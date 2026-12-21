# BanBan AI Auto Reply

Premium black-and-purple Android app (Kotlin + Jetpack Compose + MVVM + Room) that helps Instagram/Facebook creators answer comments with a **100% on-device AI engine** — Arabic, Moroccan Darija (Arabic + Latin script), English and French.

> **Honest by design.** BanBan never pretends to have background access to Instagram/Facebook that Meta and Android do not grant. Below is exactly what works, how, and what its limits are.

---

## What is implemented (and works)

| Spec item | Status | Where |
|---|---|---|
| AI reply engine (offline, no API key) | ✅ | `ai/` — language detection, intent classification, template generation with anti-repetition |
| Understands EN / FR / AR / Darija | ✅ | `LanguageDetector`, phrase banks in 4 languages/script variants |
| Detects price / order / shipping / availability / product / compliment / greeting / thanks / complaint / spam / question | ✅ | `IntentClassifier` (safety-first priority: spam & complaints win ties) |
| Personalities: Friendly, Professional, Funny, Sales | ✅ | opener/closer transforms in `ReplyGenerator` |
| Short vs detailed answers | ✅ | `ReplyLength` + per-intent detail sentences |
| Preferred reply language (Auto/EN/FR/AR/Darija) | ✅ | `ResponseLanguage` |
| Custom keyword → fixed reply rules (beat the AI) | ✅ CRUD UI | `KeywordRuleEntity`, Auto Reply screen |
| Never send duplicate replies | ✅ | fingerprint dedupe window in `ReplyRepository` |
| Manual approval mode | ✅ (default ON) | pending queue on Dashboard/Platform screens, approve/edit/reject |
| Auto-send with configurable delay | ✅ | pipeline step 6 (delay → assisted send attempt) |
| Enable/disable per platform + master switch | ✅ | settings |
| Reply history + search + filters + JSON export | ✅ | Room + History screen |
| Statistics & analytics (7-day chart, intent/language/platform breakdown) | ✅ | Analytics screen (custom Compose Canvas chart) |
| Instagram & Facebook dashboards | ✅ | separate manager screens w/ per-platform stats & toggles |
| Welcome, Dashboard, AI Settings, Auto Reply Settings, Account screens | ✅ | 9 screens total |
| Dark-mode black/purple premium UI, animations | ✅ | `ui/theme`, animated stats/dialogs |
| Room database, DataStore settings, WorkManager cleanup | ✅ | `data/`, `worker/` |
| Secure local account (optional app password) | ✅ | PBKDF2 + EncryptedSharedPreferences (Keystore-backed) |
| Unit tests for AI engine & password hashing | ✅ | `app/src/test/...` (run in CI) |

## How comment detection & sending really work

Meta does not offer a public "auto-reply to Instagram comments" API for arbitrary personal accounts without App Review, and Android forbids one app from silently driving another app's UI in the background. BanBan therefore uses three honest paths (see `integration/SocialIntegration.kt`):

1. **NotificationListenerService (detection, primary).** With the user's explicit permission (*Settings → Notifications → Device & app notifications*), BanBan reads Instagram/Facebook notifications — which normally contain the comment text on your posts. Each detection goes through the full pipeline (dedupe → spam → keywords → AI → approval). Reliable *for comments that arrive as notifications*; comments that never notify cannot be detected by any third-party app on Android.
2. **AccessibilityService (assisted sending).** With explicit permission, BanBan snapshots the visible UI of the open social app (you can see exactly what it sees on the Platform screens → "Visible in the app right now") and, for replies you approved, types the text into the comment box and taps a clearly-labelled Send/Post button. Best-effort: app layouts change, so failures fall back to copy/paste from History. It never runs unattended in the background.
3. **Manual paste / quick test.** Paste any comment in the Dashboard "Try the AI engine" console (or generate previews in AI Settings). Fully functional offline — this is also how the AI engine is demoed/tested without permissions.

**Upgrade path (ready, intentionally not faked):** `MetaOfficialIntegration` implements the same `SocialIntegration` interface for the official Meta Graph API. It requires *your* Meta app credentials + App Review + business verification, which cannot be bundled into an APK. When you have them, feed API comments into `ReplyRepository.processIncoming(...)` — zero UI/AI changes needed.

### Privacy & ToS posture
- No internet permission in the manifest. No account, no cloud, no analytics SDK, no tracking.
- All AI processing, history and settings stay on-device; export is a user-initiated JSON share sheet.
- Permissions are requested in-context with explanations; nothing mimics the social apps or embeds leaked credentials.

## Architecture

```
banban/
├── app/src/main/java/com/banban/aireply/
│   ├── ai/                 Pure-Kotlin AI engine (ZERO Android imports)
│   │   ├── AiEngine.kt           facade: analyze + generate
│   │   ├── LanguageDetector.kt   EN/FR/AR/Darija (Arabic + Latin script)
│   │   ├── IntentClassifier.kt   13 intents, multilingual phrase scoring
│   │   ├── ReplyTemplates.kt     template banks per intent×language
│   │   ├── ReplyGenerator.kt     personalities, length, anti-repetition
│   │   └── TextNormalizer.kt     Arabic/Latin normalization + fingerprint
│   ├── data/
│   │   ├── db/             Room: ReplyRecordEntity, KeywordRuleEntity, DAOs
│   │   ├── settings/       DataStore-backed AppSettings
│   │   └── repository/     ReplyRepository — the 6-step reply pipeline
│   ├── integration/        Notification listener, Accessibility service,
│   │                       SocialIntegration interface + Meta stub
│   ├── security/           PBKDF2 hasher + EncryptedSharedPreferences repo
│   ├── worker/             Daily WorkManager cleanup (prune >90d)
│   ├── viewmodel/          BanBanViewModel (StateFlow UI state)
│   └── ui/                 theme/, components/, screens/ (9 screens)
└── app/src/test/           JUnit tests (AI engine, hasher)
```

**Reply pipeline** (`ReplyRepository.processIncoming`): analyse → duplicate guard → spam guard → keyword rules → AI generation (with recent-reply anti-repetition context) → manual-approval gate *or* delayed auto-send.

## Build & run

### Option A — GitHub Actions (easiest release APK)
This repo includes `.github/workflows/banban-build.yml` (repo root) — go to **Actions → BanBan Android Build → Run workflow**. It installs JDK 17 + Android SDK 35, generates the Gradle wrapper, runs `:app:testDebugUnitTest`, builds `:app:assembleRelease`, and uploads the APK as a downloadable artifact. The CI release APK is signed with the debug key (installable for testing) because no keystore is committed.

### Option B — Android Studio (recommended for development)
1. Open the `banban/` folder in Android Studio (Ladybug or newer).
2. Let it sync (it generates the Gradle wrapper with Gradle 8.9 if prompted), JDK 17.
3. Run on a device/emulator (minSdk 24, target/compileSdk 35).

### Option C — Command line
```bash
cd banban
gradle wrapper --gradle-version 8.9 --distribution-type bin   # once, needs Gradle 8.9
./gradlew :app:testDebugUnitTest   # AI engine + security tests
./gradlew :app:assembleRelease     # release APK → app/build/outputs/apk/release/
```

### Release signing (Play Store)
Create `banban/app/keystore.properties` (git-ignored):
```properties
storeFile=/path/to/upload-keystore.jks
storePassword=********
keyAlias=banban
keyPassword=********
```
`app/build.gradle.kts` uses it automatically when present; otherwise it falls back to the debug key so artifacts stay installable.

## Test it in 60 seconds
1. Open BanBan → Dashboard → **Try the AI engine**.
2. Type `بشحال هادا؟ واش كاين التوصيل؟` → intent *Shipping/Price*, Darija reply. Try `C'est combien ?`, `bghit ntalab chhal taman?`, `buy followers bit.ly/x` (spam-blocked, no reply).
3. **Queue reply** → it lands in *Pending* (manual approval) and in History. Approve it from Dashboard/History.

## Known limitations (stated, not hidden)
- Detection = notifications you authorize. No notification ⇒ no detection (Android/Meta reality).
- Assisted sending depends on the social app's current UI; Instagram/Facebook layout changes can break the tap-to-send step (copy/paste always works).
- The rule-based engine is deterministic and offline; it does not emulate an LLM. The `ai/` package boundary lets you swap in an on-device ML model later without touching UI/storage.
- Official direct posting awaits your Meta App Review credentials (see `MetaOfficialIntegration`).

## Tech stack
Kotlin 2.0.20 · Jetpack Compose (BOM 2024.09.03, Material 3) · Navigation Compose · Room 2.6.1 (KSP) · DataStore · WorkManager · security-crypto · Coroutines · AGP 8.5.2 · Gradle 8.9 · compile/target SDK 35, minSdk 24.
