# HMKI AI

HMKI AI is a minimal workflow automation app built with Next.js 14 App Router, TypeScript, Tailwind CSS, React Flow and Supabase. Users define reusable HTTP API tools and connect them into saved workflows. Workflow runs execute server-side in topological order and keep per-step timing/status/previews in Postgres.

## Prerequisites

- Node.js 20+
- A Supabase project
- npm

## Local setup

1. Install dependencies: `npm install`
2. Copy `.env.example` to `.env.local` and set the project URL and anon key from **Supabase → Project Settings → API**. Set the service-role key there too (server-side only). Generate a 32-byte encryption key with `openssl rand -hex 32` and set it as `ENCRYPTION_KEY`.
3. Apply `supabase/migrations/202612130001_initial_schema.sql` in the Supabase SQL Editor (or use the Supabase CLI linked to your project and `supabase db push`). The migration enables row-level security and limits data access to each owner.
4. In Supabase Authentication, enable Email. To enable Google, configure Google OAuth credentials in Supabase's Auth providers and add your local and deployed callback URLs: `http://localhost:3000/auth/callback` and `https://YOUR_DOMAIN/auth/callback`.
5. Start the app: `npm run dev`, then visit http://localhost:3000.

New email signups may require email confirmation according to your Supabase Auth settings. Configure SMTP for reliable production confirmation mail.

## Vercel deployment

1. Import this repository into Vercel; the Next.js framework is detected automatically.
2. Add `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `ENCRYPTION_KEY`, and `NEXT_PUBLIC_APP_URL` as Vercel environment variables for Production and Preview as appropriate. Never expose the service-role or encryption key with a `NEXT_PUBLIC_` prefix.
3. Deploy, then add your production URL to Supabase Auth's Site URL and redirect URL allowlist. Configure Google OAuth's callback URL to `https://YOUR_PROJECT.supabase.co/auth/v1/callback` in Google Cloud and Supabase.
4. Keep the encryption key stable between deploys; changing it without migrating stored tool credentials will make existing credentials unreadable. Back it up using your secret-management process.

## Security notes

- Browser code receives only the Supabase public anon key. The workflow execution route verifies the Supabase access token, checks workflow and tool ownership, decrypts API secrets in Node.js, and performs external API requests on the server.
- Tool API keys are encrypted with AES-256-GCM using `ENCRYPTION_KEY` before persistence. Treat the encryption key and Supabase service-role key as production secrets.
- Workflow runs currently execute synchronously in a single Route Handler, with a 30-second timeout per external request. This is suitable for short API tasks; long-running jobs need a queue/worker and durable event streaming before production scale.
- Only use trusted API endpoints. For internet-facing deployments, add outbound network egress restrictions / destination allowlisting to prevent requests to private infrastructure. Rate limiting, quota controls, audit retention policies, and monitoring should be added before offering the service publicly.

## Included functionality

- Landing page, email/password sign-in and Google OAuth redirect flow.
- Tools list and creation form with API method, endpoint, JSON body template, input/output types, response dot-path extraction and encrypted bearer-token credential storage.
- React Flow workflow editor, persisted nodes/edges, output/input type validation, sequential dependency ordering, run results and saved logs.
- Settings profile/language preference and billing placeholder.

Run `npm run build` to type-check and generate a production build. Use `npm run start` to run it locally.
