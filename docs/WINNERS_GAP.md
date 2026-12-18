# Winners vs Andaaz: gap analysis and plan to Dec 20

Written Dec 18, 2026. Deadline: midnight IST, Sunday Dec 20 (about 2 days).
Judging headings: Idea and impact, Built on AWS, Design and usability, The execution, The demo video.

**How reliable is this?** Read this first.
- Our playbook (`Andaaz: problem, solution and winner playbook`, Dec 16) is built from 14 placed projects of Bharat Builds First Commit and Environmental Hacks plus Agents for Humans. Its patterns are **inferred**; no judge comments were published. I could not re-verify those 14 projects (searches did not surface Tally, Shoulder or OneDecision).
- This session could not open aws.amazon.com, builder.aws.com, devpost.com or dev.to pages (network allow-list). Everything in section 1 marked "search" comes from **search-result summaries only**, not from reading the project pages. Placement claims are flagged where a source disagreed. Check the linked pages before quoting any of it in public.
- No winner is invented. Where I could only confirm a project exists, the table says so.

---

## 1. Winners studied

| # | Project | Event / placement | Pitch (as found) | Architecture (as found) | Why it won / what stood out | Basis and source |
|---|---|---|---|---|---|---|
| 1 | **KanpAi** (team "WhiteBox Sake Club") | AWS Summit Japan 2025 Generative AI Agent Hackathon, top prize (最優秀賞). 14 teams pitched 8 min; 6 went to a 7-min final. QuizKnock judged | An AI agent app built around social connection over drinks | AI agents; judge noted trying phone calls through Amazon Connect and building with AI help | AWS judge: focus on connection and a **concrete use case**. Another judge: felt like a real product, and had **feedback design that keeps people using it** | Search summary. [report](https://aws.amazon.com/jp/blogs/news/aiagent_hackathon_report), [case study](https://aws.amazon.com/jp/blogs/news/genai-case-study-whitebox) |
| 2 | **Summit Japan 3rd place** (team not identified) | Same event | (Playbook) praised for testing with real parents | Not found | Real-user testing | Playbook only; not re-verified |
| 3 | **EcoLafaek** | AWS AI Agent Global Hackathon (Devpost). Listed among overall top winners | Citizen reports waste in Timor-Leste; an autonomous agent reasons over the reports | Bedrock (Nova Pro), AgentCore Runtime (ARM64 containers via CodeBuild and ECR), S3; Lightsail API; Vercel dashboard | Real place, real community, an agent that acts. Not just a chatbot. Note it used **non-AWS hosting for parts** and still placed | Search; placement from search summary, one other query found no confirmation. [Devpost project](https://devpost.com/software/ecolafaek), [winners post](https://aws-agent-hackathon.devpost.com/updates/38140-congratulations-to-the-winners-of-the-aws-ai-agent-global-hackathon) |
| 4 | **Province** | Same event, overall top winner | Tax filing as a natural conversation | Multi-agent design | A painful form turned into a conversation | Search, same post |
| 5 | **AI-Driven Multi-Agent Triage System** | Same event, Best AgentCore Implementation | Triage with several agents | Bedrock AgentCore | Category prize for using the featured service well | Search, same post |
| 6 | **NeuroVoice** | AWS 10,000 AIdeas, Global Champion (picked by community vote) | Multimodal Parkinson's screening that tracks change over time | Not found | A serious human problem with a clear "why it matters"; won on votes, so **story and shareability** | Search. [winners](https://builder.aws.com/content/3D5gTWIjP2zvKncBZBCs849xRqn/aws-aideas-competition-meet-the-winners) |
| 7 | **AgriNexus AI** | AIdeas, Innovation Award (APJC) | AI agronomist for smallholder Indian farmers on WhatsApp | WhatsApp, photo pest diagnosis, voice in 4 dialects, Transcribe, RAG, Polly | **Meets users where they are** (WhatsApp, voice, dialects) | Search. [finalist post](https://builder.aws.com/content/3C8hBRTcsRuQrHzE3Pq243yhXTF/aideas-finalist-agrinexus-ai) |
| 8 | **Veloquity** | AIdeas, APJC Regional Champion (per a GitHub profile and Builder post) | Raw feedback to evidence-driven decisions | "Agentic evidence" platform | Evidence trail behind each decision | Search, lower confidence. [post](https://builder.aws.com/content/3AzrKpJbhJwEP6EZbm87vdxufgi/aideas-finalist-veloquity-the-agentic-evidence-intelligent-platform-turning-raw-feedback-into-evidence-driven-decisions) |
| 9 | **Memoria** (Best Multimodal Understanding) and **Flare** (Best Voice AI) | Amazon Nova AI Hackathon (Devpost), category winners; $3,000 + $5,000 credits each | Names only; I could not read the pages | Nova models | Shows the event had **separate Multimodal and Voice categories**: our two strongest areas | Search, names only. [winners post](https://amazon-nova.devpost.com/updates/41602-announcing-the-amazon-nova-hackathon-winners) |
| 10 | **Rayquaza EX** (IIIT-Delhi) | AI for Bharat Hackathon (AWS, Hack2Skill, YourStory), Student Track winner. ~96,000 registrations, 1,400+ prototypes | Not found | Not found | Scale shows how crowded India events are. A second snippet named "Content Room" for the Student Track, so **placement sources conflict** | Search. [press note](https://www.iiitd.ac.in/sites/default/files/docs/pressreleases/2026/AWS%20Hackathon%20press%20note_iiitd-April%202026.pdf), [YourStory](https://yourstory.com/2026/06/crop-insurance-conversational-analytics-ai-for-bharat-hackathon) |
| 11 | **Plato** | Vultr HackXelerator, Multi-Model category winner | Meal recommendations from ingredients, preferences, nutrition | Multimodal | The only food winner I could confirm. It is "what to cook", not "how Paati cooks" | Search. [blog](https://blogs.vultr.com/HackXelerator-Plato) |
| 12 | **Playbook's 14** (Suraksha, Vayu, Teesri Shikayat, Tally, Beacon, Quench, Shoulder, OneDecision, Magpie, Dhuaan, Drishti...) | Bharat Builds First Commit, Environmental Hacks, Agents for Humans | See playbook | Step Functions in 7 of 12 known architectures, mostly human pause | See section 2 | Owner's playbook; **not independently verified** |

**Related, not confirmed winners (useful as design references):**
- **SunoCart** (Team Suno, First Commit): voice-first Hindi/English shopping and warranty assistant "for my dadi"; Lambda, API Gateway, S3, DynamoDB, Textract. Same grandmother framing as ours. No win confirmed. [post](https://builder.aws.com/content/3JauB5bXBP5kI0sPFIJtmlPGZkR/my-dadi-cant-use-shopping-apps-so-i-built-one-with-aws-that-talks-back-team-suno-first-commit-wemakedevs-aws-bharat-builds-tour)
- **Video-to-recipe competitors** (no prizes confirmed): PlateIt, Preplo (timestamped steps), Eaten (Gemini, grocery list), HelloChef, CookFlow (hands-free voice from a YouTube recipe), Umami. [PlateIt](https://devpost.com/software/plateit-v8ptl7), [Preplo](https://devpost.com/software/preplo), [CookFlow](https://dev.to/otnotorious/cookflow-turn-any-youtube-recipe-into-a-hands-free-voice-guided-cooking-experience-3ce1). **Judges may have seen five of these already.** Our difference must be obvious in 10 seconds.
- Other Indian-language farmer voice projects (Parali, Kisan-Mitra, ClearSky on WhatsApp voice notes): the voice-first Indian agent is a **crowded** niche too. Ours must lead with the grandmother and the by-eye numbers, not "voice".

---

## 2. Patterns that recur

Rows 1-10 are the playbook's. Rows 11-16 are added from this research.

| # | Pattern | Evidence |
|---|---|---|
| 1 | A named person, place and moment in 10 s | Playbook (all 14); EcoLafaek (Timor-Leste), AgriNexus (smallholder farmer), SunoCart ("my dadi") |
| 2 | Season or moment causes the need | Playbook |
| 3 | One real number on screen early | Playbook (1,514 complaints) |
| 4 | Real users, quoted | Playbook; Summit Japan 3rd place |
| 5 | Human in the loop via Step Functions task token | Playbook (7 of 12); Beacon, Suraksha |
| 6 | "Model writes words; code decides" | Playbook (Suraksha, Vayu, Teesri, Tally) |
| 7 | Indian languages and voice first | Playbook; AgriNexus (4 dialects, Transcribe, Polly) |
| 8 | Adaptation that is visible, limited, undoable | Playbook (Tally 45-day expiry, OneDecision) |
| 9 | One loop end to end plus one handled failure | Playbook; KanpAi felt "like a real product" |
| 10 | Repeatable demo, honest README, AWS changing state on screen | Playbook (Dhuaan replay, Magpie status table) |
| 11 | **Meet users where they are** (WhatsApp, phone call, voice note) | AgriNexus, KanpAi (Amazon Connect calls), many farmer projects |
| 12 | **Acts, not just answers** (agent does something in the world) | EcoLafaek, Province, KanpAi |
| 13 | **Retention / feedback design**, "feels like a product" | KanpAi judge comments |
| 14 | **Category fit**: pick the track you are strongest at (Multimodal, Voice) | Nova hackathon categories |
| 15 | **Show the AWS-specific service used well** (AgentCore, Connect, Transcribe, Polly) | AgentCore category prize; Connect praised |
| 16 | **Builder Center write-ups and public posts** | AIdeas, First Commit all have posts; AIdeas partly won on community vote |

---

## 3. Gap analysis: Andaaz today

Scores: **strong** = built and visible; **partial** = built but unverified, hidden, or not on the story path; **weak** = thin; **missing** = not there.

| # | Pattern | Andaaz today (reference) | Score | Gap |
|---|---|---|---|---|
| 1 | Named person, moment in 10 s | Paati, 74, Coimbatore, Pongal Jan 15 is the first line of `docs/ARCHITECTURE.md` and the plan | partial | **No README** exists. No real Paati footage (all tests used synthetic clips). The opening shot is unrecorded |
| 2 | Seasonal link | Festival plan: Thai Pongal 2027-01-15, 18 people, 12:30, backward timeline (flow 6). Dates verified | strong | Keep it in the demo's beat 4. Don't let the 16 other flows dilute it |
| 3 | One real number | Count banner "5 by-eye amounts → 5 measured ranges" on Recipe page (flow 4) | partial | Banner exists, but the number is from synthetic videos. Needs Paati's real count ("11 in 6 min") shown in the first 25 s |
| 4 | Real users, quoted | Nothing | **missing** | No cousin quote, no family consent note, no user test. Cheapest high-value gap |
| 5 | Human in the loop (task token) | `WaitForPaati` task token, random per-question token, Ask page, WhatsApp link, 409 on second tap (flow 5, assumptions 17-18) | partial | Built and unit tested. **Not run on AWS since Wave 1**, assumption 18 (IAM for `SendTaskSuccess`) is a guess. No recorded "graph paused, then green" shot |
| 6 | Code decides | `grounding.finalise()`, `schema.validate()`, scaling/units/timeline in code, sous-chef time guard (flows 3, 14) | strong | Needs one README paragraph pointing at the exact `if`. Candidate: the confidence < 0.6 rule in `confidence.py` and `finalise()` |
| 7 | Indian languages, voice first | Transcribe ta-IN/hi-IN/en-IN identification; Polly hi/en; Tamil as text; Tamil largest on Ask page | partial | Verified only on a 31 s **synthetic Hindi-English** clip (changelog). **Tamil speech and real mixed speech never tested.** Say plainly Tamil has no voice |
| 8 | Visible, limited, undoable adaptation | "What I've learned" with accept/edit/reject, katori family measure, 90-day expiry, ±30% cap (flows 8, 12) | strong | Check that a **second recipe reuses the katori** on camera. Family measure applies only to `katori` (limitation) |
| 9 | One loop + one handled failure | Loop exists. Handled failure exists: a cut-off model answer re-runs the chunk as two halves; merge retried compactly (flows 1, 16) | partial | **Too many features (16 flows)**: judges may not find the loop. Only the first-wave pipeline was ever run on AWS (49 s and 31 s synthetic clips). The handled-failure is never shown |
| 10a | Repeatable demo | `MODEL_CACHE=on`, `scripts/seed.py`, local mode with fake model, demo mode with no backend | strong (tooling) | Never rehearsed as a script. Seeded recipe lacks transcript (limitation) |
| 10b | Honest README / status table | `docs/ARCHITECTURE.md` has Limitations and Assumptions: very honest | partial | Great content, wrong form. No README, no live vs simulated table, no service-to-file table, no cost note |
| 10c | AWS changing state on screen | Step Functions, S3, DynamoDB all exist | weak | No planned console shots. Web app **has no AWS hosting in `template.yaml`** (Amplify is "planned"; no CloudFront or bucket resource) |
| 11 | Meet users where they are | WhatsApp **share link** for Paati's question; no bot | partial | A link is fine and honest. Do not call it a WhatsApp integration |
| 12 | Acts, not only answers | Schedules (.ics), timers, shopping list links, replanning, sous-chef actions | partial | Real **reminders** via EventBridge Scheduler are in the playbook but **not in the template** (reminders are in-app, tab must stay open: limitation). Don't claim Scheduler |
| 13 | Retention / "feels like a product" | Cook-along v2, family library, polished mobile screenshots (`docs/screenshots/`) | strong | Screenshots exist for the demo-mode UI. Needs a clean first-run and no console errors on a real phone |
| 14 | Category fit | Multimodal (video, audio) + Voice (sous-chef, Paati's answers) | strong | Frame it as "multimodal + voice + human-in-the-loop" |
| 15 | AWS service used well | Step Functions (task token, Map, parallel), Transcribe, Polly, Lambda container, S3, DynamoDB | partial | **Bedrock unused** (quota 0, `account-probe.md`); video reading and recipe writing run on **Gemini**. Pegasus unused. See risks |
| 16 | Public write-ups | None | **missing** | No Builder Center blog, no repo README, no social post |

**Summary:** strong on code-decides, adaptation, seasonal link, polish. Missing or weak on README, real users, real footage, AWS proof, and **scope focus**.

---

## 4. Things winners did that Andaaz does not consider yet

| Idea | Seen in | Fit for us |
|---|---|---|
| A short **"what we cut and why"** section | Magpie-style honest status | Easy; we already have the limitations list |
| **Cost per recipe** line (e.g. "$0.0x per video") | Playbook (cost note) | We have timings (183 s, 38 s merge) but no cost. Measure it from one run |
| **Architecture diagram image** in README and video | Beacon (service-to-file table) | We have only ASCII. Make one PNG |
| Phone-call or voice-note channel to the elder | KanpAi (Amazon Connect), AgriNexus (WhatsApp voice notes) | Paati has no app. Ask page via link is our answer. Say why a link is enough |
| **Metrics on a real run** (accuracy vs Paati's own numbers) | Common in AIdeas finalists | Add a tiny table: model range vs what Paati later said (needs real Paati answers) |
| **Community vote channel** | AIdeas champions chosen by votes | Not applicable to this judged event; skip |
| **Builder Center blog** for extra credit | Playbook | Cheap: reuse README |
| **Accessibility and consent statement** | Several winners | We have a consent tick before upload. Mention it and Paati's permission |
| **Evaluation set** (3 videos, scored) | Veloquity-style evidence | Only if real clips exist; otherwise skip |

---

## 5. Risks specific to our entry

| Risk | Why it matters | Mitigation | Heading hit |
|---|---|---|---|
| **Almost nothing from Waves 1-2 or the sous-chef was run on AWS.** Only a 49 s English clip and a 31 s Hindi-English clip passed (changelog Task 6). Nine new Lambdas and states are untested; IAM for `SendTaskSuccess` is a guess | A broken live demo or a 500 during judging is the worst outcome | **Deploy now**, run the one happy path end to end, fix IAM, then freeze. Use `scripts/e2e.py` | Execution |
| **Too many features (16 flows, 30+ pages)** | Winners showed one loop. Judges may see a feature list, not a product | Demo only the 6-beat loop. Hide the rest (section 7) | Idea, Design |
| **Gemini, not Bedrock** | "Built on AWS" may read weak. Bedrock quota is 0 | (1) Retry the quota request or check card on file now; if Bedrock opens, switch the **text merge and chat** (`LlmProvider=bedrock`) and keep Gemini for video only. (2) If not, state it plainly: "Gemini reads video; every other step runs on AWS", and lean on Step Functions, Transcribe, Polly, Lambda, S3, DynamoDB. Organisers said another provider is fine if hosted on AWS (assumption 1) | Built on AWS |
| **Transcribe needs a Paid plan.** Plan assumed Free plan; the account is Paid with ~$60 credit | If rules need Free-plan accounts, Transcribe may be flagged. Spend-limit SCP could block calls during judging | Confirm with organisers in one message. Keep `SpeechProvider=whisper` documented as fallback (slow: 350 s/49 s). Do not set a tight spend limit | Execution |
| **No real Paati footage** | Core claim ("measures by-eye amounts from her real video") is unproven, and Tamil speech is untested | Get **one** real 2-6 min clip of any grandmother/relative today. If impossible, use a clearly labelled **staged recreation** and say so | Idea, Demo |
| **Eligibility: "only code written from Dec 17, 8 AM IST counts"** (plan) vs repo history | The fork pulled from a private original (`FLASH2332/cook-by-feel`, assumption 1) with 74 commits | Check the rule text. If needed, state in README what was started before and what is new. Raise with organisers rather than guess | Execution |
| **Demo video ≤ 3:00** | Overlong videos get cut or marked down | Script at section 8 is 2:45. Rehearse once with a timer | Demo |
| **Web app has no hosting resource** | Judges need a URL | Deploy `web/` to Amplify (manual) or any static host. Add to README. Don't leave "planned" in docs | Execution |
| **Claims that outrun the build** (EventBridge reminders, Pegasus, "Amplify") in the playbook text | Judges check the README against the console | Write README only from the "live vs simulated" table | Execution, Idea |
| **Model timing**: ~3-6 min per video | Dead air on camera | Pre-run a recipe; show progress then cut to the seeded result, **labelled** | Demo |
| **Crowded niche**: video-to-recipe and Indian voice agents have many entries | Looks like "yet another" | Lead with the three gaps (mixed languages, by-eye to numbers, jump to the moment) and Paati's answer pausing a real workflow | Idea |
| **Unsafe cooking advice** from a model | Credibility | Already mitigated: safety rules, allergens never block but warn. Say so in one line | Idea |

---

## 6. Prioritised plan to Dec 20

Effort: S = under 1 hour, M = 1-4 hours, L = half a day or more. Owner: **You** (needs a person or family), **Code** (an agent can do it), **Either**.

### P0: must happen (Dec 18-19)

| # | Action | Effort | Owner | Why / heading |
|---|---|---|---|---|
| 1 | **Deploy to AWS and run the happy path** (upload, process, ask Paati via link, READY, plan, cook-along). Fix IAM (assumption 18) and any new state errors | L | Either | Unverified code is the biggest risk. Execution, Built on AWS |
| 2 | **Get one real clip** of a grandmother cooking (Tamil/Hindi/English mix) and the family's OK. Run it through. Record the count of by-eye amounts | M | You | Pattern 1, 3, 4. Idea, Demo |
| 3 | **Ask 2 relatives for a one-line quote** about cooking from memory. Put one in README and the video | S | You | Pattern 4. Idea |
| 4 | **Write README** with the five headings (outline in section 9) | M | Code | Pattern 10. All headings |
| 5 | **Deploy the web app** to a public URL and point it at the API. Add the URL to README | M | Either | Execution |
| 6 | **Record AWS proof shots**: Step Functions graph paused on `WaitForPaati`, then green after her answer; S3 upload; DynamoDB item; Transcribe job; Lambda logs | M | You | Pattern 10c. Built on AWS, Demo |
| 7 | **Seed the demo**: `MODEL_CACHE=on`, `scripts/seed.py`, rehearse so a re-record takes 15 min | S | Code | Pattern 10a. Demo |
| 8 | **Try Bedrock again** (quota request / billing check). If open, flip merge + chat to Bedrock and retest; if not, write the honest line | S | You | Built on AWS |
| 9 | **Record and edit the 3-min video** (script below), captions burned in | L | You | Demo |
| 10 | **Cost and timing note**: read the real run's duration and cost from the console (Gemini tokens, Lambda, Transcribe minutes) | S | Either | Pattern 10b. Built on AWS |

### P1: should happen (Dec 19-20)

| # | Action | Effort | Owner | Why |
|---|---|---|---|---|
| 11 | **One architecture PNG** (Step Functions graph + services) for README and video | S | Either | Built on AWS |
| 12 | **Live vs simulated table** in README (what ran on AWS, what is demo-mode or unverified) | S | Code | Honesty, Execution |
| 13 | **Show the handled failure on camera**: force a cut-off chunk with the fake model, show "re-running segment" | M | Code | Pattern 9. Execution |
| 14 | **Show the learned katori reused** in a second recipe (seed two recipes) | S | Code | Pattern 8. Design |
| 15 | **Hide non-story pages** behind a menu or remove from Home (list below) | S | Code | Design |
| 16 | **Builder Center blog** from README text | S | You | Pattern 16 (extra credit) |
| 17 | **Mini accuracy table**: model range vs Paati's spoken answer for 3-5 amounts | M | Either | Execution, Idea |
| 18 | **Phone check**: real iPhone and Android on the deployed URL (camera, mic, Polly, wake lock) | M | You | Design |
| 19 | **Confirm with organisers**: Transcribe on Paid plan, non-Bedrock model, "from Dec 17" code rule | S | You | Eligibility |

### Longer term (after the deadline)

- Real EventBridge Scheduler reminders and web push. Today reminders only fire while the tab is open.
- Bedrock as the main provider with Pegasus for video; keep Gemini behind the switch.
- A WhatsApp bot or voice-note intake for Paati (WhatsApp Business API, or Amazon Connect for a call, as KanpAi did).
- Tamil voice (no AWS Tamil voice today) and more ingredient names (about 75 now) and languages.
- Proper end-to-end tests, rate limits, per-family auth (today one shared family and one shared app key).
- Evaluation set of 10+ real home videos with measured accuracy.

---

## 7. What to cut or hide for the demo

Keep built, but **do not show or lead with**. List only on a "More" page.

| De-emphasise | Reason |
|---|---|
| Pantry photo, Week planner, grocery search links, JSON-LD / Markdown export | Off-story; judges see a feature list |
| Swaps, variants, roles / health lens | Safety claims invite questions; off-loop |
| Cook together (crew) and run-time replanning | Impressive but takes 40 s to explain. One clip, at most |
| Live mode (record while she cooks) | Hard on iOS (screen lock, limitations). Show only if it ran cleanly on a phone, else mention in README as built |
| Edits and feedback chips | Fits "What I've learned" only if seen once |
| Reference pictures, Google/Outlook links, appliance conversion | Detail, no story |
| Always-on sous-chef listening | Flaky in noise, Firefox, iOS. Show push-to-talk, one command, one held "Do it anyway" |
| Whistle detector | Marked experimental |

**Show:** upload, count banner, tap step to jump to the clip, Ask Paati (graph paused to green), family measure reuse, festival plan for 18, cook-along with a timer and Hindi read-aloud.

---

## 8. Proposed 3-minute demo script (2:45)

Captions burned in. Product on screen about 80% of the time. Use the seeded, cached run for anything slow, and say so in a caption.

| Time | Beat | On screen | Voice-over / caption |
|---|---|---|---|
| 0:00-0:15 | **Who and why now** | Real clip: Paati's hand pours ghee, she says "konjam". Caption: "Paati, 74, Coimbatore. Pongal is Jan 15." | "She has made it for 50 years. Nobody wrote it down." |
| 0:15-0:30 | **The number** | Upload page, then count banner: "11 by-eye amounts → 11 measured ranges" (use the real count) | "Eleven amounts she only knows by eye." |
| 0:30-1:00 | **Recipe from the video** | Steps with her Tamil/Hindi/English quotes; tap a step and the video jumps; "konjam ghee → 1-2 tbsp" with the frame | "Mixed Tamil, Hindi and English. Every step points to her moment." |
| 1:00-1:35 | **Human in the loop** | Step Functions console: execution **paused** on `WaitForPaati`. Phone: Ask page, Tamil large, she answers by voice. Graph turns green | "When it isn't sure, it asks Paati. It doesn't guess." |
| 1:35-1:50 | **Code decides** | Highlight the confidence < 0.6 rule or the flagged step | "The model writes words. Code does every number." Show one flagged step |
| 1:50-2:05 | **Handled failure** | Caption "long video, answer cut off" and "re-running segment 2", then OK | "It notices and fixes it, and tells you." |
| 2:05-2:20 | **What I've learned** | Family page: "our katori = 150 ml" with the clip; accept; second recipe uses it | "Her katori is now your katori. You can undo it." |
| 2:20-2:40 | **Pongal for 18** | Plan: serves 18 at 12:30, shopping list, backward timeline | "Pongal for 18, serve at 12:30." |
| 2:40-2:55 | **Cook-along + close** | Phone in kitchen: step read aloud in Hindi, timer, "next". Final card: services list + cost per recipe + URL | "Built on Step Functions, Transcribe, Polly, Lambda, S3, DynamoDB." Quote from a relative on the end card |

Two re-record rules: the Step Functions shot is recorded live once, then reused. Everything else comes from the seeded cached run.

---

## 9. README outline (five judging headings)

1. **One-line pitch and first sentence**: "Paati, 74, Coimbatore, cooks sakkarai pongal by eye. Andaaz turns one video into a recipe her grandchildren can cook for 18 on Jan 15." Link to the video, live URL, repo.
2. **Idea and impact**: the problem (by-eye, mixed languages); the three gaps vs existing apps; the number measured; the family quote; why Pongal season; who benefits.
3. **Built on AWS**:
   - Architecture PNG.
   - Table: service | what it does | file (Step Functions: `statemachine/pipeline.asl.json`; Transcribe: `backend/handlers/speech.py`; Polly; Lambda; S3; DynamoDB; API Gateway; ECR; `template.yaml`).
   - **Honest model line**: video reading and recipe writing use Gemini because Bedrock quota is 0 on this account (`docs/account-probe.md`); a `LlmProvider=bedrock` switch exists.
   - Live vs simulated table.
   - Cost per recipe and run time.
4. **Design and usability**: elder-friendly Ask page (one big record button, Tamil large); Tamil is text-only because AWS has no Tamil voice; screenshots from `docs/screenshots/`; consent; allergens warn but never block; What I've learned with undo.
5. **The execution**: "The model writes words; code decides" with the exact file (`backend/andaaz/grounding.py` `finalise()`); human-in-the-loop with the task token; handled failure; tests (343 backend, 144 web); limitations (link `docs/ARCHITECTURE.md`); what was not verified.
6. **The demo video**: link, timestamps of the six beats, how to repeat the demo (`MODEL_CACHE=on`, `scripts/seed.py`).
7. **AI tools used** (required by submission), team, licences (Wikimedia pictures, fonts), consent note.

---

## 10. Checklist (tick as done)

**Evidence**
- [ ] Deployed stack runs one real video end to end
- [ ] Real Paati (or relative) clip, family permission noted
- [ ] Real by-eye count measured: ___ amounts in ___ min
- [ ] One relative quote captured
- [ ] Tamil speech tried at least once; result written down
- [ ] Cost per recipe and run time written down

**AWS proof**
- [ ] Step Functions paused on `WaitForPaati`, then green (recorded)
- [ ] IAM for `SendTaskSuccess` confirmed on AWS
- [ ] Console shots: S3, DynamoDB, Transcribe, Lambda logs
- [ ] Bedrock retried; model line in README is true either way
- [ ] Public web URL works signed out

**Docs**
- [ ] README with five headings, service-to-file table, live vs simulated table
- [ ] Architecture PNG
- [ ] `docs/ARCHITECTURE.md` updated (hosting, results, new limitations)
- [ ] Builder Center blog posted
- [ ] AI tools listed
- [ ] Organisers asked: Transcribe/Paid plan, non-Bedrock model, "from Dec 17" rule

**Video (≤ 3:00)**
- [ ] First 10 s name Paati, place and moment
- [ ] Number on screen before 0:25
- [ ] 5-10 s AWS-changes-state shot
- [ ] Shows the whole loop, no hidden cut
- [ ] Captions burned in; YouTube unlisted opens signed out
- [ ] Rehearsed with a timer, 2:45 target

**Quick check from the playbook**
- [ ] A stranger can say who it is for after one sentence
- [ ] Would be pointless in May (festival need is clear)
- [ ] I can point to the `if` that decides
- [ ] A judge can see what Andaaz learned, and undo it

---

## Sources

Search-result summaries only (pages not opened; see top):
- https://aws.amazon.com/jp/blogs/news/aiagent_hackathon_report
- https://aws.amazon.com/jp/blogs/news/genai-case-study-whitebox
- https://aws-agent-hackathon.devpost.com/updates/38140-congratulations-to-the-winners-of-the-aws-ai-agent-global-hackathon
- https://devpost.com/software/ecolafaek
- https://amazon-nova.devpost.com/updates/41602-announcing-the-amazon-nova-hackathon-winners
- https://builder.aws.com/content/3D5gTWIjP2zvKncBZBCs849xRqn/aws-aideas-competition-meet-the-winners
- https://builder.aws.com/content/3C8hBRTcsRuQrHzE3Pq243yhXTF/aideas-finalist-agrinexus-ai
- https://yourstory.com/2026/06/crop-insurance-conversational-analytics-ai-for-bharat-hackathon
- https://skilloutlook.com/education/iiit-delhi-team-wins-ai-for-bharat-hackathon-by-aws-in-the-student-track
- https://blogs.vultr.com/HackXelerator-Plato
- https://builder.aws.com/content/3JauB5bXBP5kI0sPFIJtmlPGZkR/my-dadi-cant-use-shopping-apps-so-i-built-one-with-aws-that-talks-back-team-suno-first-commit-wemakedevs-aws-bharat-builds-tour
- https://devpost.com/software/plateit-v8ptl7, https://devpost.com/software/preplo, https://dev.to/otnotorious/cookflow-turn-any-youtube-recipe-into-a-hands-free-voice-guided-cooking-experience-3ce1
- Owner's playbook, Dec 16 (not independently verified)
