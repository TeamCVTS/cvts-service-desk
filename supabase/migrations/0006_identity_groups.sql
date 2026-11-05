-- 0006_identity_groups.sql
-- Phase 2: identity profile, resolver groups, group membership, customer-manager
-- associations, explicit permission grants, and tenant-consistency constraints.
-- ADDITIVE ONLY: no existing table is dropped or recreated.
--
-- Tenant-consistency pattern: every parent gets UNIQUE (tenant_id, <pk>) and
-- every tenant-owned child references (tenant_id, <fk>) so that a child row can
-- never point at a parent belonging to another tenant, even if the id is known.

-- =========================================================
-- app_user: profile + active flag, 1:1 with auth.users
-- =========================================================
create table if not exists public.app_user (
  user_id      uuid primary key references auth.users(id) on delete cascade,
  email        text,
  display_name text,
  is_active    boolean not null default true,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);
create trigger trg_app_user_updated before update on public.app_user
  for each row execute function public.touch_updated_at();

-- Backfill every existing auth user (active). Having a profile row grants NOTHING by
-- itself: access still requires an active tenant_membership with a supported role.
insert into public.app_user (user_id, email)
select u.id, u.email from auth.users u
on conflict (user_id) do nothing;

-- Every future login gets a profile automatically (so seeding/Studio-created users work).
create or replace function public.handle_new_auth_user()
returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.app_user (user_id, email)
  values (new.id, new.email)
  on conflict (user_id) do nothing;
  return new;
end $$;
drop trigger if exists trg_auth_user_profile on auth.users;
create trigger trg_auth_user_profile
  after insert on auth.users
  for each row execute function public.handle_new_auth_user();

-- =========================================================
-- tenant_membership: (user_id, tenant_id) lookup index
-- (role CHECK from 0001 is kept; the API only grants permissions to the six
--  supported roles and denies everything else.)
-- =========================================================
create index if not exists idx_tenant_membership_user_tenant_active
  on public.tenant_membership(user_id, tenant_id) where is_active;

-- =========================================================
-- Composite uniques on existing parents (needed for composite FKs)
-- =========================================================
alter table public.customer_organisation
  add constraint uq_customer_tenant_id unique (tenant_id, customer_id);
alter table public.customer_site
  add constraint uq_site_tenant_id unique (tenant_id, site_id);
alter table public.customer_site
  add constraint uq_site_tenant_customer_id unique (tenant_id, customer_id, site_id);
alter table public.customer_contact
  add constraint uq_contact_tenant_id unique (tenant_id, contact_id);
alter table public.ticket
  add constraint uq_ticket_tenant_id unique (tenant_id, ticket_id);
alter table public.ticket_activity
  add constraint uq_activity_tenant_id unique (tenant_id, activity_id);
alter table public.sla_policy
  add constraint uq_sla_policy_tenant_id unique (tenant_id, policy_id);

-- =========================================================
-- resolver_group
-- =========================================================
create table public.resolver_group (
  group_id     uuid primary key default uuid_generate_v4(),
  tenant_id    uuid not null references public.tenant(tenant_id) on delete cascade,
  name         text not null,
  description  text,
  lead_user_id uuid references auth.users(id),
  is_triage    boolean not null default false,
  is_active    boolean not null default true,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  created_by   uuid references auth.users(id),
  updated_by   uuid references auth.users(id),
  unique (tenant_id, group_id)
);
create unique index uq_resolver_group_name on public.resolver_group(tenant_id, lower(name));
-- At most one active triage group per tenant.
create unique index uq_resolver_group_one_triage
  on public.resolver_group(tenant_id) where is_triage and is_active;
create trigger trg_resolver_group_updated before update on public.resolver_group
  for each row execute function public.touch_updated_at();

-- =========================================================
-- group_member (agent <-> group). Role check enforced by trigger below.
-- =========================================================
create table public.group_member (
  group_member_id uuid primary key default uuid_generate_v4(),
  tenant_id       uuid not null,
  group_id        uuid not null,
  user_id         uuid not null references auth.users(id) on delete cascade,
  is_active       boolean not null default true,
  created_at      timestamptz not null default now(),
  created_by      uuid references auth.users(id),
  unique (group_id, user_id),
  foreign key (tenant_id, group_id)
    references public.resolver_group(tenant_id, group_id) on delete cascade
);
create index idx_group_member_user on public.group_member(tenant_id, user_id) where is_active;

