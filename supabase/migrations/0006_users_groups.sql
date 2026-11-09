-- 0006_users_groups.sql
-- Person profiles (display name for every auth user), resolver groups and
-- group membership. Profiles are what the admin "Users" screen manages.

create table public.user_profile (
  user_id     uuid primary key references auth.users(id) on delete cascade,
  tenant_id   uuid not null references public.tenant(tenant_id) on delete cascade,
  email       text not null,
  full_name   text not null,
  is_active   boolean not null default true,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now()
);
create index idx_user_profile_tenant on public.user_profile(tenant_id);
create unique index uq_user_profile_tenant_email on public.user_profile(tenant_id, lower(email));

create trigger trg_user_profile_updated
  before update on public.user_profile
  for each row execute function public.touch_updated_at();

create table public.resolver_group (
  group_id     uuid primary key default gen_random_uuid(),
  tenant_id    uuid not null references public.tenant(tenant_id) on delete cascade,
  name         text not null,
  description  text,
  lead_user_id uuid references auth.users(id) on delete set null,
  is_active    boolean not null default true,
  created_at   timestamptz not null default now(),
  updated_at   timestamptz not null default now(),
  unique (tenant_id, name)
);
create index idx_resolver_group_tenant on public.resolver_group(tenant_id);

create trigger trg_resolver_group_updated
  before update on public.resolver_group
  for each row execute function public.touch_updated_at();

create table public.group_member (
  group_id   uuid not null references public.resolver_group(group_id) on delete cascade,
  user_id    uuid not null references auth.users(id) on delete cascade,
  tenant_id  uuid not null references public.tenant(tenant_id) on delete cascade,
  primary key (group_id, user_id)
);
create index idx_group_member_user on public.group_member(user_id);

-- tickets already carry group_id (0003); now give it a real FK
alter table public.ticket
  add constraint fk_ticket_group
  foreign key (group_id) references public.resolver_group(group_id) on delete set null;
create index idx_ticket_tenant_group on public.ticket(tenant_id, group_id);

alter table public.user_profile  enable row level security;
alter table public.resolver_group enable row level security;
alter table public.group_member   enable row level security;

create policy user_profile_read on public.user_profile
  for select using (tenant_id = public.current_tenant());
create policy resolver_group_read on public.resolver_group
  for select using (tenant_id = public.current_tenant());
create policy group_member_read on public.group_member
  for select using (tenant_id = public.current_tenant());
-- Writes are performed by the API using the service role.
