# Judol-Hunter — Project Notes (Niumination ecosystem corridor)

Project lives inside the Niumination ecosystem. Registered in the workspace
`Niumination-VpsBaik` registry and as a **public** GitHub repo.

## Registration (required before changing project files)

Registered project name: **Judol-Hunter**
- Local path: `/home/ubuntu/Niumination-VpsBaik/Judol-Hunter` (outside workspace; documented exception, migration pending after competition)
- Workspace root: `/home/ubuntu/Niumination-VpsBaik`
- Git root: `/home/ubuntu/Niumination-VpsBaik/Judol-Hunter`
- Remote: `https://github.com/Niumination/judol-hunter.git`
- Branch: `main`
- Ecosystem location: `/home/ubuntu/Niumination-VpsBaik/Judol-Hunter`
- Source pattern: `Niumination/ecosystem-config`; main manager: Hermes agent on Mac
- Registration lives in `docs/registry/project-catalog.md` + `ecosystem-vps.json` of `Niumination-VpsBaik`.

## Push policy (operator standing instruction)

**Always push to GitHub on every important change.** After any meaningful change
(source, arena303 toolkit, docs, schedule, kit, registry-relevant notes), run a
secret scan, then commit and `git push origin main`. Keep the applied `judol-hunter`
package content unchanged; changes are additive. Never push secrets.

## No secrets in tracked files

`.env`, bot token, API key, `hunter.db`, `data/`, logs, `arena303/data`,
scraped evidence/payment data are NOT tracked and NOT pushed. `.env.example` empty.
**Bot token stays local; never pushed.** Only public source + docs.

## Competition safety

Hackathon 303: handbook v1.0; no auto-submit; no auto takedown; honest claims;
screenshot manual; Netra required (manual key); read-only; no target modification;
no fake evidence/ticket; no data pribadi sensitif. See `docs/hackathon303/`.