-- A group member must hold an ACTIVE staff membership in the same tenant.
create or replace function public.enforce_group_member_staff()
returns trigger language plpgsql as $$
begin
  if new.is_active and not exists (
    select 1 from public.tenant_membership m
    where m.tenant_id = new.tenant_id
      and m.user_id   = new.user_id
      and m.is_active
      and m.role in ('agent','group_lead','tenant_admin')
  ) then
    raise exception 'group_member % is not an active agent/group_lead/tenant_admin of tenant %',
      new.user_id, new.tenant_id using errcode = '23514';
  end if;
  return new;
end $$;
create trigger trg_group_member_staff
  before insert or update on public.group_member
  for each row execute function public.enforce_group_member_staff();

-- The group lead must be a member of the tenant (staff) too.
create or replace function public.enforce_group_lead_staff()
returns trigger language plpgsql as $$
begin
  if new.lead_user_id is not null and not exists (
    select 1 from public.tenant_membership m
    where m.tenant_id = new.tenant_id and m.user_id = new.lead_user_id and m.is_active
      and m.role in ('group_lead','tenant_admin')
  ) then
    raise exception 'lead_user_id % must be an active group_lead/tenant_admin of tenant %',
      new.lead_user_id, new.tenant_id using errcode = '23514';
  end if;
  return new;
end $$;
create trigger trg_group_lead_staff
  before insert or update of lead_user_id on public.resolver_group
  for each row execute function public.enforce_group_lead_staff();

-- =========================================================
-- customer_manager_assignment: explicit customer association
-- =========================================================
create table public.customer_manager_assignment (
  assignment_id uuid primary key default uuid_generate_v4(),
  tenant_id     uuid not null,
  user_id       uuid not null references auth.users(id) on delete cascade,
  customer_id   uuid not null,
  is_active     boolean not null default true,
  created_at    timestamptz not null default now(),
  created_by    uuid references auth.users(id),
  unique (user_id, customer_id),
  foreign key (tenant_id, customer_id)
    references public.customer_organisation(tenant_id, customer_id) on delete cascade
);
create index idx_cma_user on public.customer_manager_assignment(tenant_id, user_id) where is_active;

-- =========================================================
-- permission_grant: explicit extra permissions (e.g. tickets.read_all)
-- =========================================================
create table public.permission_grant (
  grant_id    uuid primary key default uuid_generate_v4(),
  tenant_id   uuid not null references public.tenant(tenant_id) on delete cascade,
  user_id     uuid not null references auth.users(id) on delete cascade,
  permission  text not null,
  is_active   boolean not null default true,
  granted_by  uuid references auth.users(id),
  created_at  timestamptz not null default now(),
  unique (tenant_id, user_id, permission)
);

-- =========================================================
-- Ticket + related tenant-consistency constraints
-- NOT VALID: enforced for all new/updated rows without failing on legacy rows;
-- run `alter table ... validate constraint ...` after cleaning legacy data.
-- =========================================================
alter table public.ticket
  add constraint fk_ticket_group_tenant
  foreign key (tenant_id, group_id)
  references public.resolver_group(tenant_id, group_id) not valid;

alter table public.ticket
  add constraint fk_ticket_customer_tenant
  foreign key (tenant_id, customer_id)
  references public.customer_organisation(tenant_id, customer_id) not valid;

alter table public.ticket
  add constraint fk_ticket_contact_tenant
  foreign key (tenant_id, requester_contact_id)
  references public.customer_contact(tenant_id, contact_id) not valid;

alter table public.customer_contact
  add constraint fk_contact_site_tenant_customer
  foreign key (tenant_id, customer_id, site_id)
  references public.customer_site(tenant_id, customer_id, site_id) not valid;

alter table public.ticket_activity
  add constraint fk_activity_ticket_tenant
  foreign key (tenant_id, ticket_id)
  references public.ticket(tenant_id, ticket_id) not valid;

