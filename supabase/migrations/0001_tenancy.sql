-- 0001_tenancy.sql
-- Tenant table + helper function + audit_event skeleton.
-- Every tenant-owned table carries tenant_id and has an RLS policy
-- referencing the tenant resolved from the current JWT.

create extension if not exists "uuid-ossp";
create extension if not exists "pgcrypto";

-- =========================================================
-- tenant
-- =========================================================
create table public.tenant (
  tenant_id    uuid primary key default uuid_generate_v4(),
  slug         text not null unique,
  name         text not null,
  status       text not null default 'active' check (status in ('active','inactive')),
  time_zone    text not null default 'Africa/Johannesburg',
  settings     jsonb not null default '{}'::jsonb,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

-- Helper: read the current tenant from the JWT claim "tenant_id".
create or replace function public.current_tenant()
returns uuid
language sql stable
as $$
  select nullif(
    coalesce(
      current_setting('request.jwt.claims', true)::jsonb -> 'app_metadata' ->> 'tenant_id',
      current_setting('request.jwt.claims', true)::jsonb ->> 'tenant_id'
    ),
    ''
  )::uuid
$$;

-- =========================================================
-- tenant_membership
-- =========================================================
create table public.tenant_membership (
  membership_id uuid primary key default uuid_generate_v4(),
  user_id       uuid not null references auth.users(id) on delete cascade,
  tenant_id     uuid not null references public.tenant(tenant_id) on delete cascade,
  role          text not null check (role in (
    'requester','customer_manager','agent','group_lead',
    'process_owner','knowledge_author','knowledge_approver',
    'tenant_admin','platform_admin'
  )),
  is_active     boolean not null default true,
  created_at    timestamptz not null default now(),
  updated_at    timestamptz not null default now(),
  unique (user_id, tenant_id, role)
);

create index idx_tenant_membership_user   on public.tenant_membership(user_id);
create index idx_tenant_membership_tenant on public.tenant_membership(tenant_id);

-- =========================================================
-- audit_event
-- =========================================================
create table public.audit_event (
  audit_id     uuid primary key default uuid_generate_v4(),
  tenant_id    uuid not null references public.tenant(tenant_id),
  actor_id     uuid references auth.users(id),
  entity_type  text not null,
  entity_id    uuid not null,
  action       text not null,
  before_data  jsonb,
  after_data   jsonb,
  occurred_at  timestamptz not null default now()
);

create index idx_audit_event_tenant_time on public.audit_event(tenant_id, occurred_at desc);
create index idx_audit_event_entity      on public.audit_event(entity_type, entity_id);

-- =========================================================
-- RLS baseline
-- =========================================================
alter table public.tenant            enable row level security;
alter table public.tenant_membership enable row level security;
alter table public.audit_event       enable row level security;

create policy tenant_read_own on public.tenant
  for select using (tenant_id = public.current_tenant());

create policy membership_read_own on public.tenant_membership
  for select using (tenant_id = public.current_tenant());

create policy audit_read_tenant on public.audit_event
  for select using (tenant_id = public.current_tenant());

-- No public write policies - all writes go through the service role (the API).