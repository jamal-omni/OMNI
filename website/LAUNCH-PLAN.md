# OMNI product and growth plan

Status: 1 January 2027. The site is a public product-information and demo experience, not a production AI service or signed installer. RC5 is a development candidate; the Microsoft Store identity and certification are still required. No paid service or channel posting has been authorized.

## Product positioning
**OMNI — your desktop, your AI.** A Windows-first personal assistant with useful built-in local actions, optional local push-to-record speech, and individually chosen cloud AI providers. Highlight transparent permission boundaries, inspectable MIT-licensed source, and evidence from real checks. Neither provider names nor similarity to existing products implies endorsement or equivalence.

The reference [Jarvis Desktop](https://www.jarvisdesktop.com/) presents an interactive HUD, live widget claims, onboarding, screenshots, pricing and documentation; its [pricing page](https://www.jarvisdesktop.com/pricing) offers subscriptions. OMNI can distinguish itself by making the no-account local path useful and the optional API path explicit, not by claiming untested features or copying its identity. It does not currently match that product's advertised smart-home, workshop, connector or autonomous-computer functionality.

### Product priority
1. Finish RC5 and validate Windows GUI, offline quick actions, keyboard, privacy/storage, denied/silent/live opt-in microphone, API availability and safe draft handling; use mock requests or explicitly consented test keys.
2. Build a real Microsoft Store MSIX with verified product identity; run WACK, clean install/start/uninstall and safe update tests. Store signing is for the package; public RC4/RC5 standalone unsigned downloads remain unapproved.
3. Polish with user-selectable workflows (summarize pasted text, draft without sending, local time/calculator/notes); keep cloud results as text and restrict actions to audited tools. Clearly separate proposed from implemented.
4. After genuine adoption, evaluate additional integrations using official APIs, clear permissions and revocation; no third-party executable plugins or automatic credential discovery.

## Search optimization
Target relevant intent, not raw keyword volume:
- AI desktop assistant for Windows / Windows personal AI assistant
- Windows voice assistant / click-first assistant for PC
- multi-model AI assistant / Gemini Claude Grok OpenAI desktop app
- bring your own API key / BYOK AI assistant
- privacy-first / local-first Windows tools (not “offline generative AI”)

The site includes semantic HTML, unique page titles/descriptions, internal navigation, canonical URLs, mobile CSS, image alt text, Open Graph metadata, a real sitemap and robots.txt, distinct helpful pages, and descriptive Website/WebPage structured data. No fabricated SoftwareApplication review scores, fake testimonials, keyword-stuffed pages, paid backlinks or doorway pages. The public HTTPS origin is https://omni-desktop-assistant.engr-ameena-3056.chatgpt.site/. Verify actual unauthenticated crawling and HTTP headers; a public audience alone does not guarantee indexing. Use a verified owner-controlled domain later if advantageous; update all canonical/sitemap/share URLs together. [Google Search Essentials](https://developers.google.com/search/docs/essentials), [SEO starter](https://developers.google.com/search/docs/fundamentals/seo-starter-guide), [spam policies](https://developers.google.com/search/docs/essentials/spam-policies), and [software application structured data](https://developers.google.com/search/docs/appearance/structured-data/software-app).

### Publish and measure
- Google Search Console: verify ownership of the actual public URL/domain using supported method, submit sitemap, URL Inspection; inspect indexing, query impressions, clicks and Core Web Vitals. Verification/account access is not yet present; rankings and timelines cannot be guaranteed.
- Before outreach: actual certified Store recipient install, no-typing first experience, clear troubleshooting and legitimate privacy policy; capture 1366×768+ genuine Store listing screenshot and short demo without private information.
- Week 1 after release: recruit a small set of real voluntary testers through relevant existing communities; post once per permitted venue with authentic screen capture and clear limitations; no paid promotion, bulk messages, fake reviews, download manipulation or review incentives.
- Weeks 2–4: publish one useful how-to per genuine task (local quick actions, model selection and costs, permission review, first Windows install). Write about actual tested capabilities. Invite optional honest review separately from bug reports.
- Measure official Store page views, install attempts, success/aborts, first launches, version and market. Use anonymous aggregate reporting (no app telemetry SDK necessary); tiny samples are qualitative, not statistically conclusive.
- Diagnose: views without installs → inspect trust, install requirements and listing; successful installs with poor first-run completion → fix onboarding, availability and permissions; successful use → prioritize repeat workflows. Avoid promises of top rankings or viral growth.
- Social draft for certified launch only: “OMNI is an independent open-source Windows assistant that gives you useful local tools without an AI account and lets you choose optional AI providers. Try two quick actions and tell us what worked, what didn't, and what you'd change. [Verified Store link].” Do not send before actual safe installed candidate and owner-approved public distribution.

## Earning strategy (hypotheses, not offers)
| Path | Proposal | Gate |
|---|---|---|
| Community | Free MIT-licensed local baseline + optional user-owned API credentials | Real tested distribution and maintainable support |
| Workflow pack | Test a one-time 9–15 USD range for genuinely useful new convenience tools, not existing MIT rights | Real user interviews, feature validation, cost and terms |
| Pro | Test optional 5–9 USD/month only if recurring support or workflow value exists | Retention/value, merchant setup, privacy, refund and tax review |
| Managed AI | Metered, budget-capped credits; no unlimited subsidy | Provider terms, abuse defenses, secured billing/backend, verified costs |

Prices are experiments in USD, not live subscriptions or income promises. Provider API fees are separate in BYOK; user supplies account/config. Preserve MIT notices and distribution rights for already MIT-licensed code. API keys must never be bundled. Consumer subscriptions don't automatically include other providers' API access. [OpenAI API billing](https://help.openai.com/en/articles/9039756-managing-billing-for-chatgpt-and-the-api-platform), [Anthropic separate API billing](https://support.claude.com/en/articles/9876003-why-is-claude-api-usage-billed-separately-from-my-paid-claude-plan), [Gemini API setup](https://ai.google.dev/gemini-api/docs/get-started).

For future managed services, contribution per paying user = collected net price minus payment fees, taxes borne by merchant, provider token charges, hosting, refunds, and allocated support. Model base/high usage scenarios and hard limits before setting rates. Verify regional merchant eligibility and Store policies at launch; no checkout until owner approves exact payment terms and account. [Microsoft Store policies](https://learn.microsoft.com/en-us/windows/apps/publish/store-policies). GitHub Pages is for project documentation rather than primarily commercial checkout/SaaS; the standalone site can host product information, with any real commerce hosted compliantly later. [GitHub Pages limits](https://docs.github.com/en/pages/getting-started-with-github-pages/github-pages-limits).

## Deliverable
Public product site contains an explicitly labeled interactive browser demonstration, actual RC4 and RC5 screenshots, provider page section, release status, guide, trust center, proposed pricing and privacy. Demo makes no AI, mic, device-control or payment request. No raw keys/data collected. GitHub site source is reproducible with Python 3 and Node checks; use static `dist/` and update the canonical URL if deployed elsewhere. The proposed RC5 source, native CI, and signed distribution must be distinguished in any release announcement.
