-- HMKI AI core schema. Apply in the Supabase SQL editor or with `supabase db push`.
create extension if not exists pgcrypto;
create table if not exists public.tools (
  id uuid primary key default gen_random_uuid(), owner_id uuid not null references auth.users(id) on delete cascade,
  name text not null check (char_length(name) between 1 and 100), icon text not null default '✳', description text not null default '', category text not null default 'General',
  input_type text not null check (input_type in ('text','image','video','file','number','json','any')),
  output_type text not null check (output_type in ('text','image','video','file','number','json','any')),
  api_config jsonb not null default '{}'::jsonb, created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists public.workflows (
  id uuid primary key default gen_random_uuid(), owner_id uuid not null references auth.users(id) on delete cascade,
  name text not null default 'Untitled workflow', nodes jsonb not null default '[]'::jsonb, edges jsonb not null default '[]'::jsonb,
  created_at timestamptz not null default now(), updated_at timestamptz not null default now()
);
create table if not exists public.runs (
  id uuid primary key default gen_random_uuid(), workflow_id uuid not null references public.workflows(id) on delete cascade,
  owner_id uuid not null references auth.users(id) on delete cascade, started_at timestamptz not null default now(),
  status text not null check(status in ('queued','running','success','error')), logs jsonb not null default '[]'::jsonb, output jsonb
);
create index if not exists tools_owner_idx on public.tools(owner_id,created_at desc);
create index if not exists workflows_owner_idx on public.workflows(owner_id,updated_at desc);
create index if not exists runs_workflow_idx on public.runs(workflow_id,started_at desc);
alter table public.tools enable row level security; alter table public.workflows enable row level security; alter table public.runs enable row level security;
create policy "Owners manage their tools" on public.tools for all using (auth.uid()=owner_id) with check(auth.uid()=owner_id);
create policy "Owners manage their workflows" on public.workflows for all using (auth.uid()=owner_id) with check(auth.uid()=owner_id);
create policy "Owners read their runs" on public.runs for select using(auth.uid()=owner_id);
-- Runs are written only by the trusted service-role route handler.
revoke insert,update,delete on public.runs from anon,authenticated;
grant select on public.tools,public.workflows,public.runs to authenticated;
grant insert,update,delete on public.tools,public.workflows to authenticated;
