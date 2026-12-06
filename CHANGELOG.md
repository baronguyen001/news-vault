# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and this project adheres to
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- LLM fallback chain extended: AI Hub -> Ollama -> Codex -> agy (Antigravity, sandboxed) -> Claude Haiku. Env switches `NEWSVAULT_AGY_FALLBACK`, `NEWSVAULT_HAIKU_FALLBACK` (default on); each tier disables itself for the process on quota exhaustion.

## [0.11.3] - 2026-08-11

### Fixed
- **A dead Gemini safety net can no longer look healthy.** On 2026-08-11 the shared key was
  verified permanently disabled: Gemini returned `400` with `API_KEY_INVALID` and *"API key not
  valid"* in the body. The old code logged only the status, retried that known-dead key for every
  day, and kept the operator's summary clean whenever AI Hub happened to write the brief.

  Gemini now reads the response body before classifying a failure, recognizes only its explicit
  invalid-key and `403 PERMISSION_DENIED` signals, logs the provider message once, and skips the
  provider for the rest of that process. The existing run summary now carries the Vietnamese
  warning that the safety net is gone, so the Telegram line reports the condition even while the
  primary provider remains healthy; transient statuses, network errors, malformed responses, and
  refusal handling continue on their previous paths.

## [0.11.2] - 2026-08-10

### Fixed
- **A model refusal is no longer accepted as a brief — and no longer cached forever.** The
  page for 2026-08-09 opened with the same sentence five times: *"Không có mục tin nào được
  cung cấp để tóm tắt."* The input was fine, and that is the whole point: the day had **92
  articles**, `_brief_items` cut exactly **12 items**, and `brief_prompt` produced a
  **5,220-character** prompt containing all of them. The model got the data and refused
  anyway — a transient failure, since 08-08 and 08-10 both went through the same hub and came
  back with real bullets.

  What turned a one-off model hiccup into a permanent defect was everything downstream.
  `_clean_bullets` only asked "is it a non-empty string?", so a refusal sentence passed as a
  real brief. `_brief_for` then cached it with `"source": "aihub"`, and because a cache entry
  existed, every later build read the garbage back instead of regenerating it. The build's own
  health line stayed clean too: it warns when `source not in LLM_SOURCES`, and this garbage was
  labelled `aihub`.

  New `brief.looks_like_refusal()` — pure, offline-testable — rejects two shapes: every bullet
  identical (a real brief never repeats one sentence five times), and refusal phrases covering
  **half or more** of the bullets. Half rather than any: the model sometimes writes four good
  bullets then adds one stray line, and throwing the brief away over a single line costs more
  than it saves.

  The gate sits on both LLM paths. The hub path returns `None` rather than a `BriefResult`, so
  a refusal still falls through to Gemini instead of eating the safety net. The Gemini path
  degrades to the deterministic fallback with `error="refusal"`, distinguishable from a network
  or status failure.

  `_brief_for` checks on **read** as well as on write. Checking only the write path would have
  left the poisoned 2026-08-09 entry on disk to be served forever unless somebody deleted the
  file by hand; checking the read path means the next build regenerates it by itself. Verified
  against the real cache: the bad entry was detected, regenerated through the hub into five
  genuine bullets about that day, and rewritten — with all 125 cached days re-audited and none
  left bad.

## [0.10.0] - 2026-08-07

### Added
- **"Nhớ thiết bị này" — unlock once and stay unlocked.** The password lived in
  `sessionStorage`, which dies with the tab, so coming back tomorrow meant typing it again.
  Ticking the box on the gate now keeps the reader in across a full browser restart. What is
  stored is the **derived AES key, never the password**: `crypto.subtle.deriveKey` returns it
  non-extractable, and a non-extractable `CryptoKey` is structured-cloneable, so IndexedDB can
  hold the key itself. It decrypts this site and cannot be read back off the disk as text — so
  a shared password is not exposed by a device that was lent out. Opt-in, off by default, and a
  "Quên thiết bị này" button in the topbar undoes it. The offer is hidden entirely when the
  browser has no IndexedDB to keep it in, rather than ticking a box that silently does nothing.
  `newsvault/assets/unlock-store.js`, 10 tests; verified end to end in a real browser across
  three separate browser processes.
