# Andaaz: ideas catalogue

Planning document only. No code was written. Status: brainstorm, for the owner to pick from.

## 1. How to read this

- Every idea has an ID (category prefix + number), a name, a one-line description, **inspired by** (a real app or product), the **AWS / integration** it needs, **effort** (S = under a day, M = 2-4 days, L = about a week, XL = more than a week or needs outside approval), **impact** (1-5 for real users), **wow** (1-5 for a demo), **dependencies** on features that already exist (see `docs/ARCHITECTURE.md` "Feature status"), and **risks / privacy / policy** notes.
- "Exists partly" means the idea overlaps something already built; the row is mostly polish or an extension.
- Scores are my judgement, not measurements. The Top 25 in section 7 uses (impact x wow) / effort-weight (S=1, M=2, L=3, XL=5), then adjusted by hand.
- Claims about third-party policies were checked against public sources where noted; anything marked "verify" should be re-checked before building. Prices change; treat costs as order of magnitude.
- Nothing here has been built or tested.

## 2. What real apps do (survey)

| App / product | Standout features worth copying | Link |
|---|---|---|
| Paprika | One-time purchase, browser clipper, pantry, meal plan, grocery list grouped by aisle, cross-device sync, unit scaling | https://www.paprikaapp.com |
| Mealie (open source) | URL import, AI import, meal-plan rules for random plans, shopping labels, calendar subscription, Home Assistant integration, Bring! action, API | https://mealie.io |
| Tandoor Recipes (open source) | Importers for many apps, nutrition, shopping with supermarket categories, meal plan, sharing | https://tandoor.dev |
| Samsung Food / Whisk | Save from anywhere, AI personalised plans, nutrition, community, SmartThings link, shoppable ingredients | https://samsungfood.com |
| Yummly | Taste profile, diet and allergy filters, guided cooking with smart thermometer, shopping | https://www.yummly.com |
| SideChef | Step-by-step with photos and video per step, shoppable recipes, smart-appliance control, voice | https://www.sidechef.com |
| Tasty (BuzzFeed) | Short step videos, Tasty Cooking Mode with timers, Alexa integration, "Tasty Plus" | https://tasty.co |
| Cookpad (India and global) | Community recipes by home cooks, regional language, cooking diary, premium search | https://cookpad.com |
| KptnCook | Daily seasonal recipes, photo-first steps, weekly plan, auto-grouped shopping list | https://www.kptncook.com |
| Mela | Clean Apple-native recipe manager, scan from camera, cook mode with timers, no ads | https://mela.recipes |
| Crouton | Import from anywhere, step timers in cook mode, shopping lists | https://crouton.app |
| Pestle | Voice and hands-free cook mode, timers per step, cross-device | https://pestleapp.com |
| Honeydew | Smart shopping list, meal plan, recipes with grocery integrations | https://honeydewcook.com |
| ReciMe | Import recipes from social videos and photos, auto-organise | https://recime.app |
| Pluck | Share-sheet import of reels, cooking mode, meal plan | https://pluckapp.com |
| Plan to Eat | Planner-first calendar, drag recipes, store-grouped list, simple | https://www.plantoeat.com |
| Eat This Much | Auto meal plans by calories and macros, grocery list, budget | https://www.eatthismuch.com |
| Mealime | Quick plans, diet filters, pre-built grocery list, Instacart handoff | https://www.mealime.com |
| BigOven | Leftover search ("use up"), Pantry, large community | https://www.bigoven.com |
| Kitchen Stories | Photo/video step-by-step, seasonal, community, Cook mode | https://www.kitchenstories.com |
| NYT Cooking | Notes from the community, recipe box, technique guides, strong editorial | https://cooking.nytimes.com |
| Bon Appetit / Epicurious | Editorial quality, tested labels, filter by technique | https://www.epicurious.com |
| Cookidoo (Thermomix) | Guided cooking that controls the appliance, weekly plan, shopping | https://cookidoo.international |
| Instant Pot app | Recipe step controls pressure cooker settings, timer | https://instantpot.com |
| June oven / Tovala | Camera identifies food, scan-to-cook meals, automatic cook settings | https://juneoven.com |
| Meater | Wireless probe, estimated time left, alerts | https://meater.com |
| Drop (smart scale) | Scale-linked recipe steps, substitution and scaling by weight | https://getdrop.com |
| Alexa cooking skills | Voice step navigation, timers, hands-free | https://www.amazon.com/alexa-skills |
| Google Nest Hub cooking | Step cards on display, voice navigation, timers | https://store.google.com |
| Samsung SmartThings / Bixby | Cooking-aware appliances, recipe to oven | https://www.smartthings.com |
| MyFitnessPal | Barcode scan, huge food database, macros | https://www.myfitnesspal.com |
| Cronometer | Micronutrients, accurate lab database, fasting | https://cronometer.com |
| HealthifyMe | Indian food database, AI coach, photo logging | https://www.healthifyme.com |
| Fitterfly / diabetes apps | Diabetic-specific meal guidance, glucose tie-ins | https://www.fitterfly.com |
| Heirloom (Cookbooks) | Family recipe collection with photos and printed books | https://www.heirloom.cc |
| Recipe Keeper | Scan and organise, share across family | https://recipekeeperonline.com |
| StoryWorth / Remento | Voice prompts that turn spoken stories into a book | https://www.storyworth.com |
| HereAfter AI | Interactive voice avatar built from recorded interviews | https://www.hereafter.ai |
| Blurb / Lulu / Shutterfly | Print-on-demand books (APIs for Lulu and Blurb) | https://www.lulu.com |
| Archana's Kitchen / Hebbar's / Tarla Dalal / Sanjeev Kapoor | Regional and festival menus, vrat and Jain filters, step photos, Indian measure conventions | https://www.archanaskitchen.com |
| Instacart / BigBasket / Blinkit / Zepto / Swiggy Instamart | Cart handoff; in India there is no public ordering API (deep links only; verify) | https://www.instacart.com/company/business/developers |
| Too Good To Go / Olio / NoWaste | Waste reduction, expiry tracking | https://www.toogoodtogo.com |
| Notion / Obsidian / Todoist / Trello | Export targets, templates, APIs with OAuth | https://developers.notion.com |
| Home Assistant | Mealie integration (meal plans as calendars, shopping as to-do) | https://www.home-assistant.io |
| Duolingo | Streaks, small wins, sound design, friendly microcopy | https://www.duolingo.com |
| Perplexity | Inline citations with source previews (the model for evidence-linked UI) | https://www.perplexity.ai |
| Google Lens | Visual search of dishes and ingredients | https://lens.google |

Source notes: Mealie features (URL and AI import, meal-plan rules, labels, Home Assistant, Bring!) from https://docs.mealie.io/documentation/getting-started/features. WhatsApp policy from https://techcrunch.com/2025/10/18/whatssapp-changes-its-terms-to-bar-general-purpose-chatbots-from-its-platform/ and https://respond.io/blog/whatsapp-chatbot-policy-2026.

## 3. The catalogue

Total ideas: **283**.

