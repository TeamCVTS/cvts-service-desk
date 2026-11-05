-- 0007_catalogue_requests.sql
-- Services, catalogue categories/items (optionally customer-specific), form
-- fields, submission snapshots + answers, approvals. Tenant ownership is
-- enforced through composite foreign keys (see 0006).

-- ticket gets service/item context (nullable; incidents may have a service only)
-- =========================================================
-- service
-- =========================================================
create table public.service (
  service_id        uuid primary key default uuid_generate_v4(),
  tenant_id         uuid not null references public.tenant(tenant_id) on delete cascade,
  name              text not null,
  description       text,
  owner_user_id     uuid references auth.users(id),
  fulfilment_group_id uuid,
  is_active         boolean not null default true,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  created_by        uuid references auth.users(id),
  updated_by        uuid references auth.users(id),
  unique (tenant_id, service_id),
  foreign key (tenant_id, fulfilment_group_id)
    references public.resolver_group(tenant_id, group_id)
);
create unique index uq_service_name on public.service(tenant_id, lower(name));
create trigger trg_service_updated before update on public.service
  for each row execute function public.touch_updated_at();

-- =========================================================
-- catalogue_category
-- =========================================================
create table public.catalogue_category (
  category_id uuid primary key default uuid_generate_v4(),
  tenant_id   uuid not null references public.tenant(tenant_id) on delete cascade,
  name        text not null,
  description text,
  sort_order  integer not null default 0,
  is_active   boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (tenant_id, category_id)
);
create unique index uq_catalogue_category_name on public.catalogue_category(tenant_id, lower(name));
create trigger trg_catalogue_category_updated before update on public.catalogue_category
  for each row execute function public.touch_updated_at();

-- =========================================================
-- catalogue_item
--   customer_id NULL  => visible to all customers of the tenant
--   customer_id set   => customer-specific item
-- =========================================================
create table public.catalogue_item (
  item_id           uuid primary key default uuid_generate_v4(),
  tenant_id         uuid not null references public.tenant(tenant_id) on delete cascade,
  category_id       uuid not null,
  service_id        uuid not null,
  customer_id       uuid,
  kind              text not null default 'request' check (kind in ('request','incident')),
  title             text not null,
  description       text,
  eligibility       text not null default 'all' check (eligibility in ('all','internal','customer_managers')),
  status            text not null default 'draft' check (status in ('draft','published','retired')),
  form_version      integer not null default 1 check (form_version >= 1),
  routing_group_id  uuid,
  requires_approval boolean not null default false,
  approver_role     text check (approver_role in ('tenant_admin','group_lead','customer_manager')),
  approver_user_id  uuid references auth.users(id),
  default_priority  text not null default 'normal' check (default_priority in ('low','normal','high','urgent')),
  published_at      timestamptz,
  retired_at        timestamptz,
  created_at        timestamptz not null default now(),
  updated_at        timestamptz not null default now(),
  created_by        uuid references auth.users(id),
  updated_by        uuid references auth.users(id),
  unique (tenant_id, item_id),
  foreign key (tenant_id, category_id) references public.catalogue_category(tenant_id, category_id),
  foreign key (tenant_id, service_id)  references public.service(tenant_id, service_id),
  foreign key (tenant_id, customer_id) references public.customer_organisation(tenant_id, customer_id),
  foreign key (tenant_id, routing_group_id) references public.resolver_group(tenant_id, group_id),
  -- an approval-required item must say who approves
  check (not requires_approval or approver_role is not null or approver_user_id is not null),
  check (status <> 'published' or published_at is not null)
);
create index idx_catalogue_item_tenant_status on public.catalogue_item(tenant_id, status);
create index idx_catalogue_item_customer on public.catalogue_item(tenant_id, customer_id);
create trigger trg_catalogue_item_updated before update on public.catalogue_item
  for each row execute function public.touch_updated_at();