- The stored key is pinned to a fingerprint of the site's PBKDF2 salt and iteration count.
  Rebuild with a new salt and every stored key is instantly useless, so the mismatch is
  detected and the dead key deleted rather than left to fail on every visit forever.

### Fixed
- **Reading an article no longer rebuilds the page.** `markRead` emitted the generic `"change"`
  event that saving an article emits, and the `"change"` handler re-renders the whole card
  list. On a phone a card is marked read merely by scrolling past it — so scrolling a day page
  tore the list down and rebuilt it once per card, re-fetching every thumbnail and closing any
  open dialog on the way. Measured on a real Pixel-emulated page: scrolling a 94-card day
  triggered **20 teardowns and 1,880 destroyed DOM nodes**; it is now 0 and 0. `markRead` emits
  its own `"read"` event and the page dims that one card. `newsvault/assets/user.js`, 13 tests.
- **A template edit reached the home page and none of the 120 day pages.** The incremental
  build hashed the payload only, so changing `page.html.j2` changed no hash, every page was
  judged current and the run reported "0 days built, 120 unchanged" — exit 0, nothing written,
  site silently stale. The freshness key now includes a digest of the HTML shell, so editing a
  template invalidates the whole archive. Search shards are excluded: they are encrypted JSON
  with no page around them, and rebuilding them on a markup tweak would rewrite every byte of
  `docs/idx`. `newsvault/tests/test_build_state.py` — the first tests `build.py` has ever had.
- **The nightly job never ran the orphan pruner.** `scripts/prune_orphans.py` shipped in 0.9.0
  but nothing called it, so the stale pages it exists to remove kept accumulating. `run_daily.ps1`
  now runs it after the build and before the commit, so deletions travel in the same push. A
  failed prune logs and continues rather than withholding a good build.
- **Week pages could never be pruned.** `manifest.json` had no `weeks` key, so the pruner's
  "if I cannot see them, do not touch them" guard permanently skipped `docs/w` — deleting a
  week page is not reversible and it will not guess. The manifest now lists every live week.
  A run that did not sweep the whole archive publishes an **empty** week list rather than a
  partial one, because a partial list would mark every week outside it an orphan.
- The "forget this device" button was built into the topbar before `remembered` was set, so a
  remembered reader had no way back out. Caught by the browser test, not by reading the code.

### Changed
- Shell cache bumped to `nv-shell-v5`; `unlock-store.js` is a pre-cached shell asset.

## [0.9.0] - 2026-08-06

### Changed
- **A video's "Xem thêm" opens the same dialog an article's does.** 0.8.0 moved article summaries into
  a dialog on a fine pointer and left the 35-odd video cards below them still unfolding in place — so
  the same button, on the same page, behaved two different ways depending on which half of the page it
  sat in, and a video summary is the longer of the two. Video cards now take the identical rule: fine
  pointer opens the dialog, touch keeps the inline fold, and a collapse click never opens anything.
  The dialog borrows the card's own `.card__body` rather than a copy, so it comes home to exactly the
  place it left. `newsvault/assets/videos.js`, 16 tests.
- The card in the grid stays visually folded while its body is in the dialog — the label would
  otherwise read "Thu gọn" over a card with nothing to collapse.
- Shell cache bumped to `nv-shell-v4`; `videos.js` is a pre-cached shell asset, so without it a
  returning reader would keep being served the old file and never see any of this.

### Fixed
- Repainting the video list (the Shorts filter) while the dialog holds a video body would have left
  the dialog showing a card that no longer existed on the page. `fillVideos` now closes the dialog
  first, the way `renderResults` already did for articles.
- `__version__` still said `0.7.4` after the 0.8.0 release, so `newsvault --version` reported the
  wrong version. Bumped with `pyproject.toml` this time.

## [0.8.0] - 2026-08-05

### Changed
- **A card is no longer marked read just for being on screen.** The old rule was one
  `IntersectionObserver`: 50% visible for two seconds and the article was read — so opening a day
  page on a desktop marked the whole first screen read while the reader was still looking at the top
  of it. The signal now follows the pointer. On a fine pointer the reader must rest the mouse on a
  card for two seconds, and moving away cancels it. On a coarse pointer the card must be scrolled up
  and off the top of the viewport; leaving through the bottom — scrolling back up — never counts, and
  neither does a card that was never really on screen. `newsvault/assets/read.js`, 15 tests.
