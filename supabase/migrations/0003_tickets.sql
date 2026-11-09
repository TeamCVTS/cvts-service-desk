-- 0003_tickets.sql
-- Ticket + activity + attachment metadata. Per-tenant sequential reference.

-- =========================================================
-- Per-tenant ticket sequence
-- =========================================================
create table public.tenant_ticket_seq (
  tenant_id  uuid primary key references public.tenant(tenant_id) on delete cascade,
  last_value integer not null default 1000
);

insert into public.tenant_ticket_seq (tenant_id, last_value)
select tenant_id, 1000 from public.tenant
on conflict do nothing;

create or replace function public.next_ticket_ref(p_tenant_id uuid)
returns integer
language plpgsql
as $$
declare
  v_next integer;
begin
  update public.tenant_ticket_seq
     set last_value = last_value + 1
   where tenant_id = p_tenant_id
   returning last_value into v_next;

  if v_next is null then
    insert into public.tenant_ticket_seq (tenant_id, last_value)
    values (p_tenant_id, 1001)
    returning last_value into v_next;
  end if;

  return v_next;
end $$;

-- =========================================================
-- ticket
-- =========================================================
create table public.ticket (
  ticket_id            uuid primary key default uuid_generate_v4(),
  tenant_id            uuid not null references public.tenant(tenant_id) on delete cascade,
  reference            integer not null,
  type                 text not null default 'incident'
                         check (type in ('incident','service_request','change')),
  title                text not null,
  description          text not null,
  status               text not null default 'new'
                         check (status in (
                           'new','triage','in_progress',
                           'waiting_on_requester','waiting_on_third_party',
                           'resolved','closed','cancelled')),
  priority             text not null default 'normal'
                         check (priority in ('low','normal','high','urgent')),
  impact               text check (impact in ('low','medium','high')),
  urgency              text check (urgency in ('low','medium','high')),
  channel              text not null default 'agent'
                         check (channel in ('portal','agent','email','phone')),
  customer_id          uuid references public.customer_organisation(customer_id) on delete set null,
  requester_contact_id uuid references public.customer_contact(contact_id) on delete set null,
  group_id             uuid,
  assignee_user_id     uuid references auth.users(id),
  resolution_summary   text,
  first_response_at    timestamptz,
  resolved_at          timestamptz,
  closed_at            timestamptz,
  reopened_count       integer not null default 0,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now(),
  created_by           uuid references auth.users(id),
  updated_by           uuid references auth.users(id),
  unique (tenant_id, reference)
);

create index idx_ticket_tenant_status   on public.ticket(tenant_id, status);
create index idx_ticket_tenant_assignee on public.ticket(tenant_id, assignee_user_id);
create index idx_ticket_tenant_customer on public.ticket(tenant_id, customer_id);
create index idx_ticket_tenant_created  on public.ticket(tenant_id, created_at desc);

create or replace function public.touch_updated_at()
returns trigger language plpgsql as $$
begin
  new.updated_at = now();
  return new;
end $$;

create trigger trg_ticket_updated
  before update on public.ticket
  for each row execute function public.touch_updated_at();

-- =========================================================
-- ticket_activity
-- =========================================================
create table public.ticket_activity (
  activity_id uuid primary key default uuid_generate_v4(),
  tenant_id   uuid not null references public.tenant(tenant_id) on delete cascade,
  ticket_id   uuid not null references public.ticket(ticket_id) on delete cascade,
  kind        text not null check (kind in ('system','public','internal')),
  author_id   uuid references auth.users(id),
  author_name text,
  body        text,
  before_value text,
  after_value  text,
  created_at  timestamptz not null default now()
);

create index idx_activity_tenant_ticket
  on public.ticket_activity(tenant_id, ticket_id, created_at);

-- =========================================================
-- attachment
-- =========================================================
create table public.attachment (
  attachment_id uuid primary key default uuid_generate_v4(),
  tenant_id     uuid not null references public.tenant(tenant_id) on delete cascade,
  ticket_id     uuid not null references public.ticket(ticket_id) on delete cascade,
  activity_id   uuid references public.ticket_activity(activity_id) on delete cascade,
  storage_key   text not null,
  file_name     text not null,
  content_type  text,
  size_bytes    bigint,
  created_at    timestamptz not null default now(),
  created_by    uuid references auth.users(id)
);

create index idx_attachment_ticket on public.attachment(tenant_id, ticket_id);

-- =========================================================
-- RLS
-- =========================================================
alter table public.tenant_ticket_seq enable row level security;
alter table public.ticket            enable row level security;
alter table public.ticket_activity   enable row level security;
alter table public.attachment        enable row level security;

create policy tenant_ticket_seq_own on public.tenant_ticket_seq
  for select using (tenant_id = public.current_tenant());

create policy ticket_read on public.ticket
  for select using (tenant_id = public.current_tenant());

create policy activity_read on public.ticket_activity
  for select using (tenant_id = public.current_tenant());

create policy attachment_read on public.attachment
  for select using (tenant_id = public.current_tenant());