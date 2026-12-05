# UwUChat (standalone product repo)

Cut with fresh history from `Capsize-Games/airunnerweb`
(`projects/uwuchat/` + `projects/uwuchat_hosted/` as `hosted/`).
No behavioral changes in this cut.

- Product root: `client/` + `server/` (build with
  `AIRUNNER_PROJECT=uwuchat` against `@airunner/client`, or
  `npm install && npx vite build` in `client/`).
- `hosted/` — hosted-profile extension (quota, code credits,
  identity issuance), loaded via `AIRUNNER_EXTENSIONS` on hosted
  deployments only. The local client never imports it.

The engine stays in airunnerweb; this repo is the product.
In-tree copies in airunnerweb remain the active build until the
import migration lands.
