# UwUChat splash / landing redesign spec

Status: design only. No code changed.
Date basis: inspected 2026-10-31 tree.
Product authority: `/home/joe/Projects/airunner/projects/uwuchat/LOCAL_ARCHITECTURE.md`
(owner-approved direction 2026-10-31).
Implementation inspected: `projects/uwuchat/client` overlay, built/served
through production client `/home/joe/Projects/airunner/client`
(`vite.config.ts` project overlay: `projects/uwuchat/client` outside
`client/` tree; `vitest.config.ts` includes the same overlay).

Owner complaint addressed: the page is built around a companion pitch and
a chat showcase — in effect, a conversation with an uwu as the product
argument. That framing is removed. The replacement page says what the
software is, where it runs, what it costs, and what Capsize does not do.
Nothing else.

---

## 1. What the current splash does wrong

Cited by file. "Wrong" means: contradicts `LOCAL_ARCHITECTURE.md`,
contradicts owner voice (plain, blunt, short declaratives; labels name
the thing; no marketing formulas), or breaks a stated Capsize
constraint (square corners, no purple/indigo gradients, no gradient
headline text, no centered eyebrow-pill hero, no 3-card icon grid, no
emoji icons, `prefers-reduced-motion` respected).

### 1.1 It sells a hosted subscription companion. The product is local and free.

- `components/landing/landingData.ts:29-61` — `getTiers()` hard-codes
  `$5` / `$9.99` / `$25`, message caps, `highlight`, "Most popular"
  badge. `LOCAL_ARCHITECTURE.md:11-12`: "Free of charge. No
  subscriptions, tiers, quotas for sale, credits, or paid features."
  Every tier card is a false product statement today.
- `i18n/en.json` `landing.tiers.*` — heading "Simple pricing",
  subheading "Cancel any time.", caps "9,000 messages / month",
  "21,000 messages / month". There is nothing to cancel in local
  software. A fourth tier (`devoted`, "1,500 messages / month",
  "Everything in Companion") exists in i18n and is not even rendered —
  dead copy that still ships in every locale payload.
- `components/landing/LandingPage.tsx:10,20-21` and
  `LandingHero.tsx:26-27` — every call to action routes to `/register`
  or `/login`. `LOCAL_ARCHITECTURE.md:27-28`: uwuchat.com "does not host
  chat"; `:47` local account mode needs no Capsize account. "Create
  your account" as the primary action teaches the wrong mental model
  on the first screen.

### 1.2 The hero argument is a relationship, not the software

- `i18n/en.json` `landing.hero.title_line1/2`: "The AI that actually /
  remembers you." `landing.hero.subtitle`: "Most AI forgets everything
  after one chat. UwUchat doesn't — build a companion that remembers
  you and grows with every conversation." This is the
  owner-and-uwu conversation framing in copy form: the product is
  presented as someone who knows you. It also uses the rejected
  formula shape (competitors forget; we remember).
- `LandingPage.tsx:17` — full-width showcase
  `<img src="/chat-screenshot.png" alt="UwUchat conversation screenshot">`
  immediately under the hero. The page's first evidence is a chat
  transcript. Worse, the file does not exist:
  `client/public/` contains only `manifest.webmanifest`,
  `service-worker.js`, and icons — no `chat-screenshot.png`. The
  showcase is a broken image (or a prod-only asset nobody can audit
  from source).
- `i18n/en.json` `landing.features.moods`: "Feels alive" / "Your UwU's
  mood shifts naturally…". `landing.cta.subheading`: "start a
  conversation with someone who remembers it." Software is not
  "someone". Owner voice does not do this.

### 1.3 Claims the local architecture does not make, or makes differently

- `landing.features.privacy.desc`: "encrypted at rest with a key unique
  to your account — a database breach exposes nothing readable."
  That describes a hosted database. The local contract is different
  and stronger in one way, weaker in another: keys are derived on the
  user's device only, and losing the unlock secret plus recovery key
  loses history (`LOCAL_ARCHITECTURE.md:50-52,56-58`). The current
  copy hides the loss case the architecture says to state "plainly".