-- =========================================================
-- catalogue_form_field (versioned with the item)
-- =========================================================
create table public.catalogue_form_field (
  field_id        uuid primary key default uuid_generate_v4(),
  tenant_id       uuid not null,
  item_id         uuid not null,
  form_version    integer not null,
  field_key       text not null check (field_key ~ '^[a-z][a-z0-9_]{0,63}$'),
  label           text not null,
  field_type      text not null check (field_type in
                    ('text','long_text','number','date','choice','person','attachment')),
  is_required     boolean not null default false,
  choices         jsonb check (choices is null or jsonb_typeof(choices) = 'array'),
  help_text       text,
  sort_order      integer not null default 0,
  -- simple conditional display: show only when another field equals a value
  show_when_field text,
  show_when_value text,
  created_at      timestamptz not null default now(),
  unique (item_id, form_version, field_key),
  unique (tenant_id, field_id),
  -- form_version is a plain column: old versions stay so past submissions remain explainable.
  foreign key (tenant_id, item_id)
    references public.catalogue_item(tenant_id, item_id) on delete cascade,
  check (field_type <> 'choice' or choices is not null),
  check ((show_when_field is null) = (show_when_value is null))
);

-- =========================================================
-- service_request_submission: frozen copy of what was submitted
-- =========================================================
create table public.service_request_submission (
  submission_id  uuid primary key default uuid_generate_v4(),
  tenant_id      uuid not null,
  ticket_id      uuid not null,
  item_id        uuid not null,
  form_version   integer not null,
  item_title     text not null,
  submitted_by   uuid references auth.users(id),
  submitted_at   timestamptz not null default now(),
  unique (ticket_id),
  unique (tenant_id, submission_id),
  foreign key (tenant_id, ticket_id) references public.ticket(tenant_id, ticket_id) on delete cascade,
  foreign key (tenant_id, item_id)
    references public.catalogue_item(tenant_id, item_id)
);

create table public.service_request_answer (
  answer_id     uuid primary key default uuid_generate_v4(),
  tenant_id     uuid not null,
  submission_id uuid not null,
  field_key     text not null,
  label         text not null,         -- snapshot of the label shown at submission
  field_type    text not null,
  value_text    text,
  value_json    jsonb,
  unique (submission_id, field_key),
  foreign key (tenant_id, submission_id)
    references public.service_request_submission(tenant_id, submission_id) on delete cascade
);

-- ticket context columns (additive)
alter table public.ticket
  add column if not exists service_id uuid,
  add column if not exists catalogue_item_id uuid;
alter table public.ticket
  add constraint fk_ticket_service_tenant
  foreign key (tenant_id, service_id) references public.service(tenant_id, service_id) not valid;
alter table public.ticket
  add constraint fk_ticket_item_tenant
  foreign key (tenant_id, catalogue_item_id) references public.catalogue_item(tenant_id, item_id) not valid;

-- sla_policy.service_id (reserved in 0005) now gets a real tenant-consistent FK
alter table public.sla_policy
  add constraint fk_sla_policy_service_tenant
  foreign key (tenant_id, service_id) references public.service(tenant_id, service_id) not valid;

-- =========================================================
-- approval: a pending decision attached to a ticket
-- =========================================================
create table public.approval (
  approval_id   uuid primary key default uuid_generate_v4(),
  tenant_id     uuid not null,
  ticket_id     uuid not null,
  approver_id   uuid not null references auth.users(id),
  decision      text not null default 'pending' check (decision in ('pending','approved','rejected','cancelled')),
  requested_by  uuid references auth.users(id),
  requested_at  timestamptz not null default now(),
  decided_at    timestamptz,
  comment       text,
  unique (tenant_id, approval_id),
  foreign key (tenant_id, ticket_id) references public.ticket(tenant_id, ticket_id) on delete cascade,
  -- a decision needs a timestamp; a rejection needs a comment
  check ((decision = 'pending') = (decided_at is null) or decision = 'cancelled'),
  check (decision <> 'rejected' or coalesce(btrim(comment), '') <> '')
);
create index idx_approval_ticket on public.approval(tenant_id, ticket_id);
create index idx_approval_approver_pending on public.approval(tenant_id, approver_id) where decision = 'pending';
-- one open approval per approver per ticket
create unique index uq_approval_one_pending
  on public.approval(ticket_id, approver_id) where decision = 'pending';

-- The approver must be an active member of the same tenant.
create or replace function public.enforce_approver_in_tenant()
returns trigger language plpgsql as $$
begin
  if not exists (
    select 1 from public.tenant_membership m
    where m.tenant_id = new.tenant_id and m.user_id = new.approver_id and m.is_active
      and m.role in ('tenant_admin','group_lead','customer_manager','agent')
  ) then
    raise exception 'approver % is not an active member of tenant %', new.approver_id, new.tenant_id
      using errcode = '23514';
  end if;
  return new;
end $$;
create trigger trg_approval_approver_tenant
  before insert on public.approval
  for each row execute function public.enforce_approver_in_tenant();