### IN - Input and import (30)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| IN-01 | Handwritten recipe card OCR | Photo of Paati's handwritten card (Tamil/Hindi/English) becomes a draft recipe, linked to the video later | Paprika, Recipe Keeper, Mela scan | Textract (print only) or Bedrock vision (handwriting, Indic scripts) | M | 5 | 5 | video pipeline, normaliser | Handwriting accuracy on Tamil; mark as low confidence |
| IN-02 | Import from YouTube URL | Paste a YouTube cooking video link; fetch captions and the video, run the same pipeline | Samsung Food, Whisk, Mealie URL import | yt-dlp in a Lambda/Batch container, YouTube captions API | M | 4 | 4 | upload flow | Downloading video violates YouTube ToS unless creator owns it; use user-owned or captions-only mode |
| IN-03 | Instagram reel / Shorts import | Paste a reel link, extract recipe from caption and shared video | ReciMe, Pluck, Samsung Food | Meta oEmbed gives metadata only; user uploads the saved file | M | 4 | 4 | upload flow | No public download API; scraping breaks ToS; offer "share video to Andaaz" instead |
| IN-04 | Share-sheet target (PWA) | Share a video/link/photo from phone to Andaaz via Web Share Target | ReciMe, Pluck, Paprika | PWA manifest share_target | S | 4 | 3 | upload flow | iOS Safari does not support share_target; Android only |
| IN-05 | Website recipe URL import | Parse schema.org/Recipe JSON-LD from any blog and keep it as a non-Paati recipe | Paprika, Mealie, Tandoor, Mela | recipe-scrapers library (Python) | S | 4 | 2 | recipe model, JSON-LD export | Copyright of text; store link and personal copy only |
| IN-06 | Voice-only recipe dictation | Paati talks with no camera; audio is transcribed and structured | Alexa recipe skills, StoryWorth voice | Transcribe (ta-IN, hi-IN, en-IN) + Bedrock | S | 5 | 4 | speech channel, question flow | Code-mixed speech lowers accuracy |
| IN-07 | WhatsApp voice note intake | Family forwards Paati's voice note; Andaaz turns it into a recipe draft | WhatsApp bots, Jiny/Haptik style bots | WhatsApp Cloud API + webhook Lambda + Transcribe | L | 5 | 5 | voice dictation | WhatsApp approval; template rules; AI-assistant policy (see Integrations) |
| IN-08 | Photo of a cooking pot mid-way | Snap one photo of a dish stage to add a step picture or doneness reference | Samsung Food photo, Whisk | S3 + Bedrock vision | S | 3 | 3 | step pictures | none |
| IN-09 | Packaged-food label scan | Scan a masala packet label (ingredients, FSSAI info) to identify brand and allergens | MyFitnessPal barcode, Yuka, Open Food Facts | Bedrock vision + Open Food Facts API | M | 3 | 3 | allergen notes | OFF coverage of Indian brands is patchy |
| IN-10 | Barcode scan to pantry | Scan barcodes to add items to the pantry list | MyFitnessPal, Pantry Check | Browser BarcodeDetector API / ZXing + Open Food Facts | M | 3 | 3 | pantry photo | BarcodeDetector not on all browsers |
| IN-11 | Fridge photo with shelf awareness | Photo of an open fridge gives items with rough quantities and freshness cues | Samsung Family Hub, SuperCook, Whisk | Bedrock vision | M | 4 | 4 | pantry photo | Hallucinated items; confirm chips |
| IN-12 | Grocery receipt / bill scan | Scan BigBasket/Blinkit invoice or kirana bill into pantry with prices | Pantry apps, Mint receipts, Fetch | Textract AnalyzeExpense | M | 4 | 4 | pantry, shopping list | Receipts hold addresses and phones; strip PII |
| IN-13 | Email order import | Forward Zepto/BigBasket order emails to a Andaaz address to fill pantry | Simplifi, Instacart receipts | SES inbound + Lambda parser | L | 3 | 3 | pantry | Each retailer format differs |
| IN-14 | Screenshot import | Paste a screenshot of a recipe post or chat message | Pluck, ReciMe | Bedrock vision | S | 4 | 3 | IN-01 pipeline | none |
| IN-15 | Multi-clip stitching | Combine several short clips of one dish into one recipe | CapCut-like, Tasty | MediaConvert or ffmpeg concat | M | 3 | 3 | chunk pipeline | Order must be confirmed by user |
| IN-16 | Live video-call capture | Record a FaceTime/Meet call where Paati cooks remotely and process it | Chime SDK, Google Meet recording | Chime SDK media pipelines | L | 4 | 5 | upload flow, live recording | Consent of all parties |
| IN-17 | Audio-only radio/podcast import | Extract a recipe from an audio clip of a cookery show | Podcast apps, Transcribe | Transcribe | S | 2 | 2 | speech channel | Copyright |
| IN-18 | Recipe book page photo | Photograph a printed cookbook page for personal copy | Mela, Paprika, Whisk | Textract + Bedrock | S | 3 | 2 | IN-01 | Copyright; personal use only |
| IN-19 | Bulk migration from other apps | Import Paprika/Mealie/Tandoor/Plan to Eat/Recipe Keeper exports | Mealie migration, Tandoor importers | Parsers for .paprikarecipes, JSON-LD | M | 3 | 2 | recipe model | Format drift |
| IN-20 | Email-in recipes | Email a photo or text to recipes@andaaz domain | Paprika, Evernote email-in | SES inbound, S3, Lambda | M | 3 | 3 | IN-01 | Spam; need verified senders |
| IN-21 | Kids' scribble to recipe | Child draws a dish and says the steps, Andaaz writes a draft recipe | Storybook apps | Bedrock vision + Transcribe | S | 2 | 4 | IN-06 | Quality varies |
| IN-22 | Smart-speaker dictation | "Alexa, tell Andaaz my mother's rasam recipe" | Alexa recipe skills | Alexa Skills Kit + Lambda | L | 3 | 4 | IN-06 | Skill certification; Tamil locale limited |
| IN-23 | Telegram bot intake | Same as WhatsApp but without approval hurdles | Telegram bots | Telegram Bot API + Lambda | M | 3 | 3 | IN-07 | Smaller reach in India than WhatsApp |
| IN-24 | Bulk upload folder / Drive import | Pick a Google Drive/Dropbox folder of old videos, process all in a queue | Google Photos, Dropbox | Drive Picker, Dropbox Chooser, Step Functions | L | 4 | 3 | upload flow, cost dashboard | Cost spike; need a budget cap |
| IN-25 | Old VHS/home-video digitisation guide | Guided flow with service links for family tapes, then process | Legacy Box, iMemories | Partner links only | S | 2 | 3 | upload flow | Commercial partnership |
| IN-26 | Duplicate detector | Detect a new upload being a variation of an existing recipe; offer a merge or "variant of" | Mealie duplicate checks, Tandoor | Bedrock Embeddings + S3 Vectors | M | 3 | 3 | library, variants | Needs embeddings store |
| IN-27 | Camera "scan a dish" to guess recipe | Photo of a finished dish suggests candidate recipes from library | Google Lens, Samsung Food | Bedrock vision | M | 3 | 4 | library | Guesses only |
| IN-28 | Chat paste import | Paste a WhatsApp chat export where the family discussed the recipe; mine it | Notion AI imports | Bedrock | S | 3 | 3 | IN-05 | Chat export includes private messages |
| IN-29 | Clipboard text parser | Paste messy text "2 katori rice 1 tsp jeera..." and get structured recipe | Paprika, Pestle, NYT Cooking parser | Bedrock structured output | S | 3 | 2 | normaliser | none |
| IN-30 | Eyewitness mode: second angle | Upload a second camera angle of the same cooking session to improve evidence | Multi-cam apps | Step Functions parallel chunks | L | 3 | 3 | chunk pipeline | Alignment of clips |

### UN - Understanding: nutrition, diet, ingredients, regions (35)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| UN-01 | Nutrition per serving | Calories, protein, carbs, fat, fibre per serving from a food composition table | MyFitnessPal, Cronometer, Eat This Much | IFCT 2017 (NIN) table in DynamoDB, USDA FoodData Central API | M | 5 | 4 | normaliser, metric g/ml | Estimates only; label as such |
| UN-02 | Glycaemic load estimate | Per-serving GL with diabetic swap hints (millet for rice) | Glucose Goddess, Fitterfly, Cronometer | IFCT + published GI tables | M | 4 | 4 | UN-01, swaps | Medical claims; disclaimer |
| UN-03 | Diabetic-friendly variant | One tap generates a lower-GL version with explained swaps | Fitterfly, HealthifyMe | Bedrock + guardrails | M | 4 | 5 | variants, UN-02 | Not medical advice |
| UN-04 | Low-sodium lens | Salt per serving, reduce-salt swap and "salt by eye" check | Cronometer, MyFitnessPal | IFCT sodium values | S | 3 | 3 | UN-01 | Salt added by eye is uncertain |
| UN-05 | Jain mode | No onion, garlic, root vegetables; automatic swaps like asafoetida | Archana's Kitchen filters | Rules table + Bedrock | S | 4 | 4 | swaps, allergen checks | Regional definitions of Jain vary |
| UN-06 | Sattvic / vrat fasting mode | Navratri, Ekadashi, Karthigai fasting rules (sendha namak, no grains) | Hebbars vrat recipes, Sanjeev Kapoor | Rule tables per fast | M | 4 | 5 | festival picker | Rules differ by community; show source |
| UN-07 | Vegan/dairy-free swap mode | Ghee/curd/paneer swaps with texture notes | Mealime, Yummly diet filters | Bedrock + swap table | S | 3 | 3 | swaps | Taste changes |
| UN-08 | Allergen audit v2 | Full 14-allergen scan across ingredients, masala brands, cross-contact notes | Yummly, SideChef allergens, Spoonacular | Comprehend Custom or rules + Bedrock | M | 4 | 3 | allergen notes | Safety claim; keep "never block" |
| UN-09 | Pregnancy / infant / elderly lens | Flag ajwain/papaya-style traditional cautions, soft-texture and salt-free versions | BabyLed Weaning apps, Solid Starts | Curated knowledge base + Bedrock | M | 3 | 4 | variants | Medical liability |
| UN-10 | Dementia/caregiver mode | Simplified recipes with one-step-at-a-time prompts and photos | Dementia caregiver apps | Same pipeline, simplified UI | M | 3 | 4 | elder mode | Needs clinician input |
| UN-11 | Regional ingredient name map (20+ languages) | Same ingredient in Tamil, Hindi, Telugu, Kannada, Malayalam, Bengali, Marathi, Gujarati, Punjabi etc. | Archana's Kitchen glossary, Cookpad India | Static table + Bedrock + Translate | M | 5 | 4 | normaliser | Quality of names; community corrections |
| UN-12 | Spice and masala encyclopedia | Tap an ingredient for what it is, photo, substitutes, storage | Wikipedia, Cookpad | Wikimedia (exists) + curated notes | M | 3 | 3 | reference pictures | Accuracy; cite |
| UN-13 | Regional measure converter | Katori/tola/seer/pau/paav/kg per region to grams, with disclosed assumptions | Indian cookbook conventions | Table + family measures | S | 4 | 3 | family measures | Regional variance |
| UN-14 | Region-aware substitutions | "No kokum? Use tamarind plus a pinch of sugar" with region and availability | Cook's Substitutions, Food Substitution app | Bedrock + curated table | M | 4 | 4 | swaps | Overconfident swaps |
| UN-15 | Seasonality calendar | What's in season in your state this month, nudge recipes | Seasonal Food Guide, KptnCook seasonal | Static table by state/month | S | 3 | 3 | library | Data curation |
| UN-16 | Cooking-method equivalence | Convert tadka/pressure-cook to air fryer, OTG, induction, Instant Pot, microwave | Instant Pot app, Tovala | Rule + Bedrock | M | 4 | 4 | appliance conversion | Safety; time tables |
| UN-17 | Pressure-cooker whistle to time | Whistle count to minutes for the user's cooker size and gas/induction | Hawkins/Prestige guides | Table + Bedrock | S | 3 | 4 | whistle counter | Cooker variance |
| UN-18 | Altitude / humidity adjuster | Adjust dosa batter fermentation by temperature, boiling by altitude | Bread apps, Fermentation calculators | OpenWeather API + rule table | M | 3 | 4 | timeline | Weather API key |
| UN-19 | Batter fermentation predictor | Predict when idli/dosa batter is ready from room temp and start time | Sourdough apps (Bread Calculator) | OpenWeather + a simple model | S | 3 | 5 | timeline, reminders | Estimate only |
| UN-20 | Ingredient cost estimate | Cost per serving using regional price table | Eat This Much, Mealime | Agmarknet (data.gov.in) prices | M | 3 | 3 | shopping list | Price data staleness |
| UN-21 | Ingredient science cards | Why tadka goes last, why batter ferments; short explainers tied to steps | Serious Eats, NYT Cooking tips | Bedrock + curated | M | 3 | 3 | step cues | Accuracy |
| UN-22 | Technique recognition | Detect tempering, roasting, kneading, frying in video and name it | Samsung Food technique tags | Bedrock vision | M | 3 | 3 | scene description | Naming accuracy |
| UN-23 | Heat-level reading | Estimate low/medium/high flame from video and map to induction numbers | Meater, Tovala | Bedrock vision | M | 3 | 3 | cues | Hard |
| UN-24 | Smell/colour cue vocabulary | Capture cues like "mustard splutter" and tag them as standard cues | Paati wisdom | Bedrock | S | 3 | 3 | cues | none |
| UN-25 | Dish classification and taxonomy | Auto tags: course, region, festival, diet, effort | Mealie tags, Tandoor keywords | Bedrock | S | 3 | 2 | library | none |
| UN-26 | Fusion of multiple Paati variants | Merge three versions of a recipe (Paati, Amma, Maami) into a comparison table | Kitchen Stories versions | Bedrock | M | 3 | 4 | variants, family tree | Attribution |
| UN-27 | Language detection and code-switch labelling | Tag per-line language and keep original script alongside translation | Transcribe language ID | Transcribe auto language ID | S | 3 | 3 | speech channel | none |
| UN-28 | Cooking vocabulary translator | Hover words like "thaalippu" for meaning in your language | Google Translate, Cookpad | Translate custom terminology | M | 4 | 3 | languages | Terminology list |
| UN-29 | Meal balance scoring | Show plate balance across carb/protein/veg for a menu | MyPlate, Mealime | IFCT | S | 2 | 2 | UN-01 | none |
| UN-30 | Child/elder portion sizes | Portion guidance by age | WHO tables | static | S | 2 | 2 | auto scale | Medical |
| UN-31 | Kitchen waste insights | Estimate edible waste from peels and offcuts to improve shopping quantities | Too Good To Go, Olio | Table | S | 2 | 2 | shopping | none |
| UN-32 | Mood/weather menu suggestions | Rainy day pakoda, hot day buttermilk | Kitchen Stories, Cookpad | OpenWeather | S | 2 | 3 | library | none |
| UN-33 | Hormonal/lifestyle plans | Postpartum, sport, weight lens (e.g., laddu for new mothers) as curated traditions | Ayurvedic recipe apps | Curated | M | 2 | 3 | variants | Health claims |
| UN-34 | Ingredient substitutions by price | Cheaper alternative suggestions | Mealime budget | Price table | S | 2 | 2 | UN-20 | none |
| UN-35 | Safe storage and shelf life | How long a dish keeps and how to reheat safely | FoodKeeper (USDA) | FoodKeeper dataset | S | 3 | 3 | leftovers | Dataset is US focused |

