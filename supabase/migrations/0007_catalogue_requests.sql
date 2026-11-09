-- 0007_catalogue_requests.sql
-- Service catalogue + service requests (approval, fulfilment checklist,
-- activity timeline). Replaces the front-end mock data.

create table public.catalogue_item (
  item_id          uuid primary key default gen_random_uuid(),
  tenant_id        uuid not null references public.tenant(tenant_id) on delete cascade,
  slug             text not null,
  name             text not null,
  blurb            text not null default '',
  needs_approval   boolean not null default true,
  title_field      text,                                  -- key of the answer used in the request title
  fields           jsonb not null default '[]'::jsonb,    -- [{key,label,kind,options?,placeholder?,required?}]
  tasks            jsonb not null default '[]'::jsonb,    -- ["Task label", ...] copied onto each request
  routing_group_id uuid references public.resolver_group(group_id) on delete set null,
  status           text not null default 'published' check (status in ('draft','published','retired')),
  version          integer not null default 1,
  created_at       timestamptz not null default now(),
  updated_at       timestamptz not null default now(),
  unique (tenant_id, slug)
);
create index idx_catalogue_item_tenant on public.catalogue_item(tenant_id, status);

create trigger trg_catalogue_item_updated
  before update on public.catalogue_item
  for each row execute function public.touch_updated_at();

create table public.tenant_sr_seq (
  tenant_id  uuid primary key references public.tenant(tenant_id) on delete cascade,
  last_value integer not null default 1000
);

create or replace function public.next_sr_ref(p_tenant_id uuid)
returns integer
language plpgsql
as $$
declare
  v_next integer;
begin
  insert into public.tenant_sr_seq (tenant_id, last_value)
  values (p_tenant_id, 1001)
  on conflict (tenant_id)
  do update set last_value = public.tenant_sr_seq.last_value + 1
  returning last_value into v_next;
  return v_next;
end $$;

create table public.service_request (
  request_id           uuid primary key default gen_random_uuid(),
  tenant_id            uuid not null references public.tenant(tenant_id) on delete cascade,
  reference            integer not null,
  item_id              uuid references public.catalogue_item(item_id) on delete set null,
  item_name            text not null,                     -- snapshot, survives catalogue edits
  item_version         integer not null default 1,
  title                text not null,
  status               text not null default 'submitted'
                         check (status in ('submitted','pending_approval','approved',
                                           'in_fulfilment','fulfilled','closed',
                                           'rejected','cancelled')),
  priority             text not null default 'normal'
                         check (priority in ('low','normal','high','urgent')),
  needs_approval       boolean not null,
  answers              jsonb not null default '[]'::jsonb, -- frozen [{label,value}] as submitted
  customer_id          uuid references public.customer_organisation(customer_id) on delete set null,
  requester_contact_id uuid references public.customer_contact(contact_id) on delete set null,
  requester_user_id    uuid references auth.users(id) on delete set null,
  requester_name       text not null,
  requester_email      text,
  assignee_user_id     uuid references auth.users(id) on delete set null,
  group_id             uuid references public.resolver_group(group_id) on delete set null,
  approval_decision    text check (approval_decision in ('approved','rejected')),
  approval_by_id       uuid references auth.users(id) on delete set null,
  approval_by_name     text,
  approval_reason      text,
  approval_at          timestamptz,
  closed_at            timestamptz,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now(),
  unique (tenant_id, reference)
);
create index idx_sr_tenant_status    on public.service_request(tenant_id, status);
create index idx_sr_tenant_requester on public.service_request(tenant_id, requester_user_id);
create index idx_sr_tenant_customer  on public.service_request(tenant_id, customer_id);
create index idx_sr_tenant_assignee  on public.service_request(tenant_id, assignee_user_id);

create trigger trg_service_request_updated
  before update on public.service_request
  for each row execute function public.touch_updated_at();

create table public.service_request_task (
  task_id    uuid primary key default gen_random_uuid(),
  tenant_id  uuid not null references public.tenant(tenant_id) on delete cascade,
  request_id uuid not null references public.service_request(request_id) on delete cascade,
  position   integer not null,
  label      text not null,
  done       boolean not null default false,
  done_by    uuid references auth.users(id) on delete set null,
  done_at    timestamptz
);
create index idx_sr_task_request on public.service_request_task(request_id, position);

create table public.service_request_activity (
  activity_id uuid primary key default gen_random_uuid(),
  tenant_id   uuid not null references public.tenant(tenant_id) on delete cascade,
  request_id  uuid not null references public.service_request(request_id) on delete cascade,
  kind        text not null check (kind in ('status','public','internal')),
  to_status   text,
  author_id   uuid references auth.users(id) on delete set null,
  author_name text,
  body        text,
  created_at  timestamptz not null default now()
);
create index idx_sr_activity_request on public.service_request_activity(request_id, created_at);

alter table public.catalogue_item            enable row level security;
alter table public.tenant_sr_seq             enable row level security;
alter table public.service_request           enable row level security;
alter table public.service_request_task      enable row level security;
alter table public.service_request_activity  enable row level security;

create policy catalogue_item_read on public.catalogue_item
  for select using (tenant_id = public.current_tenant());
create policy tenant_sr_seq_read on public.tenant_sr_seq
  for select using (tenant_id = public.current_tenant());
create policy service_request_read on public.service_request
  for select using (tenant_id = public.current_tenant());
create policy sr_task_read on public.service_request_task
  for select using (tenant_id = public.current_tenant());
create policy sr_activity_read on public.service_request_activity
  for select using (tenant_id = public.current_tenant());
-- Writes are performed by the API using the service role.
