# Wave B design (Dec 19, 2026)

Base: `exp_wave-A` @ afb0e4f. Integration branch: `exp_wave-B`. Feature branches: `wave-b/login`, `wave-b/sous`,
`wave-b/calendar`, `wave-b/grocery`, `wave-b/multicook`.

## What the user asked for (their words, shortened) and decisions
1. Sous-chef "feels not intelligent": must be a proper conversational agent that also drives the UI. Tools: transcript, video
   frames/on-screen text/sounds, web, past questions (all sessions), timers + time. "The agent must not only answer the egg
   boil question, but in general anything, mostly." Web search is a TOOL, independent of the model provider (no Gemini
   grounding; user has no Gemini billing). Tavily. Any tool-calling model via SOUS_MODEL_ID.
2. Calendar: read ONE calendar the user picks (Google / Outlook) through **Nylas** hosted auth ("I think I like Nylas
   better"); festivals from the built-in list; suggest dishes 7 days and 1 day before (changeable). Bell inbox + popups
   while the app is open; opt-in email (SES; sandbox: verified addresses only, fine for now).
   Login so recipes are per user. Share and Paati links stay public. Existing recipes go to the owner's account.
   Late addition: "have a guest mode to just ensure people can try the app out for now".
3. Groceries: Swiggy Instamart MCP. Search, add to cart, ask when in doubt, leave paying to the user. Prompt for what to
   leave out. Optional pantry photo: buy only what is missing. Base or scaled servings. One good integration.
4. Hide the existing Cook together flow in the UI; keep its code and backend.
5. References (pictures / embedded YouTube videos) and "check my dish" must be outright visible, and work.
6. New: select several recipes, plan them so they are cooked at the same time, "just like how people do it", overlapping and
   saving time; each step shows its dish. "Scheduling must handle inter-weaving of the stuff to not waste time. So not just a
   simple one after the other, but maybe handling stuff together."
7. After an upload: go to the home page; popup/notification when the recipe is done.
8. "For now just do the Tavily, email sign ins and Swiggy stuff without tests. I will test them later": build them, unit-test
   with fakes only, make NO live calls. Use small models and little quota for live checks.

Not in scope: payment or checkout, other grocery apps, Apple calendar, Yahoo calendar, GIF services, web push.

## Approaches considered
- Calendar: private ICS link (free, no cap) vs Nylas (click to connect, 5 free accounts). User picked Nylas.
- Token checks: API Gateway JWT authorizer (blocks guests, per route) vs PyJWT (compiled dependency) vs Cognito `GetUser`
  with the access token. Picked GetUser: no dependency, honours sign-out; cached per Lambda for 5 minutes.
- Owner data: copy old records vs give the owner the id `default`. Picked `default`: old keys (`LIST#recipes`,
  `FAMILY#default`) keep working and nothing is migrated.

## Shared contracts
**Identity** (`backend/handlers/identity.py`): `current_user(event) -> {"id", "email", "guest"} | None`.
- `x-andaaz-key` valid -> `{"id": "default"}` (scripts only). `authorization: Bearer <Cognito access token>` -> the account;
  id `default` when the verified email equals `OWNER_EMAIL`, else the Cognito `sub`. `x-guest-id: <32 hex>` -> `guest:<hex>`.
- Local only (`LOCAL_AUTH=1`, set by scripts/local.py, never in template.yaml): `Bearer dev:<email>`.
- `account(event)`: the user, or None for guests and strangers. Features needing an account reply 401 "Sign in to ...".
**Web client**: each feature has `web/src/services/<name>.ts` using `call` from `api.ts`; it handles `api.demo` itself with
small canned data labelled as demo. Do not add methods to `Api`/`mockApi` for wave B.
**Persistence**: each feature keeps DynamoDB access in its own `handlers/<name>_store.py` taking `store` (uses `store.table`).
Per-user records live under `pk = USER#<id>`.
**Notifications** (calendar branch owns): `notify_store.add(store, user_id, kind, title, body, link)`.
**Registration**: `api.py` already imports every wave B route module (`RECIPE`, `OTHER`, `KEYLESS`). Pages are already routed.
**Every new route needs an HttpApi event in template.yaml** (else 404 on AWS). Anything calling a model or an outside
service goes on AssistFunction (29 s limit). New secrets: template parameter (NoEcho), function env, `deploy.ps1` map,
`local.py` `_settings`, `.env.example`.
**File ownership**: multicook owns `cookState.ts`, `together.py`, `lib/together*.ts`; sous owns `lib/sousChef/*`, `cookTools.ts`
and mounts its UI in `Cook.tsx` as small components; login owns `api.ts`, `store.py`, `identity.py`, `App.tsx`.
`CHANGELOG.md`, `ARCHITECTURE.md`, `DEPLOY.md` are edited only at integration.