### OU - Output and sharing (30)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| OU-01 | Family cookbook PDF | Auto-laid-out book with photos, stories, Tamil/English bilingual pages | Blurb, Lulu, Shutterfly, Heritage Makers | Lambda + WeasyPrint/Puppeteer, S3 | M | 5 | 5 | export, step pictures | Print layout polish |
| OU-02 | Print-on-demand ordering | Order the cookbook as a hardcover to be shipped to relatives | Blurb, Lulu xPress, Printful, Shutterfly | Lulu Print API / Blurb | L | 4 | 5 | OU-01 | India shipping; payment; ISBN not needed |
| OU-03 | Family cookbook website | Static site per family with recipes, stories, search | Heirloom Cookbook, Notion public pages | S3 + CloudFront + Amplify Hosting | M | 4 | 4 | library, export | Privacy; unlisted links |
| OU-04 | Recipe card image for WhatsApp | One-tap 1080x1350 image card with photo, ingredients, QR | Pluck, Canva, Whisk | Lambda Satori/Sharp image render | S | 4 | 5 | export | none |
| OU-05 | Instagram story/reel template | Auto-built vertical card plus step-picture slideshow | Canva, CapCut | Lambda + MediaConvert | M | 3 | 4 | OU-04 | none |
| OU-06 | Highlight reel from step clips | Stitch 30-second reel of the key steps with captions | CapCut, Tasty, InShot | MediaConvert + ffmpeg | L | 4 | 5 | step clips, frames | Music licence; cost |
| OU-07 | Audio recipe (podcast style) | Polly or cloned voice reads the recipe like a radio show | Alexa skills, Audm | Polly neural, S3, RSS | S | 3 | 4 | Polly read-aloud | Voice clone consent |
| OU-08 | Paati's own voice preserved | Use Paati's real clips for key steps inside the audio recipe | StoryWorth, Heirloom | Transcribe timestamps + ffmpeg | M | 5 | 5 | evidence-linked steps | Consent record |
| OU-09 | Voice clone of Paati for reading | Synthetic voice reading new recipes in her style | ElevenLabs, Polly Brand Voice | Polly Brand Voice (custom) or ElevenLabs | XL | 4 | 5 | OU-07 | Ethics; explicit consent; deepfake risks |
| OU-10 | Tamil Polly-like voice | Tamil read-aloud via another provider | Google Cloud TTS ta-IN, Azure ta-IN | Google TTS / Azure Neural (Polly has no Tamil) | M | 5 | 4 | Polly read-aloud | Another cloud; cost |
| OU-11 | Kids' version of a recipe | Picture-first, simple words, safe tasks only | Kitchen Stories kids, Cookpad Kids | Bedrock + guardrails | M | 3 | 4 | step pictures | Safety content |
| OU-12 | Large-print elder mode | Big type, high contrast, one step per screen | Apple Accessibility, Nest Hub | CSS + settings | S | 4 | 3 | cook-along | none |
| OU-13 | E-ink / Kindle export | EPUB/MOBI recipe book for e-ink and Send-to-Kindle | Kobo, Kindle | Lambda EPUB | S | 2 | 2 | OU-01 | none |
| OU-14 | Smart display view | Cast/optimised view for Echo Show, Nest Hub, Fire tablet | Alexa Cooking, Nest Hub | Responsive page, Alexa APL | M | 3 | 4 | cook-along | Platform review |
| OU-15 | TV casting | Show cook-along on the TV with Chromecast/AirPlay | Samsung Food TV, Google Cast | Cast SDK | M | 2 | 3 | cook-along | none |
| OU-16 | Notion export | Push recipes to a Notion database | Notion API, Mealie | Notion OAuth | M | 3 | 3 | export | Rate limits |
| OU-17 | Obsidian/Markdown vault export | Zip of linked Markdown with images and YAML frontmatter | Obsidian, Cooklang | S3 zip | S | 2 | 2 | Markdown export | none |
| OU-18 | Cooklang export | Export in Cooklang plain text format | Cooklang, CookCLI | Converter | S | 2 | 2 | export | Format limits for by-eye ranges |
| OU-19 | Google Docs / Drive export | Create a formatted doc per recipe in the user's Drive | Google Drive API | OAuth | M | 3 | 3 | export | Verification for sensitive scopes |
| OU-20 | Dropbox / iCloud / OneDrive sync | Save PDFs and JSON to the user's cloud storage | Dropbox API | OAuth | M | 2 | 2 | export | none |
| OU-21 | Airtable / Google Sheets export | Tabular export of ingredients and nutrition | Airtable, Sheets API | OAuth | S | 2 | 2 | export | none |
| OU-22 | Schema.org microdata page | Public pages with Recipe schema for SEO and Google rich results | Allrecipes, NYT Cooking | CloudFront + SSR | S | 2 | 3 | JSON-LD | none |
| OU-23 | QR code on printed cards | Each printed card has a QR code that opens the live cook-along and Paati's clip | Heirloom, StoryWorth | qrcode lib | S | 4 | 5 | print, cook-along | none |
| OU-24 | Fridge magnet / sticker shopping | Print-ready sticker sheet of recipes for the fridge | Etsy, Printful | PDF | S | 2 | 3 | print | none |
| OU-25 | Apple Wallet / Google Wallet recipe pass | Festival plan as a wallet pass with timeline notifications | Wallet APIs | Google Wallet API, PassKit | L | 2 | 4 | festival plan | Apple dev account |
| OU-26 | Share to Telegram/WhatsApp as text | Compact text recipe with link | Share APIs | Web Share API | S | 3 | 2 | share | none |
| OU-27 | Podcast RSS of recipes | Private RSS feed with audio recipes | Anchor | S3 + RSS XML | S | 2 | 3 | OU-07 | none |
| OU-28 | Slide-show screensaver of Paati's food | Digital photo frame mode | Google Photos ambient | Web | S | 2 | 3 | frames | none |
| OU-29 | Calendar subscription feed | Webcal subscription URL of the family meal plan | Mealie 3.29, Google Calendar | Lambda ICS | S | 3 | 3 | .ics | Token in URL |
| OU-30 | Recipe translated into other Indian languages | Full recipe translation with cooking terms preserved | Translate, Cookpad | Translate custom terminology + Bedrock | S | 4 | 3 | languages | Quality |