- **"Xem thêm" opens a dialog on a desktop** instead of expanding the card in place. On a
  three-column grid an inline expansion reflows every neighbour and the reader loses their place.
  Touch keeps the inline fold: one column, nothing to lose. Bulk expansion (expand-all, a text query)
  stays inline in both — forty dialogs is not a thing. The dialog borrows the card's own body node
  rather than copying it, so every listener and every search highlight travels with it, and puts it
  back exactly where it was on close. `newsvault/assets/modal.js`, 17 tests.
- A read card is no longer dimmed while the pointer is on it (`.card--read:hover`); on a fine
  pointer that is the very card the dwell timer just marked.

### Added
- **Topic colour.** Every article carries a hue drawn from its topic — a chip in the card header and
  a 7% tint plus a coloured edge on the card itself — so finance and war are distinguishable without
  reading a word. Seven hues, each with its own light and dark value. Unknown topics (the classifier
  can invent one, and video cards reuse the field for a video type) are hashed onto the same seven
  rather than falling back to grey. Video cards take the tint and the chip but keep their
  YouTube-red edge, which is how the eye separates the two kinds of card.
  `newsvault/assets/topics.js`, 10 tests.
- **A "Về mặc định" button** in the search bar, and the `c` shortcut and the command-palette entry
  now do the same thing. Query, chips, sort order and the expand-all toggle are four separate pieces
  of state, and clearing them one at a time is how a reader ends up convinced the archive has lost
  half its articles.

## [0.7.4] - 2026-08-05

### Changed
- **Every completed run now reports, not just the ones that publish.** Previously a run that found
  nothing new finished silently, so two of today's three runs said nothing at all and the job was
  indistinguishable from one that never started — the exact failure this alerting exists to catch.
  A quiet run now sends one line (`✅ Kho tin: chạy xong, không có tin mới`) plus the build summary;
  a publishing run still sends the full report. `-NoPush` stays silent, being a manual dry run.
- Every message ends with a run stamp — `🕒 14:55 · đầy đủ` — so two runs on the same day are told
  apart and a missing one is obvious.

### Added
- `-DryRunNotify` composes and logs the message without calling the network, and
  `scripts/test_notify.ps1` asserts all four outcomes — 20 checks, no Pester, no network. It runs in
  CI under `pwsh`: the script body is skipped via `NEWSVAULT_SOURCING_ONLY`, so nothing builds,
  pushes or sends.

### Fixed
- The dry-run branch used `-f` with a named placeholder (`{text}` instead of `{0}`), which throws
  `Input string was not in a correct format`. Under `ErrorActionPreference = Stop` that killed the
  run *after* a successful build. Found by running the script rather than by reading it; the
  regression is now covered by a test.

## [0.7.3] - 2026-08-05

### Fixed
- **Clustering was hiding unrelated articles.** Only a cluster's lead is rendered, so every merge
  removes a headline from the day. Measured over the whole archive, **74 articles were hidden behind
  a lead and 31 of those merged on a headline overlap below 0.25** — including two pairs with a
  Jaccard of exactly **0.00**, joined through a middleman by single-link agglomeration. Today's page
  showed 95 cards for 96 articles because two unrelated VnEconomy policy stories were folded
  together. Three changes:
  - The shared-tag bonus now applies **only above a 0.25 headline overlap** and is capped at 0.2.
    Tags here are generic (`ai`, `chính phủ`, `lạm phát`); three of them added 0.30, which cleared
    the 0.45 bar from a Jaccard of 0.16 — the tags decided the outcome, not the headlines. One pair
    shared *seven* tags, so those two would have merged whatever they said.
  - Two articles from the **same source** must now be near-identical (0.7) on headline overlap
    alone. A cluster means several outlets covering one story.
  - **Single-link chaining is gone.** `_UnionFind` merged A with C whenever some B matched both;
    each article is now compared against a cluster's leader, so every hidden article is genuinely
    similar to the card it sits behind.

  Result: 74 hidden → **43**, same-source merges 8 → **1** (a real duplicate at 0.92), merges below
  the floor 31 → **0**. Thresholds are named constants at the top of `newsvault/cluster.py`.
