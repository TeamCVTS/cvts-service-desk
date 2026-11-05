-- 0012_decisions_breakglass_holidays_autoclose.sql
-- Phase-2 policy decisions: audited temporary break-glass access, ad-hoc / service-specific
-- holidays, automatic closure of resolved tickets. Additive only.

-- =========================================================
-- tenant settings: add auto-closure defaults (existing overrides win)
-- =========================================================
update public.tenant
set settings = jsonb_build_object('auto_close_days', 7, 'auto_close_warning_hours', 24) || settings;

alter table public.tenant alter column settings set default jsonb_build_object(
  'reopen_window_days', 7,
  'auto_close_days', 7,
  'auto_close_warning_hours', 24,
  'ticket_channels', jsonb_build_array('portal','agent'),
  'email_intake_enabled', false,
  'supports_internal_employees', true,
  'supports_external_customers', true,
  'change_classes', jsonb_build_array('standard','normal','emergency')
);

-- =========================================================
-- break-glass: temporary, reason-bound, audited platform-admin access to ONE tenant
-- Evidence rows are never deleted: no ON DELETE CASCADE from tenant/user.
-- =========================================================
create table public.break_glass_session (
  session_id    uuid primary key default uuid_generate_v4(),
  admin_user_id uuid not null references auth.users(id),
  tenant_id     uuid not null references public.tenant(tenant_id),
  reason        text not null check (char_length(btrim(reason)) >= 15),
  access_level  text not null default 'read' check (access_level in ('read','write')),
  started_at    timestamptz not null default now(),
  expires_at    timestamptz not null,
  ended_at      timestamptz,
  ended_by      uuid references auth.users(id),
  end_reason    text check (end_reason in ('expired','revoked','manual')),
  created_at    timestamptz not null default now(),
  unique (tenant_id, session_id),
  check (expires_at > started_at and expires_at <= started_at + interval '8 hours'),
  check ((ended_at is null) = (end_reason is null))
);
create index idx_bg_session_active on public.break_glass_session(admin_user_id, tenant_id) where ended_at is null;
create index idx_bg_session_tenant on public.break_glass_session(tenant_id, started_at desc);

-- Only an active platform_admin may open a session.
create or replace function public.enforce_break_glass_admin()
returns trigger language plpgsql set search_path = '' as $$
begin
  if not exists (
    select 1 from public.tenant_membership m
    where m.user_id = new.admin_user_id and m.role = 'platform_admin' and m.is_active
  ) then
    raise exception 'break-glass requires an active platform_admin' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger trg_bg_session_admin before insert on public.break_glass_session
  for each row execute function public.enforce_break_glass_admin();

-- Evidence is immutable: the only allowed change is closing the session once.
create or replace function public.guard_break_glass_session()
returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'DELETE' then
    raise exception 'break_glass_session rows cannot be deleted' using errcode = '42501';
  end if;
  if old.ended_at is not null
     or new.session_id    is distinct from old.session_id
     or new.admin_user_id is distinct from old.admin_user_id
     or new.tenant_id     is distinct from old.tenant_id
     or new.reason        is distinct from old.reason
     or new.access_level  is distinct from old.access_level
     or new.started_at    is distinct from old.started_at
     or new.expires_at    is distinct from old.expires_at then
    raise exception 'break_glass_session can only be ended, once' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger trg_bg_session_guard before update or delete on public.break_glass_session
  for each row execute function public.guard_break_glass_session();

-- Every request made under a session is recorded (method, path, outcome).
create table public.break_glass_action (
  action_id     uuid primary key default uuid_generate_v4(),
  session_id    uuid not null references public.break_glass_session(session_id),
  tenant_id     uuid not null,
  admin_user_id uuid not null references auth.users(id),
  occurred_at   timestamptz not null default now(),
  method        text not null,
  path          text not null,
  query         text,
  status_code   integer,
  foreign key (tenant_id, session_id) references public.break_glass_session(tenant_id, session_id)
);
create index idx_bg_action_session on public.break_glass_action(session_id, occurred_at);

create or replace function public.guard_break_glass_action()
returns trigger language plpgsql set search_path = '' as $$
begin
  if tg_op = 'DELETE' then
    raise exception 'break_glass_action rows cannot be deleted' using errcode = '42501';
  end if;
  -- the outcome may be filled in once; nothing else may change
  if old.status_code is not null
     or new.session_id is distinct from old.session_id or new.tenant_id is distinct from old.tenant_id
     or new.admin_user_id is distinct from old.admin_user_id or new.occurred_at is distinct from old.occurred_at
     or new.method is distinct from old.method or new.path is distinct from old.path
     or new.query is distinct from old.query then
    raise exception 'break_glass_action is append-only' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger trg_bg_action_guard before update or delete on public.break_glass_action
  for each row execute function public.guard_break_glass_action();

alter table public.break_glass_session enable row level security;   -- no policies: API only
alter table public.break_glass_action  enable row level security;

-- Tenant audit events made during a session point back to it.
alter table public.audit_event add column if not exists break_glass_session_id uuid
  references public.break_glass_session(session_id);
create index if not exists idx_audit_break_glass on public.audit_event(break_glass_session_id)
  where break_glass_session_id is not null;

-- =========================================================
-- holidays: once-off (ad-hoc), service-specific, deactivatable
-- =========================================================
alter table public.holiday
  add column if not exists service_id  uuid,
  add column if not exists is_active   boolean not null default true,
  add column if not exists is_adhoc    boolean not null default false,   -- seeded public holidays = false
  add column if not exists created_by  uuid references auth.users(id),
  add column if not exists updated_by  uuid references auth.users(id),
  add column if not exists updated_at  timestamptz not null default now();

alter table public.holiday
  add constraint fk_holiday_service_tenant
  foreign key (tenant_id, service_id) references public.service(tenant_id, service_id);
-- service-specific holidays are once-off by definition
alter table public.holiday
  add constraint chk_holiday_service_adhoc check (service_id is null or is_adhoc);

-- One ACTIVE holiday per calendar/date/scope (a deactivated row may coexist with a new one).
alter table public.holiday drop constraint if exists holiday_calendar_id_holiday_date_key;
create unique index uq_holiday_scope on public.holiday (
  calendar_id, holiday_date, coalesce(service_id, '00000000-0000-0000-0000-000000000000'::uuid)
) where is_active;
create index idx_holiday_calendar on public.holiday(tenant_id, calendar_id, holiday_date) where is_active;
create trigger trg_holiday_updated before update on public.holiday
  for each row execute function public.touch_updated_at();

-- =========================================================
-- automatic closure bookkeeping (per resolution cycle)
-- =========================================================
alter table public.ticket_resolution_history
  add column if not exists auto_close_warned_at timestamptz,
  add column if not exists closed_reason text
    check (closed_reason in ('requester_confirmed','staff','auto_closed'));
create index idx_resolution_open_resolved on public.ticket_resolution_history(tenant_id, resolved_at)
  where reopened_at is null and resolved_at is not null and closed_at is null;
