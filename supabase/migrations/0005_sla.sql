-- 0005_sla.sql
-- SLA policies + per-ticket SLA snapshot.
-- For Slice 4a: tenant-default policy only. Customer/service overrides later.

-- =========================================================
-- sla_policy
-- =========================================================
create table public.sla_policy (
  policy_id            uuid primary key default uuid_generate_v4(),
  tenant_id            uuid not null references public.tenant(tenant_id) on delete cascade,
  name                 text not null,
  customer_id          uuid references public.customer_organisation(customer_id) on delete cascade,
  service_id           uuid,  -- reserved for Phase 4b
  ticket_type          text check (ticket_type in ('incident','service_request','change')),
  priority             text check (priority in ('low','normal','high','urgent')),
  response_minutes     integer not null,
  resolution_minutes   integer not null,
  is_active            boolean not null default true,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now()
);

create index idx_sla_policy_tenant on public.sla_policy(tenant_id, is_active);

-- =========================================================
-- ticket_sla
-- Snapshot per ticket — created when ticket is created, immutable except for result fields.
-- =========================================================
create table public.ticket_sla (
  ticket_sla_id        uuid primary key default uuid_generate_v4(),
  ticket_id            uuid not null unique references public.ticket(ticket_id) on delete cascade,
  tenant_id            uuid not null references public.tenant(tenant_id) on delete cascade,
  policy_id            uuid not null references public.sla_policy(policy_id),
  response_due_at      timestamptz not null,
  resolution_due_at    timestamptz not null,
  response_result      text not null default 'running'
                         check (response_result in ('running','met','breached','excluded')),
  resolution_result    text not null default 'running'
                         check (resolution_result in ('running','met','breached','excluded')),
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now()
);

create index idx_ticket_sla_ticket on public.ticket_sla(ticket_id);
create index idx_ticket_sla_tenant on public.ticket_sla(tenant_id, response_result, resolution_result);

-- updated_at trigger
create trigger trg_ticket_sla_updated
  before update on public.ticket_sla
  for each row execute function public.touch_updated_at();

-- =========================================================
-- RLS
-- =========================================================
alter table public.sla_policy enable row level security;
alter table public.ticket_sla enable row level security;

create policy sla_policy_read on public.sla_policy
  for select using (tenant_id = public.current_tenant());

create policy ticket_sla_read on public.ticket_sla
  for select using (tenant_id = public.current_tenant());