- `tests/test_cluster_precision.py` locks in the seven real cases this was measured against,
  including the ones that must *keep* merging.

## [0.7.2] - 2026-08-05

### Added
- **A Telegram message when the site actually updates.** After a successful push the job reports the
  newest day, its article count, the build's own summary line and a link straight to that day's page.
  It reads the published `manifest.json` rather than what the script hoped it published. Nothing is
  sent when a run finds no new content, which is the normal afternoon case.
- **Alerts on the two silent failures**: a build that exits non-zero, and a push that fails after a
  successful build. This job once sat dead for a week without anyone noticing. The password-leak
  abort also alerts, and deliberately does not name the offending file — an alert must not leak what
  the check exists to protect.
- Credentials come from `NEWSVAULT_TELEGRAM_TOKEN` and `NEWSVAULT_TELEGRAM_CHAT` in the git-ignored
  `.env`; with neither set the job logs one line and carries on, so a fresh checkout still builds.
  A failing notification never fails the run — the published site is the product.

### Fixed
- `scripts/run_daily.ps1` is now saved **UTF-8 with a BOM**. Windows PowerShell 5.1 decodes a
  BOM-less `.ps1` with the ANSI codepage, so the Vietnamese in the new messages turned into mojibake
  and the parser died on the fragments — a scheduled run would have failed before building anything.

## [0.7.1] - 2026-08-05

### Changed
- **The nightly job now runs twice**, both times Asia/Ho_Chi_Minh: **14:00**, right after
  news-hunter's 13:00 digest, so the day's articles are readable in the early afternoon instead of
  waiting for the evening; and **21:15**, after the 20:00 YouTube summariser, which is the run that
  brings in the videos.

### Fixed
- **A build with nothing new no longer produces a commit.** Every feed entry was stamped with the
  build time and `manifest.json` carried a wall-clock `generated_at`, so `feed.json`, `feed.xml` and
  `manifest.json` changed on every single run — the job committed a diff even when not one article
  had moved, and any RSS subscriber saw all sixty entries as newly published each time. Entries are
  now dated by the day they cover and the site stamp is anchored to the newest day, the same rule
  `_day_anchor` already applied to day pages. Two consecutive builds of unchanged content are now
  byte-identical, which is what makes running twice a day cost nothing.
- The nightly log was mojibake (`1 ng├áy dß╗▒ng`) because Python wrote the console codepage and
  PowerShell decoded it as something else. That log is the only record of an unattended run.

## [0.7.0] - 2026-08-05

### Fixed
- **Shorts no longer render as black rectangles.** The upstream summariser used to skip YouTube
  Shorts and now keeps them: **344 of the 802 videos in the archive are Shorts**. Their thumbnail was
  being requested from `hqdefault.jpg`, which is always 480x360, so a 9:16 clip came back pillarboxed
  — measured on real ids, the left edge pixel is `(0, 0, 0)` — and the fixed 16:9 crop then showed
  almost nothing but the black. A Short's picture now comes from `oar2.jpg`, the original-aspect
  frame, verified to exist for 20 of 20 sampled Shorts and for all 18 on the test day. The crop is
  biased to `center 32%` because the subject of a vertical video is never in the bottom third.
- **A day whose videos changed is rebuilt.** `scripts/run_daily.ps1` ran a bare `build`, which
  resolves to the newest day alone. But a video is filed under the day it was *uploaded*, so a clip
  summarised tonight can belong to last Tuesday — and that page was never rewritten, leaving the
  video invisible forever. The nightly job now passes `--backfill`; the build already hashes each
  day and skips what has not changed, so the full pass over 119 days costs about ten seconds.

### Added
- Shorts carry a **`Short` badge**, so a 45-second clip is no longer indistinguishable from a
  40-minute interview until you open it.
- A **toggle above the video list** hides them — `Ẩn 18 Short` — and remembers the choice. At 42% of
  the archive, someone here for long-form needed a way to put them aside.
- `newsvault/videos.py` reads `is_short` **only when the column exists**, so an older copy of the
  upstream database still loads, and every thumbnail now travels with a fallback url the front end
  tries once before giving up on the picture.
- `tests/js/videos.test.mjs` — 16 tests over the real `videos.js` against a stub DOM, no browser.

## [0.6.0] - 2026-08-05