### PL - Planning, shopping, pantry (36)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| PL-01 | Weekly meal plan generator | Auto plan from library, diet, family likes, pantry | Eat This Much, Mealime, Plan to Eat | Bedrock + DynamoDB | M | 4 | 3 | week planner | none |
| PL-02 | Drag-and-drop meal calendar | Interactive plan on a month view with recipes | Plan to Eat, Paprika | UI only | M | 3 | 2 | week planner | none |
| PL-03 | Festival menu wizard (Pongal, Diwali, Onam, Eid, Navratri...) | Pick a festival, guests, diet; get a balanced thali with timeline | Hebbars festival hubs, Tarla Dalal | Bedrock + rules | M | 4 | 5 | festival picker | Regional variance |
| PL-04 | Prasadam / naivedyam planner | Offerings per deity/day with rules (no onion) and quantities for temples | temple kitchens | rules + scaling | M | 3 | 5 | UN-06 | Cultural sensitivity |
| PL-05 | Fasting-day menu rotator | Rotates vrat-friendly meals over the fasting calendar | Panchang apps | Static panchang data | M | 3 | 4 | UN-06 | Date sources vary |
| PL-06 | Panchang-aware festival dates | Pull tithi/festival dates for the user's region | DrikPanchang, Google Calendar holidays | Public calendar API | M | 3 | 4 | festival picker | Licensing |
| PL-07 | Leftover transformer | "Leftover rice" yields a menu of kids-friendly reuse | SuperCook, Too Good To Go | Bedrock + pantry | S | 4 | 4 | pantry | none |
| PL-08 | Batch-cook Sunday prep | One prep session plan to cover the week | Mealime, Cookist | Bedrock + timeline | M | 3 | 3 | timeline | none |
| PL-09 | Cost estimator and budget | Weekly budget with price per dish | Eat This Much, Mealime | Agmarknet + retailer data | M | 3 | 3 | UN-20 | Prices stale |
| PL-10 | Shopping list by store aisle | Group items by aisle/section (kirana-style: grains, spices, veg) | Instacart, AnyList, Bring! | static taxonomy | S | 4 | 3 | shopping list | none |
| PL-11 | Shopping list sync (Bring!/AnyList/Todoist/Apple Reminders) | Push list to the user's list app | Bring!, AnyList, Todoist | Bring! API, Todoist OAuth | M | 4 | 4 | shopping list | Partner terms |
| PL-12 | Quick-commerce cart handoff | Deep links to Blinkit/Zepto/Instamart/BigBasket searches | Mealie recipe actions, Cookpad | URL schemes | S | 4 | 4 | grocery search links | No public ordering API for most |
| PL-13 | BigBasket/Amazon Fresh/Flipkart Minutes affiliate | Real affiliate links that earn a commission | Amazon Associates, EarnKaro | Affiliate APIs | M | 3 | 3 | PL-12 | Disclose; policy |
| PL-14 | Instacart-style cart API | Not available in India; for US users Instacart Developer Platform | Instacart IDP | Instacart Developer Platform | M | 2 | 3 | PL-12 | US only; for demo |
| PL-15 | Price comparison across apps | Compare basket on 3 apps | Grofers/Insta compare apps | none public; scraping violates ToS | XL | 3 | 4 | PL-12 | Mostly infeasible |
| PL-16 | Pantry inventory with expiry | Track items, quantities and best-before dates | Pantry Check, NoWaste, Fridgely | DynamoDB | M | 4 | 3 | pantry photo | Data entry fatigue |
| PL-17 | Expiry push alerts | "Use the spinach today" alerts | NoWaste, Too Good To Go | SNS/Pinpoint/Web Push | M | 3 | 3 | PL-16 | none |
| PL-18 | Smart reorder | Predict when ghee/rice will run out and suggest reorder | Amazon Subscribe & Save, Alexa | EventBridge + simple stats | M | 3 | 3 | PL-16 | none |
| PL-19 | Waste tracker | Log what was binned and see trend | Too Good To Go, Olio | DynamoDB + QuickSight | M | 2 | 3 | PL-16 | none |
| PL-20 | Group cooking scale for 100+ | Mid-day meal/langar scaling with vessel sizes and manpower plan | Akshaya Patra, community kitchens | auto scale + rules | L | 3 | 5 | auto scale | Salt/spice do not scale linearly; warn |
| PL-21 | Pot and pan size scaler | Pick your vessel; scale for volume and recompute heat time | Instant Pot calculators | Rule table | M | 3 | 3 | auto scale | none |
| PL-22 | Parallel multi-dish choreography | Optimiser that schedules 3 dishes on 2 burners | SideChef, Cook with Grace, Tovala | Bedrock + constraint solver | L | 4 | 5 | cook together, timeline | Hard problem |
| PL-23 | Guest list and diet profiles | Guests with allergies and diets drive the menu | Whisk, Mealime | DynamoDB | M | 3 | 3 | swaps | Privacy |
| PL-24 | Invitations and RSVPs | Send festival invites with menu | Evite, Partiful | SES / WhatsApp | M | 2 | 3 | festival plan | none |
| PL-25 | Potluck coordinator | Guests claim dishes, avoid duplicates | Partiful, SignUpGenius | DynamoDB | M | 2 | 3 | PL-23 | none |
| PL-26 | Cooking-day weather and power outage fallback | Gas/induction switch based on a power-cut warning | Local news | OpenWeather | S | 1 | 2 | UN-16 | none |
| PL-27 | Travel meal plan | Packing and travel foods (thepla, podi) | Packing apps | Bedrock | S | 2 | 2 | library | none |
| PL-28 | Tiffin box planner | Kids/office tiffin plans with packability tags | Archana's Kitchen tiffin | Bedrock | S | 3 | 3 | PL-01 | none |
| PL-29 | Calendar push (Google Calendar OAuth) | Create events directly in Google Calendar with reminders | Google Calendar API | OAuth (sensitive scope) | M | 4 | 4 | .ics | Verification process |
| PL-30 | Outlook / Microsoft 365 calendar push | Same for Outlook | MS Graph | OAuth | M | 2 | 2 | PL-29 | none |
| PL-31 | SMS reminders for prep-ahead | SMS to phone with soak/ferment reminders | Pinpoint, Twilio, SNS | SNS SMS (India DLT registration) | M | 3 | 3 | reminders | DLT template registration in India |
| PL-32 | WhatsApp reminders | Template-based reminders via WhatsApp | WhatsApp Cloud API | End User Messaging Social or Meta Cloud API | L | 4 | 4 | reminders | Template approval; per-message fee |
| PL-33 | Apple Reminders / Todoist / Trello cards | Create prep tasks as cards | Trello, Todoist | REST OAuth | M | 2 | 2 | reminders | none |
| PL-34 | Home delivery chef/meal kit handoff | Offer curated spice-kits to buy for a recipe | Kitchen Stories, HelloFresh, Masala box | Affiliate or partner API | L | 3 | 3 | shopping | Partnerships |
| PL-35 | Menu cost vs guests "party budget" | Total cost for 40 guests | Eventbrite budgets | calc | S | 2 | 3 | PL-09 | none |
| PL-36 | Seasonal market/mandi planner | Which veg is cheap this week | Agmarknet | data.gov.in API | M | 2 | 3 | UN-15 | Data availability |

### CK - Cooking assistance (40)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| CK-01 | Wake word hands-free ("Hey Paati") | On-device wake word so no tap is needed | Alexa, Google Assistant, Porcupine | Picovoice Porcupine (web) or browser SpeechRecognition | M | 4 | 5 | sous-chef agent | Always-on mic privacy; noise in kitchen |
| CK-02 | Barge-in voice interruptions | User can interrupt Polly mid-sentence | Alexa, Google Duplex | Nova Sonic / Bedrock realtime or Lex | L | 4 | 5 | Polly, sous-chef | Latency |
| CK-03 | Speech-to-speech sous chef | Realtime voice conversation with Nova Sonic | Nova Sonic, OpenAI Realtime | Bedrock Nova Sonic bidirectional streaming | L | 5 | 5 | sous-chef | Region availability; Tamil support unclear |
| CK-04 | Doneness photo check | "Is it done?" photo compared with Paati's reference frame | June oven, Tovala, Whisk | Bedrock vision | M | 5 | 5 | frames, step pictures | Never safety critical; confidence |
| CK-05 | Camera-based whistle/boil detection | Phone mic or camera detects pressure cooker whistles, boil, sizzle | Meater, Soundbites | Browser audio FFT + small model | M | 4 | 5 | whistle counter | Noisy |
| CK-06 | Smart scale integration | Bluetooth kitchen scale reads grams live to measure by eye vs grams | Drop, Acaia, Perfect Drink | Web Bluetooth | M | 4 | 4 | g/ml | Web Bluetooth only Chrome/Android |
| CK-07 | Probe thermometer integration | Meater/ThermoPro temperature feed triggers steps | Meater, ThermoWorks | BLE/Cloud API | L | 3 | 3 | timers | Vendor APIs closed |
| CK-08 | Mistake rescue | "Too salty, fix it" gives checked rescue steps | Reddit r/AskCulinary, ChefSteps | Bedrock + knowledge | S | 5 | 5 | sous-chef | Reasoned advice; disclose |
| CK-09 | Technique explainer clips | Short clip from Paati's video or a library of techniques for each term | Kitchen Stories, Tasty | Clip from video | S | 4 | 4 | evidence clips | none |
| CK-10 | Step timers by voice | "Set 10 minutes for the dal" with naming | Alexa timers | existing timers | S | 4 | 3 | timers | Exists partly |
| CK-11 | Multiple named timers dashboard | Several timers with colours and alarms | Alexa, Google | UI | S | 3 | 3 | timers | none |
| CK-12 | Substitute during cooking | "I'm out of curd" returns a rescue now | Samsung Food Assistant | Bedrock | S | 4 | 4 | swaps | none |
| CK-13 | Voice ingredient check-off | Say "got it" to tick off items | Alexa Shopping List | Speech | S | 3 | 3 | shopping | none |
| CK-14 | Read ingredients aloud before cooking | Mise en place walk-through | Cookidoo | Polly | S | 3 | 3 | read-aloud | none |
| CK-15 | Mise en place checker with camera | Photo of the counter verifies prep is ready | June, Whisk | Bedrock vision | M | 3 | 4 | pantry vision | none |
| CK-16 | Remote cook-along with Paati on live video | Paati joins a call and cooks while family follows with timestamped captions | Zoom/Chime, FaceTime SharePlay | Chime SDK Meetings + IVS | XL | 5 | 5 | live recording, cook together | Cost; network; consent |
| CK-17 | Async "ask Paati" voice notes | Questions are sent to Paati who replies by voice note, mapped to a step | WhatsApp, Voxer | SNS + S3 + Transcribe | M | 5 | 5 | Ask-Paati | Paati must reply |
| CK-18 | AI Paati answers from her evidence | Agent answers using only her transcript, flags "she never said" | Bedrock Knowledge Bases, Kendra | Bedrock KB + S3 Vectors | M | 5 | 5 | evidence-linked, follower chat | Hallucination; Guardrails grounding checks |
| CK-19 | Cooking-session recorder for the learner | The follower records their own cook, and Andaaz compares to Paati's | Whisk, Strava-like | Bedrock vision | L | 4 | 5 | doneness check | Privacy |
| CK-20 | Step-by-step cooking with smart-oven presets | Send temp/time to June/Tovala/Samsung | SmartThings, June | SmartThings API | XL | 2 | 4 | appliance conversion | Brand-locked |
| CK-21 | Smart induction/IoT stove control | Set an induction heat level and timer via IoT | Home Connect, SmartThings | IoT Core + vendor | XL | 2 | 4 | CK-20 | Safety; cert |
| CK-22 | Home Assistant integration | Expose timers and prompts to Home Assistant via custom component | Home Assistant Mealie integration | Webhook/REST | M | 2 | 3 | API | Niche |
| CK-23 | Alexa skill "Andaaz" | Voice skill reading steps and handling timers | Alexa Cooking skills | Alexa Skills Kit | L | 3 | 4 | sous-chef | Certification; Tamil locale |
| CK-24 | Google Assistant/Gemini actions | Recipe actions | Google Home | Actions deprecated; use Gemini extensions | L | 1 | 2 | n/a | Platform risk |
| CK-25 | Sound design cues | Distinct sounds for steps, timers, mistakes | Cookidoo, Duolingo | Audio assets | S | 2 | 3 | timers | none |
| CK-26 | Do-not-disturb during cooking | Silence notifications and keep screen on | Apple Focus | Web | S | 2 | 2 | wake lock | none |
| CK-27 | Gesture control (wave to next) | Camera detects wave to advance when hands are messy | Samsung Food hand gestures, Google Soli | MediaPipe in browser | M | 3 | 5 | cook-along | Camera permission |
| CK-28 | Smartwatch timers and haptics | Wrist haptic for timers and steps | Apple Watch, Wear OS | Native wrapper | XL | 2 | 3 | timers | Native app |
| CK-29 | Pressure-cooker whistle suggestion by cooker size | Learn user's cooker (3L/5L) and adapt whistles | Instant Pot app | DynamoDB | S | 3 | 3 | UN-17 | none |
| CK-30 | Safety timers for food | Rice-left-out reminders, reheating temp prompts | FoodKeeper, ServSafe | rules | S | 3 | 3 | UN-35 | none |
| CK-31 | Burn/fire safety alert | Detect smoke sound or burning smell prompts | Nest Protect | Mic classifier | L | 2 | 3 | CK-05 | False alarms |
| CK-32 | Kitchen noise-robust ASR | Use Transcribe custom vocabulary for Indian cooking terms | Transcribe custom vocab | Transcribe CustomVocabulary | S | 4 | 3 | speech channel | none |
| CK-33 | Pause-and-resume cooking session | Persist state across devices | Cookidoo | DynamoDB | S | 3 | 3 | cook-along | none |
| CK-34 | Two-device mode | Phone near stove, tablet shows steps | Cookidoo, Alexa | WebSocket | M | 2 | 3 | cook together | none |
| CK-35 | Crew task assigner | Assign tasks like chopping to family members and ping them | Cooking with a crew | WebSocket/AppSync | M | 3 | 4 | crew | none |
| CK-36 | Cook-along with a timer-sync for friends in different cities | Synchronised live cook-along rooms | Zoom, Cookpad Live | AppSync/WebSockets | L | 4 | 5 | cook together | none |
| CK-37 | Taste and adjust loop | User tastes at the end of step; agent asks and adjusts salt/acid | Chef AI | Bedrock | S | 4 | 4 | sous-chef | none |
| CK-38 | Plating and photo guidance | Photo tips for sharing the final dish | Instagram, Tasty | Bedrock vision | S | 2 | 3 | IN-08 | none |
| CK-39 | Cooking log and diary | Auto-log each cook with date, notes, photos | Paprika, Whisk | DynamoDB | S | 3 | 3 | feedback | none |
| CK-40 | Pressure/oil safety with kids nearby | Safe-task assignment for kids | Safety guides | rules | S | 2 | 3 | OU-11 | none |

