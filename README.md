# nadoo-ops
Scheduled, LLM-free ops checks (GitHub Actions). Problems are reported as issues (labels `health`, `seo`, `token-health`); issues close automatically when resolved.
- `health.yml` — weekdays 08:45 KST: failed Actions runs (last 26h) across owner repos; Vercel team production deployment state. Secret: `VERCEL_TOKEN`.
- `seo.yml` — monthly 1st 10:10 KST: title, meta description, og:title, og:image, canonical, html lang, robots.txt, sitemap.xml, JSON-LD, noindex for `sites.json`. Results in `data/`; an issue opens only if a check got worse than last month.
- `token-health.yml` — weekly Monday 13:00 KST (also `workflow_dispatch`): Threads long-lived token expiry via `debug_token`, YouTube refresh-token exchange at Google's token endpoint. Fails and opens a `token-health` issue if a refresh fails or Threads expiry is under 14 days. Never prints secrets.

Required Actions secrets for `token-health` (copy values from the source repo; do not commit them):
- `THREADS_AVOIR` ← `AVOIR-threads` / `THREADS_ACCESS_TOKEN`
- `THREADS_SISTERS` ← `Threadssispipeline` / `THREADS_ACCESS_TOKEN`
- `THREADS_COUPLE` ← `A-CoupleScorePipeline` / `THREADS_TOKEN`
- `YT_CLIENT_ID`, `YT_CLIENT_SECRET` — shared Google Cloud OAuth client (`manus-shortscontents`)
- `YT_COUPLE` ← `A-CoupleScorePipeline` / `YT_REFRESH_TOKEN`
- `YT_SISTERS` ← `Threadssispipeline` / `YOUTUBE_REFRESH_TOKEN`
- `YT_MANNA` ← `morning-manna-shorts` / `YT_REFRESH_TOKEN`

Optional (checked only if set): `YT_AITOOLS`, `YT_AVOIR`, `YT_HEYSWEET`, `YT_NADOO`, `YT_NADOOLANGS`, `YT_JAPAN`, `YT_WAITMYBABE`, `YT_NADOOGAME`, `YT_SSEOL`.
Watch this repo (or issue notifications) so new issues arrive by email.