### Added
- **A layout switch for desktop reading.** One, two or three columns, or a card grid, chosen from the
  top bar and remembered across days ([`newsvault/assets/layout.js`](newsvault/assets/layout.js)). The
  choice is an attribute on `<html>`; the stylesheet does the rest, so nothing re-renders when it
  changes. The control is hidden below 1024px — a phone has one column and no decision to make.
  Three columns need 1280px; below that the mode falls back to two rather than producing 300px columns.
- In the grid mode a card turns vertical, picture above the headline, four across a 1440px screen.
- Opening a card in any multi-column mode gives it the full width of the row, because a summary plus
  four analysis sections is unreadable in a third of a screen.

### Changed
- **The day's videos start open.** They are things to read, not a chart to consult; folding them made
  them invisible. The analysis panels still start folded. Either way the reader's own choice is
  remembered, and only a panel nobody has touched uses the default.
- **The page fills a desktop screen.** Above 1280px the 1200px cap is replaced by a gutter of
  1.5–2rem, with content capped at 2000px so a 4K monitor does not produce unreadable line lengths.
- The video section no longer prints its own heading inside the fold that already names it.

### Fixed
- **Every thumbnail is now the same size.** `.card__lead > div` also matched `.card__thumb` — the
  wrapper *is* a div — and its `flex: 1 1 auto` outranked `.card__thumb { flex: none }` by one element
  selector. Each picture therefore grew into whatever space its headline left over: measured on one
  page at 1440px, six thumbnails came out 197, 200, 320, 331, 349 and 405 px wide. They are now a
  fixed 208px (144px at three columns, full width in the grid).

## [0.5.0] - 2026-08-05

### Added
- **A second source: YouTube.** The archive now reads `youtube_summarizer.db` alongside the news
  database and lists each day's AI-summarised videos in their own folded section. That takes the
  archive from 16 days to **114** (2026-03-30 onward) and adds **793 summaries**, because a day now
  exists when it has articles *or* videos. Point `NEWSVAULT_VIDEO_DB` at the file; leave it unset and
  the archive builds exactly as before.
- **Pictures, taken rather than generated.** Videos show their YouTube thumbnail, articles show the
  image the publisher put in their own `og:image`. Both urls travel inside the encrypted payload, so a
  visitor who has not typed the password never learns one exists, and both are loaded with
  `referrerpolicy="no-referrer"` so the publisher's CDN is not told which page linked to it. A
  thumbnail that fails removes itself rather than leaving a broken-image glyph.
- Video summaries are stored as **pre-parsed blocks**, not text with markup in it. `newsvault/videos.py`
  turns the model's output into headings, paragraphs, bullets and bold runs, and the front end builds
  text nodes from them. Nothing a language model wrote can be interpreted as markup by the browser.
- Videos are in the whole-archive search index, so `!` search reaches them.

### Fixed
- **The article list rendered into the folded video panel.** `NV.videos` puts the shared `cards` class
  on its own list, and `app.js` looked up `#app .cards` unscoped, so `querySelector` returned whichever
  list came first in the DOM — the video one. Every article card was written into a collapsed
  `<details>` and the day page came up empty. All article-list lookups are scoped to `.cards-wrap` now,
  and entity and week pages carry that container too so the selector means the same thing everywhere.

### Operations
- The nightly publish task existed but had **never run**: it was registered at 18:38 for an 18:30
  trigger. It is proven working now, and moved to **21:15** so it lands after news-hunter (13:00) and
  the YouTube summariser (20:00) instead of a day behind them.

## [0.4.0] - 2026-08-05

### Removed
- **The AI illustration pipeline is gone.** `newsvault/images.py`, the image prompts, the
  `--images` / `--image-days` / `--max-image-calls` / `--dry-run-images` flags and the
  `NEWSVAULT_IMAGE_PROVIDER` / `AI_HUB_*` settings all go with it, along with 35 generated WebP files.
  Every category now carries a fixed line icon from `newsvault/assets/icons.js`. Generating a picture
  per category per day cost an API call and about a minute per day, sent this archive's headlines to a
  third-party endpoint to decorate a page, and gave the same category a different look on every date.
  The whole icon set is about a kilobyte.