- `landing.features.web_browse.desc`: "browse the web in real time for
  current news" — stated as unconditional. In the local node this is
  a user-enabled worker with user tokens, not a cloud feature
  (`LOCAL_ARCHITECTURE.md:36-38`). Unqualified, it overclaims.
- Nothing on the page says the load-bearing facts: it runs on your
  computer; Capsize does not run your model; OpenRouter is your key
  and the provider sees that conversation (`:59-61`); social is Nostr
  keys and your relays (`:70-74`); no kill switch (`:73-74`). The
  page omits the actual product.

### 1.4 Structure is the template the constraints ban

- `LandingPage.tsx:18-19` — two consecutive icon-card grids
  (`FEATURES` ×6, `CREATOR_DIMENSIONS` ×4), each card
  icon + title + one-line desc, with per-card `hue`
  (`landingData.ts:17,66-100`: purple/blue/green/pink/orange/teal).
  This is the banned icon-grid cliche, twice. The second grid
  ("Build your UwU from scratch": personality types incl. "tsundere
  and kuudere", species, hometown) sells character-doll
  customisation as a headline feature.
- `LandingHero.tsx:22` — eyebrow credit line `CAPSIZE / UWUCHAT`
  above an 84px two-line headline with a coloured second line
  (`LandingPage.module.css:7-8`). Not a pill, but the same
  eyebrow + big-slogan hero grammar.
- `LandingPage.module.css:28,30,34` — `linear-gradient` card and CTA
  fills; `:3,15` radial-gradient scene washes; `:8` headline second
  line in accent colour (flat colour, not gradient text — noted as
  the milder sibling of the banned treatment).
  `components/layout/PublicShell.module.css:11` — gradient page
  background; `:37,51` — `border-radius: 2px`. Capsize corners are
  square (owner decision 2026-10-03). 2px is not square.
- Icon set is decorative, not labelling: `Sparkles`, `Heart`,
  `Infinity`, `Drama` (`landingData.ts:1`). They name nothing.

### 1.5 What is already right and must not regress

- `LandingHero.tsx:11-17,30-32` — `prefers-reduced-motion` initialises
  paused state, listens for changes, exposes a pause/resume button
  with `aria-pressed`. Keep this behaviour pattern in any replacement.
- `LandingPage.module.css:46` — reduced-motion kills transitions/
  animations page-wide; `:11,33` buttons already `border-radius: 0`;
  `:37` visible `focus-visible` outline. Keep.
- `PublicShell.tsx` — plain nav (brand, language, GitHub), footer with
  Terms/Privacy/Data request. Labels name the destination. Keep the
  shell; fix its CSS (1.4).
- i18n discipline: all landing copy goes through `t("landing.*")`
  (`LandingPage.tsx`, `landingData.ts`). Keep; replace keys, not the
  mechanism.

---

## 2. New page structure, section by section

One page. Left-aligned. No hero image, no chat screenshot, no card
grids, no pricing. Reading order is the argument order:
what it is → where it runs → what Capsize does not do → social →
get it → limits. Max text width ~68ch for body copy. Square corners
everywhere (`border-radius: 0`, no exceptions). Flat colours only;
no gradients on text, cards, or section fills. Section separation by
1px rules and space, not boxes.

| # | Section | Job | Form |
|---|---------|-----|------|
| 0 | Nav (PublicShell, existing) | Orientation | Brand left; GitHub, Docs, Download right. No Sign in button in nav for the public site shape. |
| 1 | Title block | Name the thing | `h1` "UwUChat" + 2–3 short sentences. No eyebrow, no slogan, no scene canvas behind text. Two buttons: Download, Read the docs. Download is disabled-with-reason until §5 evidence exists. |
| 2 | What it is / what it is not | Kill the hosted-companion model in 20 seconds | Two plain lists under two plain headings. No icons. |
| 3 | How it runs | The only technical section that matters pre-download | Two rows (On your computer / With your OpenRouter key), each: what runs where, who sees the conversation. Definition-list or table, not cards. |
| 4 | Your data | State the loss case plainly | Short paragraphs. Keys on device. No telemetry claim only once the inventory test exists (§5); until then, wording in §3 is the limited version. |
| 5 | Social | Nostr without hype | Short paragraphs + 3–4 line list (your keys, your relays, chronological feed, block/mute is local). |
| 6 | Get it | One action | Download button(s) per OS when artifacts exist; until then, source link + status line. Donations line under it, plainly labelled. No pricing table. |
| 7 | Limits | What it does not do (yet) | Bulleted, honest: license pending, Phase 2 items named as not shipped. This section replaces the feature grid's job. |
| 8 | Footer (PublicShell, existing) | Legal + source | GitHub, Terms, Privacy, Data request, copyright. Unchanged links. |

Motion: none by default. If the Capsize scene canvas is retained at
all, it moves out of the title block, renders a static first frame
under `prefers-reduced-motion`, and keeps the existing pause control.
Recommendation: remove it from this page (§4). A download page does
not need a shader.

Responsive: single column under 760px (existing breakpoint in
`LandingPage.module.css:38` can stay). Buttons full-width only if
they already are in shared primitives; do not invent new behaviour.

---

## 3. Exact copy

Owner voice: short declarative sentences. Labels name the thing.
No hashtags, no emojis, no arrows in button text, no "not just X but
Y", no benefit claims without a mechanism. British/US spelling follows
existing `en.json` (US). Product name: `UwUChat` in headings,
`UwUChat` in sentences (current copy mixes "UwUchat"/"UwUChat" —
pick one; `LOCAL_ARCHITECTURE.md` uses `UwUChat`).

Copy below is final-wording, keyed for direct drop into
`i18n/en.json` under a new `landing.*` tree (§4). Lines marked
`[gated]` ship only when §5 evidence lands; the ungated fallback is
given next to each.

### Nav (additions to PublicShell usage)

- Download
- Docs
- GitHub  *(exists)*

### 1 — Title block

**H1:** `UwUChat`

**Body:**
> UwUChat is local software for talking to AI characters you create.
> It runs on your computer. It is free.
> Capsize does not run your model and does not see your chats.

**Primary button:** `Download`
**Secondary button:** `Read the docs`

**Status line under buttons (until artifacts ship):**
> Downloads are not published yet. The source is on GitHub.

`[gated, replaces status line]`
> Windows, macOS, and Linux builds are below. Each build is signed.

### 2 — What it is / what it is not

**Heading:** `What it is`

- Software you install on your own computer.
- Characters you create, with memory stored on your computer.
- A local model on your hardware, or a cloud model through your own OpenRouter key.
- Social posting through Nostr, with keys you hold.

**Heading:** `What it is not`

- Not a hosted chat service. This site does not run your chats.
- Not a subscription. There are no tiers and no message caps for sale.
- Not an account you can lose. There is no central kill switch for your local data.

### 3 — How it runs

**Heading:** `How it runs`

**Row label:** `On your computer`
> UwUChat serves its interface from your machine and stores its data there. A local model runs on your hardware. Only your machine sees the conversation.

**Row label:** `With your OpenRouter key`
> You can use a cloud model through OpenRouter instead. You supply the key. You pay OpenRouter. OpenRouter's provider sees that conversation. UwUChat does not switch you from local to cloud on its own.

### 4 — Your data

**Heading:** `Your data`

> Your chats and keys stay on your device. Encryption keys are derived on your device.
> If you lose both your unlock secret and your recovery key, your encrypted history is gone. Nobody can recover it for you. That includes us.
> Everything exports. Your data is not locked to this software.

`[gated — add only with network-inventory test evidence]`
> UwUChat sends no telemetry. It does not phone home.

### 5 — Social

**Heading:** `Social`

> Social features use Nostr. Your identity is a key pair on your device. The private key does not leave your device.
> You choose your relays. You can run your own.
> Posts are signed. The feed is in time order. There is no ranking algorithm.
> Blocking and muting happen on your device. Nobody can delete your local data from a server, because there is no server copy to delete.

### 6 — Get it

**Heading:** `Get it`

> UwUChat is free. Development is funded by donations.

**Button:** `Download for Windows` / `Download for macOS` / `Download for Linux` `[gated per-OS]`
**Link:** `Source code on GitHub`
**Link:** `Donate`

**Ungated fallback (ship this now):**
> Installable builds are not published yet. You can read the source and follow the project on GitHub.

### 7 — Limits

**Heading:** `Limits`

- The open-source license is not final. Do not rely on one until it is published with the source.
- ActivityPub support is planned. It is not in the current build.
- Encrypted person-to-person rooms are planned on Matrix. They are not in the current build.
- A local model needs hardware that can run it. Requirements will be listed with the downloads. `[gated: link the requirements page when measured]`

### Footer

Unchanged: copyright, GitHub, Terms, Privacy, Data request
(`publicNav.*` keys already exist).

### Copy explicitly deleted (do not rephrase, remove)

"AI that actually remembers you", "Meet your first UwU", "Feels
alive", "More than a chatbot", "Build your UwU from scratch",
"Simple pricing", "Most popular", all tier names/prices/caps,
"start a conversation with someone who remembers it", species/
archetype marketing list. Character creation detail (personality,
voice, backstory) belongs in docs, written as instructions, not on
this page as selling points.

---

## 4. Components and files: keep, change, remove

Paths relative to `/home/joe/Projects/airunner/projects/uwuchat/client`
unless stated. Production build wiring in `/home/joe/Projects/airunner/client`
(`vite-plugin-project-root`, `vite-plugin-project-assets`,
`vite-plugin-meta`) is **unchanged** — the overlay path is the same;
only overlay files change.

### Keep (mechanism unchanged)

| File | Why |
|------|-----|
| `components/layout/PublicShell.tsx` | Nav/footer shell; labels already name destinations. Add Download/Docs links (§3). |
| `App.tsx` route (`HomeRoute` → `LandingPage`) | Routing is not the problem. `/login`, `/register` routes stay for the node UI; the public page just stops funnelling to them. |
| `i18n/index.ts` + locale files mechanism | Replace `landing.*` keys; keep fallback behaviour for untranslated locales. |
| Reduced-motion pattern in `LandingHero.tsx:11-17` | Reuse verbatim if any animated element survives. |
| `LandingPage.module.css:37,46` focus outline + reduced-motion reset | Carry into the new stylesheet. |

### Change

| File | Change |
|------|--------|
| `components/landing/LandingPage.tsx` | Rewrite as §2 sections 1–7. Drop `LandingHero`, showcase `<img>`, both grids, tiers, CTA banner. Buttons: Download / Read the docs. No `/register` navigation from this page. |
| `components/landing/LandingPage.module.css` | New flat styles: no gradients, `border-radius: 0` everywhere, rule-separated sections, 68ch body measure. Delete `.scene`, `.hero::after`, showcase, grid/tier global overrides (`:15-36`). |
| `i18n/en.json` (`landing.*`) | Replace whole `landing` object with §3 keys. Suggested keys: `landing.title`, `landing.intro`, `landing.download`, `landing.docs`, `landing.status_unpublished`, `landing.what.{heading,is[],is_not[]}`, `landing.runs.{heading,local_label,local,cloud_label,cloud}`, `landing.data.{heading,body[]}`, `landing.social.{heading,body[]}`, `landing.get.{heading,body,source,donate,unpublished}`, `landing.limits.{heading,items[]}`. |
| `i18n/{de,es,id,ja,ko,pt}.json` | Delete stale `landing.*` so fallback shows English rather than the old sales copy in translation. Retranslate from §3 later; half-old marketing copy is worse than English fallback. |
| `components/layout/PublicShell.module.css` | `border-radius: 2px` → `0` (`:37,51`); replace gradient background (`:11`) with a flat colour token already used elsewhere in the file. |

### Remove (from this page; not necessarily from the app)

| File / thing | Disposition |
|------|-------------|
| `components/landing/LandingHero.tsx` | Delete once `LandingPage` no longer imports it. Its reduced-motion hook logic moves only if a canvas survives elsewhere. |
| `components/landing/landingData.ts` | Delete. `getTiers/getFeatures/getCreatorDimensions` have no consumer in the new structure. This also drops the `lucide-react` decorative icon imports from the landing bundle. |
| `components/brand/CapsizeScene.tsx` + `useCapsizeScene.ts` + `shader-*.js` (landing usage) | Remove from landing import graph. Keep files only if another surface uses them — grep before deleting; do not delete blind. |
| `/chat-screenshot.png` reference | Remove the `<img>`. Do not add the missing file. If docs later need a screenshot, it goes in docs with alt text that describes the UI, not a persona conversation. |
| `landing.tiers.devoted.*` i18n block | Already dead; deleted with the `landing.*` replacement. |
| Global `landing-*` class styles | Wherever defined outside `LandingPage.module.css` (referenced via `:global(...)`), remove in the same change so no orphan styles ship. |

Out of scope, flag only: `LoginPage`/`RegisterPage` copy and the
`WelcomeScreen` presumably repeat the hosted-companion framing.
They serve the node UI, not this page. Separate ticket.

---

## 5. What must wait for shipping evidence

Per `LOCAL_ARCHITECTURE.md:92`: "No public claim ships ahead of its
evidence." Each item: the claim, the evidence, and the exact ungated
wording already in §3 until then.

| Claim | Evidence required | Until then |
|-------|-------------------|------------|
| "Open source" + license name | Owner decision 2026-11-29: Apache-2.0 (uwuchat `LICENSE` + `LICENSING.md`); companion MIT. | §7 line 1 may name Apache-2.0 once the public repo exists. Note: production `client/package.json` says `"license": "MIT"` for the AI Runner client package — do not import that into UwUChat copy. |
| Download buttons per OS | Signed artifacts + SBOM from the release pipeline (`:89-91`), published checksums, canary promotion. | §1/§6 fallback: "Downloads are not published yet." Buttons disabled or absent — never link to unbuilt artifacts. |
| Hardware requirements for local models | Measured minimums on stated hardware (model sizes, RAM/VRAM), recorded with the release. | §7: no numbers. Do not guess "any modern PC". |
| "No telemetry / no phone-home" | The network-destination inventory test (`:62-63`) passing in CI for the shipped build. | Omit the sentence (§4 gated line). "Data stays on your device" for storage is supportable; the network claim is not, until the test exists. |
| OpenRouter flow wording ("stored in OS keyring", `:83-84`) | Shipped keyring storage on each OS, verified in staging smoke (`:90`). | §3 copy says "You supply the key" only. Add storage detail after it ships. |
| Nostr social as present-tense fact | Relay publish/read + key linking shipped; optional Capsize relay (`:31-32`) live if named. | If social is not in the first build, §5 heading becomes `Social (planned)` and verbs go future tense. Decide at build-freeze, not at copy time. |
| Encryption-at-rest strength claims | Shipped key derivation with no server DEK cache and no plaintext fallback (`:56-58`), plus security scan in pipeline. | §4 states key location and the loss case only — no "bank-grade", no algorithm names. |
| Screenshots of the actual local node UI | A build a stranger can install, screens captured from it. | No image on the page. The current missing `chat-screenshot.png` must not be "fixed" by supplying a mock. |
| Donations link target | Published donation addresses owned by the project, verified on the donations page. | "funded by donations" sentence may ship; the Donate link waits. |

Also unresolved at spec time (needs an owner answer, not evidence):
whether `uwuchat.com` (public site shape, `LOCAL_ARCHITECTURE.md:27-28`)
and the node's unauthenticated root route are the same page or two
builds of it. This spec is written for the public site. If the same
component serves the local node's first run, §6 (Get it) is replaced
by a setup link and §3 keys split accordingly. The §1–§5, §7 copy
works for both.

---

## Acceptance checks for whoever implements this

1. `grep -ri "pricing\|tier\|messages / month\|remembers you\|feels alive" client/i18n/*.json` returns nothing under `landing.*`.
2. No `border-radius` value other than `0` in landing + PublicShell CSS; no `gradient(` in landing CSS.
3. No `<img>` in `LandingPage`; no reference to `chat-screenshot.png`.
4. `/register` is not linked from `LandingPage`.
5. With `prefers-reduced-motion: reduce`, nothing on the page animates (DevTools emulation; existing CSS reset + no canvas).
6. Every §5 gated sentence is absent from `en.json` until its evidence row closes.
