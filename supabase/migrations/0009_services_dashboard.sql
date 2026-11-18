-- 0009_services_dashboard.sql
-- Adds tenant-owned services for ticket classification and dashboard filtering.
-- Existing catalogue and service-request records are not rewritten.

create table public.service (
  service_id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references public.tenant(tenant_id) on delete cascade,
  name text not null,
  description text,
  owner_user_id uuid references auth.users(id) on delete set null,
  fulfilment_group_id uuid references public.resolver_group(group_id) on delete set null,
  is_active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (tenant_id, name)
);

create index idx_service_tenant_active
  on public.service(tenant_id, is_active);

create trigger trg_service_updated
  before update on public.service
  for each row execute function public.touch_updated_at();

alter table public.ticket
  add column service_id uuid references public.service(service_id) on delete set null;

create index idx_ticket_tenant_service
  on public.ticket(tenant_id, service_id);

alter table public.service enable row level security;
create policy service_read on public.service
  for select using (tenant_id = public.current_tenant());

-- Writes are performed by the API using its privileged database connection.