### FA - Family, social and legacy (30)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| FA-01 | Family tree of recipes | Graph of who taught whom, lineage lines | Ancestry, Heirloom, FamilySearch | Neptune or DynamoDB graph | L | 4 | 5 | library, attributions | Needs relationship data |
| FA-02 | Story behind the dish | Paati tells the story; captured as audio-text memory | StoryWorth, Remento | Transcribe + Bedrock | M | 5 | 5 | speech channel | none |
| FA-03 | Photo and voice memories | Attach old photos and voice notes to recipes | Heirloom, Remento | S3 | M | 4 | 5 | FA-02 | Consent |
| FA-04 | Kids' scrapbook | Child-added drawings and "first time I cooked" | Heirloom, Storyworth | S3 | S | 2 | 4 | FA-03 | Minors' data |
| FA-05 | Comment threads per step | Family comments on steps with photos | Cookpad, Tasty Community | AppSync | M | 3 | 3 | crew, follower chat | Moderation |
| FA-06 | Versions by family branch | "Ours vs Maami's" fork with diffs | Git for recipes, Recipe Keeper | DynamoDB versions | M | 3 | 4 | edits over original | none |
| FA-07 | Legacy mode | Dedicated archive of an elder with timeline, voice and every recipe | StoryWorth, HereAfter AI | S3 + archive | L | 5 | 5 | library | Ethics; post-death access policy |
| FA-08 | Grandparents' voice interactive | Chat with a voice avatar of Paati built on her real recorded words | HereAfter AI, StoryFile | Bedrock KB + Polly | XL | 5 | 5 | CK-18 | Consent; grief ethics |
| FA-09 | Gifting a recipe | Send a recipe card/cookbook as a gift with a message | Heritage Makers, Etsy | SES + OU-02 | M | 3 | 4 | OU-01 | none |
| FA-10 | Anniversary and birthday nudges | "Cook Paati's payasam on her birthday" | Facebook memories | EventBridge | S | 3 | 4 | calendar | none |
| FA-11 | Recipe of the day from family | Daily push of a family recipe | Duolingo, Nest | SNS | S | 2 | 3 | library | none |
| FA-12 | Attribution and credit lines | Every recipe credits cook, translator, editor | Mealie | DynamoDB | S | 3 | 3 | provenance | none |
| FA-13 | Contributors invite flow | Invite relatives to add their recipes via link | Heirloom, Recipe Keeper | Cognito + SES | M | 4 | 3 | PF-01 | none |
| FA-14 | Family group roles | Admin, cook, viewer, kid | Cookpad Families | Cognito groups | M | 3 | 3 | PF-01 | none |
| FA-15 | Family chat on a recipe | Group chat alongside the recipe | Cookpad, WhatsApp | AppSync | M | 2 | 3 | FA-05 | none |
| FA-16 | Cooking date with a distant relative | Schedule a video cook with a grandparent | Zoom | calendar + Chime | M | 3 | 5 | CK-16 | none |
| FA-17 | Recipe lineage timeline | Timeline from great-grandmother through today | Ancestry | UI | M | 3 | 4 | FA-01 | none |
| FA-18 | Memorial recipes | A page to honour someone with recipes, stories, photos | Remento | S3 | S | 3 | 4 | FA-07 | Sensitive |
| FA-19 | Wedding/recipe gift registry | Collect recipes from guests for the couple | Zola, Heirloom | forms | S | 2 | 3 | FA-13 | none |
| FA-20 | Collaborative translation | Family helps correct Tamil terms | Duolingo community, Wikipedia | UI | M | 3 | 3 | UN-11 | Moderation |
| FA-21 | Voice signatures | Paati signs off every recipe with "Saapadu ready" etc. | Alexa | Polly or clip | S | 2 | 4 | FA-02 | none |
| FA-22 | Family map of dishes by region | Map of where each recipe originates | Google Maps | Amazon Location Service | M | 3 | 4 | FA-01 | none |
| FA-23 | Heritage "taste passport" | Gamified collection of dishes cooked from each family branch | Duolingo, Strava | DynamoDB | M | 2 | 4 | library | none |
| FA-24 | Family newsletter | Monthly email with a recipe, story, photo | Substack | SES | S | 2 | 3 | FA-11 | none |
| FA-25 | Elder-friendly onboarding (assisted capture) | A younger relative starts the session on Paati's behalf | StoryWorth | UX | S | 3 | 3 | upload flow | none |
| FA-26 | Dementia reminiscence mode | Familiar recipes with voice and photo prompts | Dementia apps | UX | M | 3 | 4 | UN-10 | Clinical input |
| FA-27 | Public family page share cards | Beautiful open-graph previews | Notion | CloudFront | S | 2 | 3 | OU-03 | none |
| FA-28 | Co-author with Paati via voice replies | She replies by voice to correct the draft | Voxer | WhatsApp | M | 4 | 5 | CK-17 | none |
| FA-29 | Archive backup for generations | Offline "legacy bundle" zip with media and text | Heirloom | S3 | S | 3 | 3 | export | none |
| FA-30 | Genealogy import (GEDCOM) | Import relatives from a GEDCOM file | Ancestry, FamilySearch | parser | M | 2 | 3 | FA-01 | none |

### LE - Learning (12)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| LE-01 | Skills trainer | Learn tempering, rolling, dosa spreading with scored practice | Duolingo, Kitchen Stories School | Bedrock + vision | L | 3 | 4 | doneness check | none |
| LE-02 | Cooking quizzes | Short quizzes from a recipe's cues | Duolingo | Bedrock | S | 2 | 3 | cues | none |
| LE-03 | Cuisine lessons by region | Micro-courses by region | Masterclass, Skillshare | content | L | 2 | 3 | library | Content effort |
| LE-04 | Learn the language of the kitchen | Tamil/Hindi cooking words with audio | Duolingo | Polly, TTS | M | 3 | 4 | UN-28 | none |
| LE-05 | Streaks and badges | Cook-along streaks | Duolingo, Strava | DynamoDB | S | 2 | 3 | CK-39 | Gamification fatigue |
| LE-06 | Taste memory journaling | Rate and describe flavour to train taste | Vivino | UI | S | 1 | 2 | CK-39 | none |
| LE-07 | Spice-level preferences | Learn spice tolerance per person | Spotify taste | DynamoDB | S | 3 | 3 | feedback | none |
| LE-08 | Mastery levels for dishes | Track attempts and improve | Duolingo | DynamoDB | S | 2 | 3 | CK-39 | none |
| LE-09 | Teach-back mode | User explains the recipe; Andaaz checks understanding | Feynman apps | Bedrock | M | 2 | 3 | sous-chef | none |
| LE-10 | Practice with timed mini-challenges | Kids' practice tasks | Khan Academy Kids | UI | S | 2 | 2 | OU-11 | none |
| LE-11 | Culinary school/class mode | Teachers share a recipe with a class | Google Classroom | Classroom API | M | 2 | 2 | PF-02 | none |
| LE-12 | Cooking contests within family | Photo contest of a dish | Instagram | UI | S | 2 | 3 | FA-05 | none |

