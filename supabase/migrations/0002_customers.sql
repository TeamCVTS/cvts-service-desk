-- 0002_customers.sql
-- Customer organisations, sites, contacts. All tenant-scoped.

-- =========================================================
-- customer_organisation
-- =========================================================
create table public.customer_organisation (
  customer_id        uuid primary key default uuid_generate_v4(),
  tenant_id          uuid not null references public.tenant(tenant_id) on delete cascade,
  code               text not null,
  name               text not null,
  status             text not null default 'active' check (status in ('active','inactive')),
  primary_contact_id uuid,
  notes              text,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now(),
  created_by         uuid references auth.users(id),
  updated_by         uuid references auth.users(id),
  unique (tenant_id, code)
);

create index idx_customer_org_tenant        on public.customer_organisation(tenant_id);
create index idx_customer_org_tenant_status on public.customer_organisation(tenant_id, status);

-- =========================================================
-- customer_site
-- =========================================================
create table public.customer_site (
  site_id      uuid primary key default uuid_generate_v4(),
  tenant_id    uuid not null references public.tenant(tenant_id) on delete cascade,
  customer_id  uuid not null references public.customer_organisation(customer_id) on delete cascade,
  name         text not null,
  address      text,
  time_zone    text,
  is_active    boolean not null default true,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create index idx_customer_site_tenant   on public.customer_site(tenant_id);
create index idx_customer_site_customer on public.customer_site(customer_id);

-- =========================================================
-- customer_contact
-- =========================================================
create table public.customer_contact (
  contact_id   uuid primary key default uuid_generate_v4(),
  tenant_id    uuid not null references public.tenant(tenant_id) on delete cascade,
  customer_id  uuid not null references public.customer_organisation(customer_id) on delete cascade,
  site_id      uuid references public.customer_site(site_id) on delete set null,
  name         text not null,
  email        text not null,
  phone        text,
  role         text,
  is_active    boolean not null default true,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now()
);

create index idx_customer_contact_tenant   on public.customer_contact(tenant_id);
create index idx_customer_contact_customer on public.customer_contact(customer_id);
create index idx_customer_contact_email    on public.customer_contact(tenant_id, lower(email));

-- Backfill the customer.primary_contact_id FK
alter table public.customer_organisation
  add constraint fk_customer_primary_contact
  foreign key (primary_contact_id)
  references public.customer_contact(contact_id)
  on delete set null;

-- =========================================================
-- RLS
-- =========================================================
alter table public.customer_organisation enable row level security;
alter table public.customer_site         enable row level security;
alter table public.customer_contact      enable row level security;

create policy customer_org_read on public.customer_organisation
  for select using (tenant_id = public.current_tenant());

create policy customer_site_read on public.customer_site
  for select using (tenant_id = public.current_tenant());

create policy customer_contact_read on public.customer_contact
  for select using (tenant_id = public.current_tenant());

-- Writes are performed by the API using the service role.