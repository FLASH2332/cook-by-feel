# Andaaz: top 50 ideas

The 50 best picks from `docs/IDEAS.md` (283 ideas). Ranks 1–25 are the catalogue's own top 25; ranks 26–50 are the next best by score, with items that mostly exist already (voice timers, confidence badges, citations, duplicates of ranks 1–25) left out.

**Score** = impact × wow ÷ effort weight (S = 1, M = 2, L = 3, XL = 5); impact and wow are 1–5. Effort and impact figures are the catalogue's own estimates, made mostly from general knowledge: prices and third-party policies need checking before you commit.

## How to use this list for the hackathon (deadline midnight IST, Sunday Dec 20)
`docs/WINNERS_GAP.md` says the biggest risk is breadth, not a shortage of features: deploy first, then show one strong loop. So from this list, only the **Wave A** items below are worth doing before the deadline; the rest is the roadmap.


## The list

| # | ID | Idea | What it does | Effort | Impact | Wow | Score | Builds on | Needs / risk | Why |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | CK-08 | **Mistake rescue** | "Too salty, fix it" gives checked rescue steps | S | 5 | 5 | 25.0 | sous-chef | Bedrock + knowledge; risk: Reasoned advice; disclose | Small prompt plus rules; instantly useful and easy to demo |
| 2 | OU-04 | **Recipe card image for WhatsApp** | One-tap 1080x1350 image card with photo, ingredients, QR | S | 4 | 5 | 20.0 | export | Lambda Satori/Sharp image render; risk: none | One Lambda; shared everywhere, no approvals needed |
| 3 | OU-23 | **QR code on printed cards** | Each printed card has a QR code that opens the live cook-along and Paati's clip | S | 4 | 5 | 20.0 | print, cook-along | qrcode lib; risk: none | Ties print to Paati's video; tiny effort |
| 4 | IN-06 | **Voice-only recipe dictation** | Paati talks with no camera; audio is transcribed and structured | S | 5 | 4 | 20.0 | speech channel, question flow | Transcribe (ta-IN, hi-IN, en-IN) + Bedrock; risk: Code-mixed speech lowers accuracy | Reuses the speech channel; helps elders without a camera |
| 5 | CK-04 | **Doneness photo check** | "Is it done?" photo compared with Paati's reference frame | M | 5 | 5 | 12.5 | frames, step pictures | Bedrock vision; risk: Never safety critical; confidence | The strongest "AI that watches" demo; must show honest confidence |
| 6 | CK-18 | **AI Paati answers from her evidence** | Agent answers using only her transcript, flags "she never said" | M | 5 | 5 | 12.5 | evidence-linked, follower chat | Bedrock KB + S3 Vectors; risk: Hallucination; Guardrails grounding checks | The core promise: answers grounded only in her evidence |
| 7 | CK-17 | **Async "ask Paati" voice notes** | Questions are sent to Paati who replies by voice note, mapped to a step | M | 5 | 5 | 12.5 | Ask-Paati | SNS + S3 + Transcribe; risk: Paati must reply | Closes the loop with the real cook |
| 8 | OU-01 | **Family cookbook PDF** | Auto-laid-out book with photos, stories, Tamil/English bilingual pages | M | 5 | 5 | 12.5 | export, step pictures | Lambda + WeasyPrint/Puppeteer, S3; risk: Print layout polish | An emotional, visible deliverable; reuses the step frames |
| 9 | OU-08 | **Paati's own voice preserved** | Use Paati's real clips for key steps inside the audio recipe | M | 5 | 5 | 12.5 | evidence-linked steps | Transcribe timestamps + ffmpeg; risk: Consent record | Her real recorded voice, no cloning risk |
| 10 | FA-02 | **Story behind the dish** | Paati tells the story; captured as audio-text memory | M | 5 | 5 | 12.5 | speech channel | Transcribe + Bedrock; risk: none | One question prompt turns recipes into legacy |
| 11 | IN-01 | **Handwritten recipe card OCR** | Photo of Paati's handwritten card (Tamil/Hindi/English) becomes a draft recipe, linked to the video later | M | 5 | 5 | 12.5 | video pipeline, normaliser | Textract (print only) or Bedrock vision (handwriting, Indic scripts); risk: Handwriting accuracy on Tamil; mark as low confidence | Families have handwritten cards; vision models read Indic scripts better than Textract |
| 12 | UN-05 | **Jain mode** | No onion, garlic, root vegetables; automatic swaps like asafoetida | S | 4 | 4 | 16.0 | swaps, allergen checks | Rules table + Bedrock; risk: Regional definitions of Jain vary | A common filter in India; mostly rules and swaps |
| 13 | UN-06 | **Sattvic / vrat fasting mode** | Navratri, Ekadashi, Karthigai fasting rules (sendha namak, no grains) | M | 4 | 5 | 10.0 | festival picker | Rule tables per fast; risk: Rules differ by community; show source | Very Indian; high wow with the festival bundle |
| 14 | PL-03 | **Festival menu wizard (Pongal, Diwali, Onam, Eid, Navratri...)** | Pick a festival, guests, diet; get a balanced thali with timeline | M | 4 | 5 | 10.0 | festival picker | Bedrock + rules; risk: Regional variance | Reuses the planner and timeline |
| 15 | UN-19 | **Batter fermentation predictor** | Predict when idli/dosa batter is ready from room temp and start time | S | 3 | 5 | 15.0 | timeline, reminders | OpenWeather + a simple model; risk: Estimate only | Weather-aware batter fermentation; delightful for idli and dosa |
| 16 | UN-01 | **Nutrition per serving** | Calories, protein, carbs, fat, fibre per serving from a food composition table | M | 5 | 4 | 10.0 | normaliser, metric g/ml | IFCT 2017 (NIN) table in DynamoDB, USDA FoodData Central API; risk: Estimates only; label as such | Users expect it; needs dataset preparation (IFCT) |
| 17 | UN-03 | **Diabetic-friendly variant** | One tap generates a lower-GL version with explained swaps | M | 4 | 5 | 10.0 | variants, UN-02 | Bedrock + guardrails; risk: Not medical advice | High value; needs a strong disclaimer |
| 18 | UN-11 | **Regional ingredient name map (20+ languages)** | Same ingredient in Tamil, Hindi, Telugu, Kannada, Malayalam, Bengali, Marathi, Gujarati, Punjabi etc. | M | 5 | 4 | 10.0 | normaliser | Static table + Bedrock + Translate; risk: Quality of names; community corrections | Removes confusion between families' ingredient names |
| 19 | PL-12 | **Quick-commerce cart handoff** | Deep links to Blinkit/Zepto/Instamart/BigBasket searches | S | 4 | 4 | 16.0 | grocery search links | URL schemes; risk: No public ordering API for most | Cheap; the honest alternative to ordering APIs |
| 20 | PL-07 | **Leftover transformer** | "Leftover rice" yields a menu of kids-friendly reuse | S | 4 | 4 | 16.0 | pantry | Bedrock + pantry; risk: none | Reuses pantry and recipe matching |
| 21 | CK-37 | **Taste and adjust loop** | User tastes at the end of step; agent asks and adjusts salt/acid | S | 4 | 4 | 16.0 | sous-chef | Bedrock; risk: none | A conversational loop that feels intelligent |
| 22 | PF-18 | **MCP server for the UI** | Expose app actions as an MCP so any assistant can drive it | M | 4 | 5 | 10.0 | sous-chef tools | MCP server via AgentCore Gateway; risk: Auth | Exposes app actions as tools so other assistants can drive Andaaz; extends the sous-chef tool registry |
| 23 | PF-03 | **Offline-first PWA** | Cook-along works with no internet (saved recipe, timers, cached audio) | M | 5 | 4 | 10.0 | cook-along | Service worker + IndexedDB; risk: Cache size | Kitchens have bad connectivity; a real reliability gain |
| 24 | TR-11 | **Verified-by-Paati badge** | Paati confirms the final recipe by voice | S | 4 | 5 | 20.0 | FA-28 | S3; risk: none | A cheap trust signal on top of a voice reply |
| 25 | PF-09 | **Privacy consent manager** | Per-use consent for face/voice, revoke and delete | M | 5 | 3 | 7.5 | consent | DynamoDB + S3 lifecycle; risk: DPDP Act 2023 compliance | Required for faces and voices; DPDP-aligned |
| 26 | WF-02 | **Split-screen proof view** | Recipe on left, proof video clip on right with highlighted quote | S | 4 | 5 | 20.0 | TR-02 | UI; risk: none | Recipe on one side, Paati's proof clip with the quote highlighted on the other: the best single demo shot; most pieces exist |
| 27 | CK-09 | **Technique explainer clips** | Short clip from Paati's video or a library of techniques for each term | S | 4 | 4 | 16.0 | evidence clips | Clip from video; risk: none | Technique clips reuse the evidence clips we already cut |
| 28 | CK-12 | **Substitute during cooking** | "I'm out of curd" returns a rescue now | S | 4 | 4 | 16.0 | swaps | Bedrock; risk: none | 'I'm out of curd' while cooking: one more tool for the sous-chef, builds on swaps |
| 29 | OU-12 | **Large-print elder mode** | Big type, high contrast, one step per screen | S | 4 | 3 | 12.0 | cook-along | CSS + settings; risk: none | Elders are the target cooks; big type and one step per screen is mostly CSS |
| 30 | PL-10 | **Shopping list by store aisle** | Group items by aisle/section (kirana-style: grains, spices, veg) | S | 4 | 3 | 12.0 | shopping list | static taxonomy; risk: none | Kirana-style aisle grouping makes the shopping list feel local; a static table |
| 31 | OU-30 | **Recipe translated into other Indian languages** | Full recipe translation with cooking terms preserved | S | 4 | 3 | 12.0 | languages | Translate custom terminology + Bedrock; risk: Quality | Cooking terms preserved across Indian languages; spreads a recipe to the whole family |
| 32 | PF-19 | **Bedrock Guardrails** | Contextual grounding, PII filtering, denied topics | S | 4 | 3 | 12.0 | rule-based guardrail | Guardrails; risk: Latency | A real 'Built on AWS' safety story; needs Bedrock access, which this account lacks today |
| 33 | TR-15 | **Honest uncertainty copy** | "I am not sure" when speech was unclear | S | 4 | 3 | 12.0 | confidence | UX; risk: none | 'I'm not sure' copy when speech was unclear: honesty is a winner pattern and costs almost nothing |
| 34 | UN-13 | **Regional measure converter** | Katori/tola/seer/pau/paav/kg per region to grams, with disclosed assumptions | S | 4 | 3 | 12.0 | family measures | Table + family measures; risk: Regional variance | Tola, seer, katori to grams with the assumptions shown; extends family measures |
| 35 | CK-01 | **Wake word hands-free ("Hey Paati")** | On-device wake word so no tap is needed | M | 4 | 5 | 10.0 | sous-chef agent | Picovoice Porcupine (web) or browser SpeechRecognition; risk: Always-on mic privacy; noise in kitchen | 'Hey Paati' makes the sous-chef truly hands-free; needs an on-device wake-word model and a privacy note |
| 36 | FA-28 | **Co-author with Paati via voice replies** | She replies by voice to correct the draft | M | 4 | 5 | 10.0 | CK-17 | WhatsApp; risk: none | Paati corrects the draft by voice: she co-authors her own recipe |
| 37 | FA-03 | **Photo and voice memories** | Attach old photos and voice notes to recipes | M | 4 | 5 | 10.0 | FA-02 | S3; risk: Consent | Old photos and voice notes turn a recipe into a family memory |
| 38 | FA-18 | **Memorial recipes** | A page to honour someone with recipes, stories, photos | S | 3 | 4 | 12.0 | FA-07 | S3; risk: Sensitive | A page that honours someone through their recipes; powerful but sensitive: opt-in only |
| 39 | OU-07 | **Audio recipe (podcast style)** | Polly or cloned voice reads the recipe like a radio show | S | 3 | 4 | 12.0 | Polly read-aloud | Polly neural, S3, RSS; risk: Voice clone consent | A podcast-style audio recipe; reuses Polly read-aloud |
| 40 | IN-14 | **Screenshot import** | Paste a screenshot of a recipe post or chat message | S | 4 | 3 | 12.0 | IN-01 pipeline | Bedrock vision; risk: none | A screenshot of a recipe post or chat becomes a draft; reuses the card-OCR pipeline |
| 41 | IN-04 | **Share-sheet target (PWA)** | Share a video/link/photo from phone to Andaaz via Web Share Target | S | 4 | 3 | 12.0 | upload flow | PWA manifest share_target; risk: iOS Safari does not support share_target; Android only | Share a video straight from the phone into Andaaz (Android only; iOS Safari doesn't support it) |
| 42 | OU-29 | **Calendar subscription feed** | Webcal subscription URL of the family meal plan | S | 3 | 3 | 9.0 | .ics | Lambda ICS; risk: Token in URL | A webcal feed of the family meal plan: real calendar sync with no login or OAuth, answering the calendar-login question |
| 43 | CK-30 | **Safety timers for food** | Rice-left-out reminders, reheating temp prompts | S | 3 | 3 | 9.0 | UN-35 | rules; risk: none | Food-safety reminders (rice left out, reheating) built on the safety rules we already have |
| 44 | CK-39 | **Cooking log and diary** | Auto-log each cook with date, notes, photos | S | 3 | 3 | 9.0 | feedback | DynamoDB; risk: none | An automatic cooking diary; feeds the feedback-and-adjustments loop |
| 45 | UN-04 | **Low-sodium lens** | Salt per serving, reduce-salt swap and "salt by eye" check | S | 3 | 3 | 9.0 | UN-01 | IFCT sodium values; risk: Salt added by eye is uncertain | Salt per serving and a reduce-salt swap; builds on nutrition (UN-01) |
| 46 | UN-07 | **Vegan/dairy-free swap mode** | Ghee/curd/paneer swaps with texture notes | S | 3 | 3 | 9.0 | swaps | Bedrock + swap table; risk: Taste changes | Ghee, curd and paneer swaps with texture notes; builds on the swap table |
| 47 | FA-12 | **Attribution and credit lines** | Every recipe credits cook, translator, editor | S | 3 | 3 | 9.0 | provenance | DynamoDB; risk: none | Credit lines for cook, translator and editor; builds on provenance, tiny effort |
| 48 | PF-25 | **Transcribe custom language models** | Custom vocabulary for dishes | S | 3 | 3 | 9.0 | CK-32 | Transcribe; risk: none | Transcribe custom vocabulary for 'konjam', 'vellam', 'katori' improves the core accuracy cheaply |
| 49 | TR-04 | **AI disclosure labels** | Label every generated picture, translation, swap | S | 3 | 3 | 9.0 | provenance | UI; risk: none | Label every generated picture, translation and swap as AI: cheap and honest |
| 50 | CK-03 | **Speech-to-speech sous chef** | Realtime voice conversation with Nova Sonic | L | 5 | 5 | 8.3 | sous-chef | Bedrock Nova Sonic bidirectional streaming; risk: Region availability; Tamil support unclear | Real-time speech-to-speech sous-chef (Nova Sonic): the biggest wow; Tamil support and region availability unclear |

## Build order

**Wave A: before the deadline (small, cheap, strengthen the demo and the honesty story) — built on branch `exp_wave-A` (all ten)**

CK-08 Mistake rescue, OU-04 Recipe card image for WhatsApp, OU-23 QR code on printed cards, WF-02 Split-screen proof view, TR-15 Honest uncertainty copy, TR-04 AI disclosure labels, PF-25 Transcribe custom language models, FA-12 Attribution and credit lines, OU-12 Large-print elder mode, TR-11 Verified-by-Paati badge

**Wave B: next (the family and health bundles; mostly S/M effort)**

IN-06 Voice-only recipe dictation, CK-17 Async "ask Paati" voice notes, OU-01 Family cookbook PDF, OU-08 Paati's own voice preserved, FA-02 Story behind the dish, FA-03 Photo and voice memories, FA-28 Co-author with Paati via voice replies, IN-01 Handwritten recipe card OCR, IN-14 Screenshot import, UN-05 Jain mode, UN-06 Sattvic / vrat fasting mode, UN-01 Nutrition per serving, UN-03 Diabetic-friendly variant, UN-04 Low-sodium lens, UN-07 Vegan/dairy-free swap mode, UN-11 Regional ingredient name map (20+ languages), UN-13 Regional measure converter, PL-03 Festival menu wizard (Pongal, Diwali, Onam, Eid, Navratri...), PL-10 Shopping list by store aisle, PL-12 Quick-commerce cart handoff, PL-07 Leftover transformer, OU-29 Calendar subscription feed, CK-12 Substitute during cooking, CK-09 Technique explainer clips, CK-30 Safety timers for food, CK-39 Cooking log and diary, OU-07 Audio recipe (podcast style), OU-30 Recipe translated into other Indian languages, PF-09 Privacy consent manager

**Wave C: bigger bets (need research, approvals, extra services or real-model testing)**

CK-04 Doneness photo check, CK-18 AI Paati answers from her evidence, CK-37 Taste and adjust loop, UN-19 Batter fermentation predictor, PF-18 MCP server for the UI, PF-03 Offline-first PWA, CK-01 Wake word hands-free ("Hey Paati"), CK-03 Speech-to-speech sous chef, PF-19 Bedrock Guardrails, FA-18 Memorial recipes, IN-04 Share-sheet target (PWA)


## Notes on a few picks
- **CK-04 "Is it done?" photo check** compares the cook's photo with the frame Paati's video shows at that step. It must say how sure it is and fall back to her cue text; never present a guess as fact.
- **CK-03 speech-to-speech** and **PF-19 Guardrails** depend on Bedrock, which has a quota of 0 on this account today; check again before planning around them.
- **IN-06 voice dictation / CK-17 voice-note questions / FA-28** all reuse Transcribe and the Ask-Paati pipeline; build IN-06 first and the others share most of it.
- **OU-29 calendar feed** is the no-login answer to calendar sync: the user subscribes to a private URL, so no OAuth is stored. Treat the URL as a secret.
- **FA-18 memorial recipes** and **FA-03 memories** involve real people's photos and voices: they need the consent and delete-everything flow (PF-09) first.
- **PF-18** is the MCP server idea: the sous-chef's tool registry (see `docs/ARCHITECTURE.md` flow 14) is already shaped for it.
- Left out on purpose: WhatsApp intake (IN-07, WF-06) until Meta's approval and the policy on AI assistants are clear; quick-commerce ordering (no public APIs; PL-12 deep links only).