### PF - Platform (30)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| PF-01 | Accounts with Cognito | Sign-in via phone OTP, Google, Apple | Cognito, Firebase Auth | Cognito User Pools + SNS SMS | M | 5 | 2 | library | India SMS DLT; Cognito SMS sandbox |
| PF-02 | Family groups/workspaces | Shared library with invites | Cookpad, Plan to Eat | Cognito groups + DynamoDB | M | 4 | 3 | PF-01 | none |
| PF-03 | Offline-first PWA | Cook-along works with no internet (saved recipe, timers, cached audio) | Paprika, Mela | Service worker + IndexedDB | M | 5 | 4 | cook-along | Cache size |
| PF-04 | Native wrappers | Capacitor iOS/Android wrapper for push, BLE, mic | Capacitor, Expo | Capacitor | L | 3 | 3 | PWA | Store review |
| PF-05 | Home-screen widgets | Next meal/timer widget | iOS widgets, Samsung | native | XL | 2 | 3 | PF-04 | Native |
| PF-06 | Push notifications | Web Push and SNS mobile push | OneSignal | SNS / Pinpoint / Web Push | M | 4 | 3 | reminders | iOS needs installed PWA |
| PF-07 | i18n for 10+ Indian languages | UI in Tamil, Hindi, Telugu, Kannada, Malayalam, Marathi, Bengali, Gujarati, Punjabi, Odia | Cookpad India, Google | Translate + human review | L | 5 | 4 | languages | Fonts; quality |
| PF-08 | Voice-first UI language switch | Say "Tamil mode" | Alexa | Speech | S | 3 | 3 | PF-07 | none |
| PF-09 | Privacy consent manager | Per-use consent for face/voice, revoke and delete | Heirloom, GDPR tools | DynamoDB + S3 lifecycle | M | 5 | 3 | consent | DPDP Act 2023 compliance |
| PF-10 | Data export and delete (one tap) | Download everything, delete everything | GDPR/DPDP | Lambda + S3 | M | 5 | 2 | PF-09 | DPDP |
| PF-11 | Analytics and cost dashboard | Per-job Bedrock cost, user usage | QuickSight, CloudWatch | CloudWatch + QuickSight | M | 3 | 3 | cache, jobs | none |
| PF-12 | Rate limits and quotas per user | Fair usage and budget caps | API Gateway usage plans | API Gateway/WAF | S | 4 | 2 | PF-01 | none |
| PF-13 | Search with Kendra/OpenSearch | Search recipes by "that sour rasam Paati made" | Mealie search, Whisk | OpenSearch Serverless / Bedrock KB | M | 4 | 4 | library | Cost of OpenSearch Serverless minimum |
| PF-14 | Semantic search with S3 Vectors | Embeddings-based search by meaning, multilingual | Pinecone alternative | S3 Vectors + Titan Embeddings v2 | M | 4 | 4 | library | Newer service; limits |
| PF-15 | Recommendations with Personalize | Suggest recipes based on cooking history | Netflix-style | Personalize | L | 2 | 3 | PF-01 | Needs data volume |
| PF-16 | Step Functions workflow orchestration | Pipeline as a state machine with retries and visibility | AWS best practice | Step Functions | M | 3 | 2 | pipeline | none |
| PF-17 | Bedrock AgentCore runtime | Host sous-chef agent with memory, identity, observability | Bedrock AgentCore | AgentCore Runtime/Memory/Gateway | L | 4 | 4 | sous-chef | Newer service; cost |
| PF-18 | MCP server for the UI | Expose app actions as an MCP so any assistant can drive it | MCP, Home Assistant MCP | MCP server via AgentCore Gateway | M | 4 | 5 | sous-chef tools | Auth |
| PF-19 | Bedrock Guardrails | Contextual grounding, PII filtering, denied topics | Bedrock Guardrails | Guardrails | S | 4 | 3 | rule-based guardrail | Latency |
| PF-20 | Event bus for integrations | EventBridge events like recipe_ready triggers webhooks | Zapier, IFTTT | EventBridge | M | 3 | 2 | jobs | none |
| PF-21 | Zapier/IFTTT/Make triggers | Public triggers and actions | Zapier | Webhook | M | 3 | 3 | PF-20 | Review |
| PF-22 | Public API and API keys | Developers can read recipes | Spoonacular, Mealie API | API Gateway | M | 3 | 3 | PF-01 | none |
| PF-23 | Amazon Location Service | Find nearest kirana/spice store | Google Maps | Location Service | M | 2 | 3 | PL-12 | none |
| PF-24 | Amazon Translate pipeline | Auto translate UI and recipes | Translate | Translate | S | 4 | 3 | PF-07 | Tamil quality good, dialects poor |
| PF-25 | Transcribe custom language models | Custom vocabulary for dishes | Transcribe | Transcribe | S | 3 | 3 | CK-32 | none |
| PF-26 | Amplify Hosting + CI/CD | Preview deployments per branch | Amplify | Amplify | S | 2 | 1 | infra | none |
| PF-27 | Feature flags and A/B | AppConfig for gradual rollouts | LaunchDarkly | AppConfig | S | 2 | 1 | PF-11 | none |
| PF-28 | Accessibility WCAG 2.2 AA | Contrast, focus, screen reader, voice | Apple | CSS | M | 4 | 3 | UI | none |
| PF-29 | Dark / night kitchen mode | Auto dark mode and red-light | Apps | CSS | S | 2 | 3 | UI | none |
| PF-30 | Multi-region and data residency | India-only data (ap-south-1) | DPDP | Config | S | 3 | 1 | infra | Bedrock model availability in Mumbai |

### TR - Trust and safety (15)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| TR-01 | Per-value confidence badges | Show which numbers are Paati-said vs estimated | Whisk nutrition flags | existing | S | 4 | 3 | confidence | exists partly |
| TR-02 | Citation viewer | Tap a value and watch the exact clip | Perplexity, Notion AI | existing | S | 4 | 5 | evidence links | exists partly |
| TR-03 | Human review queue | Family editor approves AI claims before publishing | Wikipedia, Kendra | DynamoDB | M | 3 | 3 | edits over original | none |
| TR-04 | AI disclosure labels | Label every generated picture, translation, swap | EU AI Act, Meta | UI | S | 3 | 3 | provenance | none |
| TR-05 | Allergen audit trail | Log what allergen warnings were shown | Yummly | DynamoDB | S | 2 | 2 | UN-08 | none |
| TR-06 | Guardrails for health advice | Block dosage-like medical advice | Bedrock Guardrails | Guardrails | S | 4 | 2 | PF-19 | none |
| TR-07 | Prompt-injection defence for imports | Sanitise URLs and OCR text before use | Prompt-injection research | Guardrails prompt attack filter | S | 4 | 2 | IN-05 | none |
| TR-08 | Model fallback and degrade modes | Fall back to a smaller model and say so | Omniout | Bedrock cross-region | S | 3 | 2 | pipeline | none |
| TR-09 | Watermark generated media | Mark any synthetic voice/image | C2PA | C2PA | M | 2 | 3 | OU-09 | none |
| TR-10 | Explain "why this suggestion" | Reasons for swaps | Netflix | Bedrock | S | 3 | 3 | swaps | none |
| TR-11 | Verified-by-Paati badge | Paati confirms the final recipe by voice | Chef-verified labels | S3 | S | 4 | 5 | FA-28 | none |
| TR-12 | Recipe change log | Who changed what | Wikipedia | DynamoDB | S | 2 | 2 | edits | none |
| TR-13 | Content moderation for community | Rekognition + Comprehend | Instagram | Rekognition/Comprehend | M | 2 | 2 | FA-05 | none |
| TR-14 | Kid-safe mode | Hide hot tasks from kids | Apple Screen Time | rules | S | 2 | 2 | OU-11 | none |
| TR-15 | Honest uncertainty copy | "I am not sure" when speech was unclear | Perplexity | UX | S | 4 | 3 | confidence | none |

### BZ - Business and impact (15)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| BZ-01 | Community-kitchen/NGO scaling pack | Bulk quantities, packing lists, hygiene steps | Akshaya Patra | rules | M | 3 | 4 | PL-20 | none |
| BZ-02 | Culinary heritage archive for museums | Curated public archive with provenance | Smithsonian Foodways | S3 + Archive | L | 3 | 5 | FA-07 | Rights |
| BZ-03 | Dietitian dashboard | Dietitian sees clients' meals and nutrition | Cronometer Pro, Healthify | QuickSight/React | L | 3 | 3 | UN-01 | Compliance |
| BZ-04 | Caregiver tools | Plans for elders with texture and salt limits | Caregiver apps | rules | M | 3 | 4 | UN-10 | none |
| BZ-05 | Mid-day meal scaling | Per-school meal sheets with nutrition norms | PM POSHAN | rules | L | 3 | 4 | PL-20 | Gov formats |
| BZ-06 | Home chef storefront | Sell Paati's recipes/cooking classes | Cookpad, Dishoom, Meesho | Stripe/Razorpay | XL | 3 | 3 | PF-02 | Payments; FSSAI rules |
| BZ-07 | Creator monetisation | Creators sell premium recipe packs with revenue share | Tasty, Patreon | Razorpay | XL | 3 | 3 | PF-01 | Fees |
| BZ-08 | Spice kit marketplace | Pre-measured spice kits per recipe | Pickle Haven, Masala Box | Partners | XL | 3 | 4 | PL-34 | Logistics |
| BZ-09 | Restaurant menu import | Chefs capture dishes into costed recipes | Apicbase, MarketMan | Textract | L | 2 | 2 | UN-20 | none |
| BZ-10 | Cookbook publishing for authors | Self-publish a cookbook with print on demand | Blurb | Lulu API | L | 3 | 3 | OU-02 | none |
| BZ-11 | Corporate team-building cook-alongs | Booked live sessions | Cookly, Airbnb Experiences | Chime | L | 2 | 3 | CK-36 | none |
| BZ-12 | Tourism: grandma cooking classes | Foreign tourists learn with translated Paati | Airbnb Experiences, Traveling Spoon | Translate | L | 2 | 4 | OU-30 | none |
| BZ-13 | Sponsorship by spice brands (ethical) | Brand cards with disclosure | Tasty | ads | M | 1 | 2 | PL-13 | Ethics |
| BZ-14 | Research dataset for foodways | Anonymised, consented dataset of by-eye amounts | Academia | S3 + Lake Formation | L | 2 | 4 | PF-09 | Ethics and consent |
| BZ-15 | Insurance/health-plan wellness tie-ins | Wellness partnerships | HealthifyMe | Partner | XL | 1 | 2 | UN-01 | none |

### WF - Hackathon wow factors (10)

| ID | Name | What it does | Inspired by | AWS / integration | Effort | Impact | Wow | Depends on (existing) | Risks / privacy / notes |
|---|---|---|---|---|---|---|---|---|---|
| WF-01 | Live "Paati AI" voice demo | Judge asks in Tamil, it answers from her real clip | Nova Sonic, HereAfter | Nova Sonic + KB | L | 5 | 5 | CK-18, CK-03 | Demo risk |
| WF-02 | Split-screen proof view | Recipe on left, proof video clip on right with highlighted quote | Perplexity citations | UI | S | 4 | 5 | TR-02 | none |
| WF-03 | Gram-vs-katori reveal | Show a katori filled on a scale (smart scale) and the exact grams | Drop | CK-06 | M | 3 | 5 | CK-06 | none |
| WF-04 | Doneness camera moment | Point phone at pot, Andaaz says "needs 2 more minutes" | June, Tovala | CK-04 | M | 5 | 5 | CK-04 | Risky live |
| WF-05 | Printed cookbook with QR in hand | Show a physical Paati cookbook with a working QR | Blurb | OU-01, OU-23 | L | 4 | 5 | OU-01 | Printing time |
| WF-06 | WhatsApp roundtrip | Send a voice note and get a recipe card back live | Jiny, Haptik | IN-07 | L | 5 | 5 | IN-07 | Approval |
| WF-07 | Festival menu in one tap | Pongal for 20 guests with timeline, shopping and calendar | Hebbars | PL-03 | S | 4 | 4 | PL-03 | none |
| WF-08 | Cost and carbon dashboard | AWS spend per recipe and kitchen footprint | AWS | PF-11 | S | 2 | 3 | PF-11 | none |
| WF-09 | "Before and after" Paati comparison | Paati's original vs user's rewrite diffs | Git | FA-06 | S | 3 | 3 | FA-06 | none |
| WF-10 | Lineage graph reveal | Interactive recipe family tree | Ancestry | FA-01 | L | 4 | 5 | FA-01 | data entry |