alter table public.attachment
  add constraint fk_attachment_ticket_tenant
  foreign key (tenant_id, ticket_id)
  references public.ticket(tenant_id, ticket_id) not valid;

alter table public.ticket_sla
  add constraint fk_ticket_sla_ticket_tenant
  foreign key (tenant_id, ticket_id)
  references public.ticket(tenant_id, ticket_id) not valid;

alter table public.ticket_sla
  add constraint fk_ticket_sla_policy_tenant
  foreign key (tenant_id, policy_id)
  references public.sla_policy(tenant_id, policy_id) not valid;

-- A customer's primary contact must belong to that customer.
-- (customer_contact has unique(tenant_id, contact_id) only; use a trigger.)
create or replace function public.enforce_primary_contact_same_customer()
returns trigger language plpgsql as $$
begin
  if new.primary_contact_id is not null and not exists (
    select 1 from public.customer_contact c
    where c.contact_id = new.primary_contact_id
      and c.customer_id = new.customer_id and c.tenant_id = new.tenant_id
  ) then
    raise exception 'primary_contact_id must be a contact of this customer' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger trg_customer_primary_contact
  before insert or update of primary_contact_id on public.customer_organisation
  for each row execute function public.enforce_primary_contact_same_customer();

-- A portal contact may be linked to at most one auth user per tenant.
create unique index if not exists uq_contact_user_per_tenant
  on public.customer_contact(tenant_id, user_id) where user_id is not null;

-- Assignee, when set, must be an active staff member of the ticket's tenant.
create or replace function public.enforce_ticket_assignee_staff()
returns trigger language plpgsql as $$
begin
  if new.assignee_user_id is not null and (tg_op = 'INSERT'
     or new.assignee_user_id is distinct from old.assignee_user_id) then
    if not exists (
      select 1 from public.tenant_membership m
      where m.tenant_id = new.tenant_id and m.user_id = new.assignee_user_id
        and m.is_active and m.role in ('agent','group_lead','tenant_admin')
    ) then
      raise exception 'assignee % is not active staff of tenant %',
        new.assignee_user_id, new.tenant_id using errcode = '23514';
    end if;
  end if;
  return new;
end $$;
create trigger trg_ticket_assignee_staff
  before insert or update of assignee_user_id on public.ticket
  for each row execute function public.enforce_ticket_assignee_staff();

-- =========================================================
-- Attachment visibility (internal files are never shown to clients)
-- =========================================================
alter table public.attachment
  add column if not exists is_internal boolean not null default false;

-- =========================================================
-- Tenant default settings (configurable; existing overrides win)
-- =========================================================
update public.tenant
set settings = jsonb_build_object(
      'reopen_window_days', 7,
      'ticket_channels', jsonb_build_array('portal','agent'),
      'email_intake_enabled', false,
      'supports_internal_employees', true,
      'supports_external_customers', true,
      'change_classes', jsonb_build_array('standard','normal','emergency')
    ) || settings;

alter table public.tenant alter column settings set default jsonb_build_object(
  'reopen_window_days', 7,
  'ticket_channels', jsonb_build_array('portal','agent'),
  'email_intake_enabled', false,
  'supports_internal_employees', true,
  'supports_external_customers', true,
  'change_classes', jsonb_build_array('standard','normal','emergency')
);

-- Default triage group for each existing tenant (idempotent).
insert into public.resolver_group (tenant_id, name, description, is_triage)
select t.tenant_id, 'Triage', 'Unrouted tickets enter here for classification and routing', true
from public.tenant t
where not exists (
  select 1 from public.resolver_group g where g.tenant_id = t.tenant_id and g.is_triage and g.is_active
);

-- New tenants get a triage group automatically.
create or replace function public.create_default_triage_group()
returns trigger language plpgsql as $$
begin
  insert into public.resolver_group (tenant_id, name, description, is_triage)
  values (new.tenant_id, 'Triage', 'Unrouted tickets enter here for classification and routing', true);
  return new;
end $$;
create trigger trg_tenant_default_triage
  after insert on public.tenant
  for each row execute function public.create_default_triage_group();
