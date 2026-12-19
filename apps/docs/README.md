# Open_Ru_bot documentation

The public documentation site is a Next.js 16 + Fumadocs app. User-facing content lives in `content/docs`; the repository's top-level `docs` folder remains available for implementation notes and detailed platform records.

## Develop

From the repository root:

```bash
pnpm install
pnpm docs:dev
```

The site opens at `http://localhost:3000`.

## Verify

```bash
pnpm docs:build
pnpm --filter @openmausbot/docs types:check
pnpm --filter @openmausbot/docs lint
```

The changelog component currently reads published releases from the upstream repositories
`milind-soni/OpenMausBot` and `milind-soni/openmausbot-releases`, deduplicates them
into one history, and caches the result for five minutes. It has not been repointed
at this edition's repository (`pavelvladimirovich258614-sys/Open_Ru_bot`) yet; until
then it lists upstream releases only. If one repository is temporarily unavailable,
the other still renders; if both fail, the page links directly to GitHub.

## Deploy the docs site

This deploys only the public documentation. It does not deploy the Electron app,
local harness, credentials, agents, or user data. The changelog page uses Next.js
incremental regeneration so published releases appear without a source commit.

Deploy `apps/docs` as its own Vercel project. The upstream project ran it as a
second project beside its marketing site on `openmausbot.com`; use a project and
domain you control for this edition:

1. Import the `pavelvladimirovich258614-sys/Open_Ru_bot` repository.
2. Set **Root Directory** to `apps/docs`.
3. Keep the detected **Next.js** framework settings.
4. Set the production branch to `main` and deploy.
5. Add your domain under **Settings → Domains**. `docs.openmausbot.com`, the
   `mausbot.com` link and the `milind-soni/OpenMausBot` links in `lib/shared.ts`
   and `lib/layout.shared.tsx` still point at the upstream project and its
   releases.

For an immediate changelog refresh after each desktop release, create a Vercel
Deploy Hook for the production branch and save it in the GitHub repository as
the `DOCS_DEPLOY_HOOK_URL` Actions secret. Without the optional hook, the next
normal docs deployment still pulls the current published releases.

Vercel will build the Next.js docs app, publish every push to `main`, and create
preview URLs for documentation pull requests.
