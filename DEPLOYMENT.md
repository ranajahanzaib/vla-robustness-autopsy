# Deployment

## Local report service

`make dev` starts the loopback dashboard/API for local experiment plans and ingested observations. It is not production hardened. Keep it on loopback; do not expose experiment execution over a network.

## Cloudflare Workers Static Assets

The current Wrangler configuration publishes the generated portable reports directory only. It does not publish the live dashboard because that interface expects the local JSON API. Static reports include their analyzed JSON and robustness CSV exports. `_headers` sets browser security headers; Wrangler supplies content types, ETags and revalidation for static assets.

Install developer tools with `make setup`, generate a report from an imported evaluation, then use:

```bash
pnpm run cf:dev
make deploy
```

`make deploy` refuses to run when no report HTML is present. Wrangler must be authenticated to a Cloudflare account and publishes files in `reports/`. No account resources, buckets or paid products are provisioned automatically. Large video and telemetry delivery through R2 is not implemented.

The RoboCasa/LeRobot dependency conflict currently prevents producing a simulation report from this repository. Report hosting has not been validated with a genuine evaluation artifact, and no live deployment has been performed.
