---
title: Deploying to Cloudflare Pages
description: How the site is deployed from GitHub Actions to Cloudflare Pages and how to rotate the API token.
summary: "Deployment pipeline overview, diagnosing Invalid access token errors (code 9109), and rotating CLOUDFLARE_PAGES_TOKEN."
---

# Deploying to Cloudflare Pages

The site is built with Zola and deployed to Cloudflare Pages by GitHub Actions.

## How deployment works

- Workflow: `.github/workflows/jekyll.yml` (`Deploy site to Pages`), triggered on pushes to `master` and manually via `workflow_dispatch`.
- Build step: `shalzz/zola-deploy-action@v0.21.0` builds the site into `./dist` (`BUILD_ONLY: true`).
- Deploy step: runs `make deploy-cloudflare`, which executes `npx wrangler pages deploy ./dist --project-name=myga --branch=master --commit-dirty=true`.
- Authentication: the workflow passes the repository secret `CLOUDFLARE_PAGES_TOKEN` to Wrangler as `CLOUDFLARE_API_TOKEN`.

## Diagnosing token failures

If the `Deploy to Cloudflare Pages` step fails with:

```text
✘ [ERROR] A request to the Cloudflare API (/accounts) failed.

  Invalid access token [code: 9109]
```

the `CLOUDFLARE_PAGES_TOKEN` secret is expired, revoked, mistyped, or otherwise rejected by Cloudflare. Generate a new token and update the secret.

## Creating a new Cloudflare API token

1. Sign in to the Cloudflare dashboard and open My Profile -> API Tokens (`https://dash.cloudflare.com/profile/api-tokens`).
2. Select Create Token. In the policy-based UI, choose to start from scratch with an Account policy (Cloudflare Pages is an account-level resource, not a zone or user resource).
3. Give the token a descriptive name, such as `myga-github-pages`.
4. Select the account that hosts the `myga` Pages project, and add the permission:

   - Account / Cloudflare Pages / Edit (or Write)

5. Set a TTL (expiration) if desired. Note when it expires so you can rotate it before deployments fail.
6. Complete the summary and select Create Token.
7. Copy the token value immediately — Cloudflare only shows it once.

Wrangler calls the `/accounts` endpoint when `CLOUDFLARE_ACCOUNT_ID` is not set in the environment. If it fails with:

```text
✘ [ERROR] Failed to automatically retrieve account IDs for the logged in user.
```

you have two options:

- Add `Account / Account Settings / Read` to the token so Wrangler can look up the account ID automatically.
- Set `CLOUDFLARE_ACCOUNT_ID` in the workflow `env` block in `.github/workflows/jekyll.yml` alongside `CLOUDFLARE_API_TOKEN` (you can find your Account ID on the Cloudflare dashboard under the account overview sidebar).

## Updating the GitHub Actions secret

You can update `CLOUDFLARE_PAGES_TOKEN` either in the GitHub web UI or with the GitHub CLI.

Using the web UI:

1. Open `https://github.com/KanachYerevan/myga.am/settings/secrets/actions`.
2. Find `CLOUDFLARE_PAGES_TOKEN` under Repository secrets and click the edit icon.
3. Paste the new Cloudflare API token and select Update secret.

Using the GitHub CLI:

```bash
gh secret set CLOUDFLARE_PAGES_TOKEN --repo KanachYerevan/myga.am
```

Paste the token when prompted.

## Verifying the deployment

1. Open the Actions tab in `KanachYerevan/myga.am`.
2. Re-run the failed `Deploy site to Pages` workflow run, or select Run workflow on `master`.
3. Confirm the `Deploy to Cloudflare Pages` step finishes without authentication errors.
