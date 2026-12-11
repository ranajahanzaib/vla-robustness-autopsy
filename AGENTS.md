# Repository guidance

## Project boundaries

- Preserve evidence provenance. Do not present synthetic or illustrative values as measured results.
- Keep missing telemetry, unsupported models, and unverified claims explicitly unknown.
- Build replay visualizations only from recorded trajectory data; do not generate substitute robot motion.
- Keep local development usable without API keys or multi-gigabyte dataset downloads.

## Development

- Use `uv` for Python dependencies and `pnpm` for the web workspace.
- Run `make dev` to start the local API and dashboard. The dashboard uses Next.js App Router.
- When changing the frontend, follow the documentation bundled with the installed Next.js version under `apps/web/node_modules/next/dist/docs/`.
- Use the existing package scripts for frontend linting, type checking, and production builds.
- Keep API routes and schemas in sync when changing the API contract.
- Treat `PLAN.md` as the project specification and keep implementation claims in documentation aligned with working behavior.