## 4. Integrations catalogue

| Service | Auth model | Cost (order of magnitude) | What it unlocks | Caveats |
|---|---|---|---|---|
| Amazon Bedrock (Claude, Nova, Titan Embeddings) | IAM | Per token; already in use | Everything LLM and vision | Model availability per region (Mumbai is limited; verify) |
| Bedrock Nova Sonic | IAM | Per audio second | Speech-to-speech sous chef (CK-03) | Language coverage; Tamil unlikely (verify) |
| Bedrock Knowledge Bases + S3 Vectors | IAM | Low storage cost, per query | Grounded Ask-Paati answers (CK-18), semantic search | S3 Vectors is newer; limits (verify) |
| Bedrock AgentCore | IAM | Per runtime second and gateway calls | Hosted agent, memory, MCP gateway (PF-17/18) | Newer service; region support |
| Bedrock Guardrails | IAM | Per text unit | Contextual grounding, PII, prompt-attack filters | Extra latency |
| Amazon Textract | IAM | Per page | Printed recipe cards, receipts (AnalyzeExpense) | Weak on handwriting and Indic scripts; use Bedrock vision for those |
| Amazon Transcribe | IAM | Per minute | ta-IN, hi-IN, en-IN, language ID, custom vocabulary | Code-mixed speech accuracy |
| Amazon Translate | IAM | Per character | UI and recipe translation, custom terminology | Dialects, cooking terms need a glossary |
| Amazon Polly | IAM | Per character | en-IN, hi-IN voices (exists) | No Tamil; Brand Voice is a managed project |
| Google Cloud TTS / Azure Neural TTS | API key / service account | Per character | Tamil and other Indic voices | A second cloud and a second data processor |
| SNS / End User Messaging (Pinpoint SMS) | IAM | Per SMS | OTP, prep reminders (PL-31) | India requires DLT registration of sender and templates; slow |
| End User Messaging Social / WhatsApp Cloud API | Meta Business verification, WABA | Per conversation/template message | WhatsApp intake and reminders (IN-07, PL-32) | Business verification and template approval take days; since 15 Jan 2026 the Business API bars general-purpose AI assistants, but narrow business use (a recipe service sending notifications/support) is still allowed. Design as a task bot, not an open chatbot; verify the policy text |
| SES | IAM | Cheap | Email-in recipes, newsletters, invites | Sandbox exit; sender reputation |
| Cognito | OAuth/OTP | Free tier then per MAU | Accounts, groups, Google and Apple sign-in | SMS OTP needs SNS and DLT in India |
| API Gateway + WAF | IAM / keys | Low | Rate limits, public API | none |
| EventBridge / Step Functions | IAM | Low | Reminders, workflows, retries | none |
| AppSync | IAM / Cognito | Low | Realtime comments, crew, live cook-along | none |
| OpenSearch Serverless | IAM | High minimum (a few hundred USD per month; verify) | Full-text and vector search | Expensive for a hackathon; prefer S3 Vectors |
| Kendra / Q Business | IAM | High | Enterprise search | Not worth it for this scale |
| Rekognition | IAM | Per image | Moderation, face search for photo tagging | Face data is sensitive; avoid |
| Comprehend | IAM | Per unit | Entity and PII detection | Little Indian-language support |
| Location Service | IAM | Per request | Nearby stores, family map | none |
| IoT Core | Certificates | Low | Smart-appliance bridge | Needs hardware vendors |
| Chime SDK / IVS | IAM | Per attendee minute | Remote cook-along with Paati (CK-16) | Cost and network quality |
| MediaConvert | IAM | Per output minute | Highlight reels, step clips | Slower than ffmpeg in Lambda for short clips |
| Personalize / Forecast | IAM | Moderate | Recommendations, reorder forecasts | Needs data volume; skip for now |
| QuickSight / CloudWatch | IAM | Per user | Cost and usage dashboards | none |
| Lex / Connect | IAM | Per request | Phone-call Paati helpline | Telephony in India has regulations |
| Amplify Hosting / CloudFront | IAM | Low | Hosting, public cookbook sites | none |
| Google Calendar API | OAuth (sensitive scope verification) | Free | Direct events with reminders | Unverified apps limited to 100 users |
| Microsoft Graph | OAuth | Free | Outlook calendar | Tenant admin consent in orgs |
| Notion API | OAuth | Free | Export to pages and databases | Rate limits (about 3 req/s) |
| Todoist / Trello / Bring! | OAuth / partner | Free | Shopping and prep tasks | Bring! partner access by request |
| Google Drive / Dropbox | OAuth | Free | Backups and exports | Verification for restricted scopes |
| Open Food Facts | Open (no key) | Free | Barcodes, ingredients, allergens | Indian brand coverage patchy |
| USDA FoodData Central | API key | Free | Nutrition fallback | US foods; use IFCT for Indian |
| IFCT 2017 (NIN Hyderabad) | Book/dataset | Free (licence check) | Indian food composition | Needs digitising; check redistribution terms |
| Agmarknet / data.gov.in | API key | Free | Mandi prices | Coverage and freshness vary |
| OpenWeather / Open-Meteo | Key / open | Free tier | Fermentation and weather menus | none |
| Wikimedia Commons (exists) | Open | Free | Reference pictures | Attribution |
| Spoonacular / Edamam | API key | Paid tiers | Nutrition, recipe API, wine | Cost; terms on caching |
| Instacart Developer Platform | Partner key | Free for partners | US cart handoff | US only; irrelevant in India |
| Blinkit / Zepto / Swiggy Instamart / BigBasket | None public | n/a | Deep-link search only | No public ordering API; scraping violates ToS (verify per partner) |
| Zomato / Swiggy ordering | None public | n/a | n/a | Do not plan around them |
| Instagram / YouTube | oEmbed / Data API | Free quota | Metadata, captions of own videos | Downloading others' videos or scraping violates ToS; ask users to upload files |
| Telegram Bot API | Bot token | Free | Easy bot channel | Smaller reach in India |
| Alexa Skills Kit | Amazon dev account | Free | Voice skill | Certification; Tamil locale limited |
| Home Assistant / SmartThings | Webhook / OAuth | Free | Smart-home hooks | Niche audience |
| Lulu Print API / Blurb | API key | Per book | Print-on-demand cookbook | Shipping to India; currency |
| Razorpay / Stripe | Keys | Per transaction | Payments for marketplace | KYC; FSSAI if selling food |
| Zapier / Make / IFTTT | Webhooks | Free tiers | No-code automations | Review process |
| Picovoice Porcupine | Access key | Free personal tier | Wake word in the browser | Commercial licence |
| MediaPipe (Google) | Open | Free | In-browser gesture and pose | Camera permission |
| Web Bluetooth | Browser | Free | Smart scales, probes | Chrome/Android only |
| ElevenLabs | API key | Per character | Voice cloning of Paati | Consent and ethics; separate data processor |

## 5. Polish list (UX, design, trust, quality)