### Added
- **Source tier.** Thirteen of the sixty-two sources cost a subscription; `newsvault/sources.py` mirrors
  the flag news-hunter keeps on each source, and `Article.tier` derives from the source key rather than
  being stored, so the two can never drift. Paid coverage is badged on the card, sorted first by
  default (a new `Trả phí trước` sort mode), filterable with `tier:paid` / `tier:free` and their two
  Vietnamese chips, counted per category, and coloured in the source chart.
- **Headline-first reading.** A card shows its badges, headline and source line only; the summary, key
  points, tags and the four analysis sections are behind one `Xem thêm` toggle (`x` or Enter on the
  keyboard cursor, `Mở tất cả` in the search bar). Saving stays outside the fold — it is the one action
  worth taking off a bare headline. A text query auto-expands its matches so highlights stay visible.
- **Folded analysis panels.** Categories, the three charts, trends and blind spots start collapsed
  inside one `Chuyên mục · Biểu đồ · Xu hướng` row and remember whether you opened them, so a phone
  opens on the brief and the headline list instead of three screens of charts.
- `tests/js/search.test.mjs` — 33 tests over the real query engine, run by `node --test` in CI with no
  browser and no dependencies. It exists because a filter that matches nothing fails silently.

### Changed
- **The source chart shows every source collected, not the top six.** It was a donut, which folds its
  tail into a `Khác` slice; the question the panel answers is which sources ran that day. It is now a
  full bar chart with paid sources coloured and a legend. Week pages and the entity timeline get the
  same treatment — a timeline truncated to ten bars turns dates into a meaningless bucket.
- The brief cache moved from `.image-cache/brief` to `.cache/brief` now that nothing else lives there.

### Fixed
- **A quoted operator value containing a space matched nothing.** `tokenize()` only recognised a quote
  at the *start* of a token, so `topic:"Kinh tế/Tài chính"` — exactly what every category chip and
  topic chip emits — split into `topic:"Kinh` plus a stray `tế/Tài chính"`, and the unbalanced quote
  was never stripped. Clicking a category returned an empty list.
- **Four filter chips could never match.** `law:`, `analysis:`, `saved:` and `unread:` were missing
  from the operator key set, so each fell through to a full-text search for the literal string
  `law:true` and returned nothing. They are operators now, `analysis` aliases `analyzed`, and
  `law:false` means the same as `-law:true`.
- **Unstyled buttons were invisible in the dark theme.** The reset gave every button `color: inherit`
  while its background stayed the OS ButtonFace — near-white text on near-white. Buttons now default to
  a transparent background, and `.card__action` has a real frame of its own.
- Card badges were laid out `space-between`, flinging score, tier and impact to opposite edges of a
  phone. They read as one strip now.
- The headline is the primary tap target in a headline-first list, and a one-line Vietnamese title
  renders at 21px. It gets 44px on touch.

## [0.3.0] - 2026-08-04

### Changed
- **AI Hub is now the default illustration provider**, with Gemini as the automatic fallback
  (`NEWSVAULT_IMAGE_PROVIDER`). Already-generated images are cached on prompt and size, so the
  existing archive keeps its current artwork and only new days are drawn by the hub. The trade-off is
  documented rather than hidden: `orchestration` rewrites the prompt before drawing, so house-style
  adherence varies run to run — its ceiling is higher than Gemini's and its floor is lower.
- Entity and week pages now carry a header with links home and to the latest day. They were
  navigational dead ends.

### Fixed
- **The image prompt was sending real article headlines to the image API.** The 0.2.0 rewrite of
  `images.py` stopped calling `newsvault.prompts` and built its own prompt with the day's Vietnamese
  headlines embedded as "Story cues". That both destroyed the locked house style — the model drew the
  headlines into the picture as misspelled text — and shipped the content of a deliberately private
  archive to a third-party endpoint. `plan_images` uses `newsvault.prompts` again, and a test now
  asserts that no generated prompt contains a headline or any Vietnamese character at all.
- **77 of the 126 CSS classes the application emits had no rule at all.** Whole components rendered as
  browser defaults: the command palette opened as a blank white overlay, the watchlist dialog had no
  box, archive search results were bare text, and value/label pairs ran together as `193Tổng số bài`
  and `Chính trị/Chính sáchhôm nay 18%`. All of them are styled now, mobile-first.