| # | Item | Notes |
|---|---|---|
| PO-01 | First-run onboarding in three screens (what Andaaz does, record or upload, trust) | Skip button; language choice first |
| PO-02 | Language picker at the very first screen with native names (Tamil, Hindi, English, more later) | Remember per user |
| PO-03 | Sample Paati recipe pre-loaded so the app is never empty | Clearly labelled demo |
| PO-04 | Warm empty states with a single action (library, pantry, plan, feedback) | Illustrations from the user's own frames |
| PO-05 | Friendly error states with a retry and a plain reason | Never show stack traces or codes alone |
| PO-06 | Upload progress that names stages ("Listening", "Watching", "Checking") | Already partly built |
| PO-07 | Resume an interrupted upload | Chunked upload with retry |
| PO-08 | Skeleton loaders instead of spinners | Per card |
| PO-09 | Optimistic UI for ticking items and timers | Roll back on error |
| PO-10 | Pull-to-refresh on mobile lists | none |
| PO-11 | Consistent design tokens (colour, radius, spacing, type scale) | Single source |
| PO-12 | A warm brand palette (turmeric, indigo, kolam-inspired motifs) | Avoid generic SaaS look |
| PO-13 | Tamil/Devanagari-ready typography (Noto Sans Tamil/Devanagari, correct line height) | Test with long words |
| PO-14 | Real logo and favicon, app icon, splash screen | PWA manifest |
| PO-15 | Dark mode and night-kitchen mode | prefers-color-scheme |
| PO-16 | Large-print and high-contrast toggle | OU-12 |
| PO-17 | Reduced-motion respect | Media query |
| PO-18 | Motion: step card slide, timer ring, subtle confetti on finishing a dish | Keep under 300 ms |
| PO-19 | Haptics on timers and step change (where supported) | Vibration API |
| PO-20 | Sound design: gentle bell for timer, pressure-cooker tone for whistle count, soft click for steps | Mute switch |
| PO-21 | Microcopy in Paati's voice ("Add a pinch, not a handful") | Review by native speakers |
| PO-22 | Tone guide for errors and confirmations | One page |
| PO-23 | Tooltips for cooking terms (tadka, kootu) with audio | UN-28 |
| PO-24 | Evidence preview on hover/tap: quote, time, thumbnail | Perplexity-style |
| PO-25 | Confidence shown as simple labels ("Paati said", "Looks like", "Estimated") not numbers | Colour plus icon, not colour alone |
| PO-26 | Always-visible "AI helped" disclosure with a link to how | TR-04 |
| PO-27 | Consent screen in plain language before recording faces/voices | Revocable |
| PO-28 | Share cards with good Open Graph images | OU-04 |
| PO-29 | Print stylesheet: one page per recipe, QR code, no navigation | Already partly built |
| PO-30 | Print preview with font size slider | none |
| PO-31 | Keyboard navigation and visible focus rings everywhere | WCAG 2.2 |
| PO-32 | Screen-reader labels, live regions for timers | Test with TalkBack/VoiceOver |
| PO-33 | Touch targets at least 44 px, thumb-reach bottom bar in cook mode | Messy hands |
| PO-34 | Cook mode: one step per screen, big text, tap anywhere to advance | none |
| PO-35 | Cook mode keeps screen awake and shows a battery warning | Wake lock exists |
| PO-36 | Offline banner and queued actions | PF-03 |
| PO-37 | Performance budget: first view under 2 s on 4G, lazy-load video | Lighthouse in CI |
| PO-38 | Video thumbnails and poster frames | Avoid loading full video |
| PO-39 | Image compression and responsive images | none |
| PO-40 | Caching of translations, Polly audio and frames | Cost control |
| PO-41 | Undo for destructive actions (delete recipe, reject proposal) | Toast with undo |
| PO-42 | Confirmation for irreversible exports/deletes | none |
| PO-43 | Search with typo tolerance and transliteration (ghee/nei/neyyi) | PF-14 |
| PO-44 | Recently cooked and favourites shelf | CK-39 |
| PO-45 | Recipe cover image chosen from best frame, editable | Existing frames |
| PO-46 | Consistent units toggle (household / grams / both) remembered | Already partly built |
| PO-47 | Scale control with common presets (2, 4, 8, 20 people) | none |
| PO-48 | Ingredient checklist that survives reload | LocalStorage |
| PO-49 | Timeline visual (Gantt-like) with colour per dish | Existing timeline |
| PO-50 | Notifications settings with quiet hours | PF-06 |
| PO-51 | Accessible colour pairs checked automatically | Axe in CI |
| PO-52 | Meaningful page titles and deep links to a recipe step | Shareable "step 6" link |
| PO-53 | Settings page: language, units, diet, allergens, cooker size, appliances | One place |
| PO-54 | Allergen chips visible on every recipe | none |
| PO-55 | Trust page: how Andaaz checks, what it cannot do, privacy | Plain language |
| PO-56 | Feedback widget ("this step is wrong") on every step | Feeds proposals |
| PO-57 | Visible job status page and ETA | Already partly built |
| PO-58 | Graceful degrade when Bedrock is throttled (queue, tell the user) | TR-08 |
| PO-59 | Demo-mode ribbon that cannot be missed | Already exists |
| PO-60 | Version stamp and "what's new" sheet | CHANGELOG |
| PO-61 | Keyboard shortcuts on desktop cook mode | Arrow keys |
| PO-62 | Voice feedback earcons when the agent hears you (listening, thinking) | Avoid silent waits |
| PO-63 | Tamil/Hindi numerals option (optional) | Preference |
| PO-64 | Copy-to-clipboard buttons with toast | none |
| PO-65 | Smooth transitions between dish tabs in multi-dish mode | none |
| PO-66 | Tablet two-column layout (steps left, video right) | Responsive |
| PO-67 | Lazy "explain this step" popover instead of long paragraphs | Concise text |
| PO-68 | Delightful loading messages ("Soaking the dal...") | Local flavour |
| PO-69 | Cookie-free analytics with an opt-out | Privacy |
| PO-70 | Automated screenshot tests for key screens in en/hi/ta | Catch layout breaks |

## 6. Bundles and a rough build order

| Order | Bundle | Idea IDs | Why this order |
|---|---|---|---|
| 1 | **Trust and polish core** | PO list, TR-01, TR-02, TR-04, TR-11, TR-15, WF-02, PF-19 | Cheap, raises perceived quality for every demo; builds on the evidence-linked steps |
| 2 | **Share and WhatsApp-lite** | OU-04, OU-23, OU-26, OU-29, IN-04, IN-14, IN-29 | Shareable cards and QR need no approvals; WhatsApp sharing without the Business API |
| 3 | **Festival Mode** | PL-03, PL-04, PL-05, PL-06, UN-05, UN-06, PL-10, PL-12, PL-29, UN-19 | Builds on festival picker and timeline; strong cultural fit |
| 4 | **Cook assist 2.0** | CK-08, CK-12, CK-37, CK-09, CK-04, CK-05, CK-17, CK-18, CK-32, CK-01, UN-17 | The "alive" feeling; mistake rescue and doneness are the most memorable |
| 5 | **Health and diet lens** | UN-01, UN-02, UN-03, UN-04, UN-07, UN-08, UN-13, UN-14, UN-35 | Needs the IFCT table; keep disclaimers |
| 6 | **Family Legacy Cookbook** | FA-02, FA-03, FA-07, FA-12, FA-01, OU-01, OU-02, OU-03, OU-08, FA-29, FA-18 | The emotional core of the project; print and website are high-impact |
| 7 | **Accounts and platform** | PF-01, PF-02, PF-03, PF-09, PF-10, PF-12, PF-13, PF-14, PF-18, PF-17 | Needed for family sharing and for any real deployment; MCP satisfies the "expose the UI" request |
| 8 | **WhatsApp-first Paati** | IN-07, IN-06, CK-17, FA-28, PL-32, IN-23 | Needs Meta business verification; start the approval process early and build Telegram as a fallback |
| 9 | **Languages and voice** | PF-07, PF-24, UN-11, UN-28, OU-10, OU-30, CK-02, CK-03 | Broadens reach; Tamil voice needs a second cloud |
| 10 | **Kitchen Hardware** | CK-06, CK-07, CK-14, CK-20, CK-22, CK-23, OU-14, CK-27 | Platform-specific and brand-locked; do a scale and a display demo only |
| 11 | **Pantry and commerce** | IN-10, IN-11, IN-12, PL-16, PL-17, PL-18, PL-07, PL-11, PL-13, BZ-08 | Quick-commerce has no public APIs; stay with deep links and affiliate |
| 12 | **Marketplace and impact** | BZ-01 to BZ-15, PL-20, FA-16, CK-16, CK-36 | Largest scope; choose one (community kitchen scaling is the cheapest) |

Rough effort of the whole catalogue: well beyond a team's quarter; treat it as a menu.

## 7. Top 25 picks

Method: (impact x wow) / effort (S=1, M=2, L=3, XL=5), then I removed items that mostly already exist (timers by voice, citations, confidence badges) and promoted items that unlock a bundle.

| Rank | ID | Pick | Why |
|---|---|---|---|
| 1 | CK-08 | Mistake rescue ("too salty, fix it") | Small prompt plus rules, instantly useful and demo-able |
| 2 | OU-04 | WhatsApp-ready recipe card image | One Lambda, shared everywhere with no approvals |
| 3 | OU-23 | QR on printed cards linking to Paati's clip | Ties print to video, tiny effort |
| 4 | IN-06 | Voice-only dictation | Reuses the speech channel; helps elders without camera |
| 5 | CK-04 | "Is it done?" photo check against Paati's frame | The strongest "AI that watches" demo; needs honest confidence |
| 6 | CK-18 | Ask-Paati answers grounded in her evidence | Core promise of the product; Guardrails grounding |
| 7 | CK-17 | Async voice-note questions to Paati | Closes the loop with the real cook |
| 8 | OU-01 | Family cookbook PDF | Emotional and visible deliverable, reuses frames |
| 9 | OU-08 | Paati's own voice in audio recipes | Real recorded voice, no cloning risk |
| 10 | FA-02 | Story behind the dish | A question prompt turns recipes into legacy |
| 11 | IN-01 | Handwritten card OCR | Real families have cards; Bedrock vision handles Indic scripts better than Textract |
| 12 | UN-05 | Jain mode | Common filter in India; mostly rules and swaps |
| 13 | UN-06 | Fasting / vrat mode | Very Indian, high wow with festival bundle |
| 14 | PL-03 | Festival menu wizard in one tap | Reuses planner and timeline |
| 15 | UN-19 | Batter fermentation predictor | Weather-aware; delightful for idli/dosa |
| 16 | UN-01 | Nutrition per serving (IFCT) | Expected by users; needs dataset prep |
| 17 | UN-03 | Diabetic-friendly variant | High value, strong disclaimer needed |
| 18 | UN-11 | Regional ingredient names across languages | Reduces confusion between families |
| 19 | PL-12 | Quick-commerce deep links | Cheap; the honest alternative to ordering APIs |
| 20 | PL-07 | Leftover transformer | Reuses pantry and recipe matching |
| 21 | CK-37 | Taste-and-adjust loop | A conversational loop that feels intelligent |
| 22 | PF-18 | MCP server exposing app actions | Meets the owner's request to expose UI as tools; unlocks assistants |
| 23 | PF-03 | Offline-first PWA | Kitchens have bad connectivity; real reliability gain |
| 24 | TR-11 | Verified-by-Paati badge | Cheap trust signal on top of voice reply |
| 25 | PF-09 | Consent and delete everything | Required for faces and voices; DPDP-aligned |

Honorable mentions: CK-03 (Nova Sonic voice, if Tamil/Hindi are supported), FA-01 (family tree), CK-16 (live cook-along with Paati), IN-07 (WhatsApp intake, blocked on approval).

## 8. Hard, paid or policy-limited items (read before choosing)

- WhatsApp Business API: needs Meta business verification and template approval. Since Jan 2026 the terms bar general-purpose AI assistants; a narrow, task-specific recipe service is reportedly still allowed, but Meta keeps discretion. Plan Telegram as a fallback.
- Quick-commerce (Blinkit, Zepto, Instamart, BigBasket) and Swiggy/Zomato have no public ordering APIs; deep links and affiliate programmes only. Price comparison would require scraping, which breaches terms.
- Instagram and YouTube: use oEmbed/captions or user-uploaded files; do not scrape or download others' videos.
- Voice cloning (OU-09, FA-08): require written consent from Paati and a plan for after her passing.
- Medical-adjacent features (UN-02, UN-03, UN-09, UN-10): disclaimers, no dosage advice, guardrails.
- India SMS needs DLT registration (days to weeks).
- Tamil TTS is not available in Polly; a second provider is required.
- Smart appliances are brand-locked; only a scale (Web Bluetooth) and a display are realistic demos.
- OpenSearch Serverless has a high minimum cost; prefer S3 Vectors or DynamoDB scan at this scale.
- Google OAuth sensitive scopes (Calendar, Drive) need verification for more than 100 users.
- Everything in this file is unbuilt and untested; effort estimates are rough.