- The overlay scrim was mixed from `--bg`, which in the light theme is the same white as the page it
  was meant to dim — the palette and dialog were invisible. Added a dedicated `--scrim` token per theme.
- The home calendar placed every date one weekday column off: the header starts on Sunday while the
  leading pad was computed Monday-first. It also skipped days with no articles entirely, which shifted
  every following date. Every date of the month is now rendered, quiet days included but inert.
- The sort select and the archive-search button kept the browser's default chrome, rendering white on
  white in dark mode.
- The month grid collapsed into a single column on a phone, and short wide charts were letterboxed
  into tall empty boxes with ~6px labels — both regressions from the previous release's touch-target
  and chart-sizing rules.

## [0.2.0] - 2026-08-04

### Added
- Illustrations can be drawn by the **MK1 AI Hub** (`POST /v1/images/generations`, model
  `orchestration`) as well as Gemini, selected with `NEWSVAULT_IMAGE_PROVIDER`. Gemini stays the
  default: the hub's `orchestration` model rewrites the prompt before drawing, and on the same locked
  house-style brief it produced a clean editorial vector on one run and a tourism poster with rendered
  text and a national flag on the next — unusable variance for an archive built on visual coherence.
- Automatic cross-provider fallback: when the configured back-end fails — a rate limit, a text-only
  model, a missing key — the other one is tried once, so a dead provider costs a picture, not a build.
  The image cache stays keyed on prompt and size only, so switching providers never orphans an
  existing archive.
- Measured mobile layout: a Playwright pass across iPhone SE / iPhone 14 / Android / tablet asserting
  no horizontal page scroll and a 44px minimum for every interactive control.

### Changed
- The header no longer stacks its six action buttons vertically on a phone, where it consumed an
  entire screen before the first headline. It is now two compact rows with a horizontally scrolling
  action strip.
- Category cards show the label and count on separate lines and no longer repeat the label as a
  caption.

### Fixed
- The search input collapsed to 4px wide on a 360px screen: `flex: 1; min-width: 0` let the sort
  select and the archive button squeeze it out. It now takes a row of its own below 720px.
- Tags rendered as bare 15px-wide anchors; they are chips now.
- Server-rendered charts stretched to fill their container because an SVG with only a `viewBox` has no
  intrinsic width. Their height is pinned instead.
- The section heading inside the category grid occupied a grid cell and pushed the first card sideways.

## [0.1.0] - 2026-08-04

First release.

### Added
- Read-only reader over a news-hunter SQLite database, with normalisation of the free-text
  `published_at`, `impact_level`, `key_points`, `tags` and `analysis` columns.
- Composite 0–100 article score from relevance, impact level and source tier.
- Deterministic same-story clustering (title-token Jaccard within a topic, union-find).
- Entity index built from the tag column, with a generated page per recurring entity.
- Trending terms (z-score against a 7-day baseline) and blind spots (topic share against a 30-day
  baseline).
- Server-rendered SVG charts that carry no JavaScript and follow the visitor's theme.
- AES-256-GCM payload container with PBKDF2-HMAC-SHA256 key derivation, decrypted in the browser via
  WebCrypto; payloads are zlib-compressed before encryption.
- Static site generator: landing page with a calendar heat map, one folder per day, entity pages,
  weekly roll-ups and monthly search-index shards.
- Browser application: password gate, diacritic-insensitive Vietnamese search across the archive,
  search operators, quick filters, cluster disclosure, `⌘K` command palette, saved articles, keyword
  watchlist, read tracking, theme toggle, offline service worker, Markdown export, print-to-PDF and
  canvas share cards — vanilla JavaScript with no external dependency.
- Gemini-backed daily brief with a deterministic fallback, and Gemini-backed category illustrations
  under a fixed house style; both cached by content hash and both fail soft.
- Metadata-only Atom and JSON feeds, with an explicit opt-in flag for full-content feeds.
- Optional spoken digest behind the `audio` extra, disabled by default.
- Incremental rebuilds via per-page content hashes and a stable site salt, keeping daily commits small.
- `newsvault` CLI: `build`, `rekey`, `export`, `days`, `verify`.

### Security
- The generated HTML contains no article text; everything readable is inside the encrypted payloads.
- `robots.txt` disallows all crawlers and every page is marked `noindex`.
- The publish script aborts when the site password appears anywhere under the output directory.
