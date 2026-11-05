-- 0009_sla_calendar_history.sql
-- Business calendars + holidays, SLA policy extensions, pause history,
-- ticket resolution cycles (reopen-safe), group transfer history.

-- =========================================================
-- business_calendar / hours / holiday  (all configurable per tenant)
-- =========================================================
create table public.business_calendar (
  calendar_id uuid primary key default uuid_generate_v4(),
  tenant_id   uuid not null references public.tenant(tenant_id) on delete cascade,
  name        text not null,
  time_zone   text not null default 'Africa/Johannesburg',
  is_24x7     boolean not null default false,
  is_default  boolean not null default false,
  created_at  timestamptz not null default now(),
  updated_at  timestamptz not null default now(),
  unique (tenant_id, calendar_id)
);
create unique index uq_business_calendar_default on public.business_calendar(tenant_id) where is_default;
create unique index uq_business_calendar_name on public.business_calendar(tenant_id, lower(name));
create trigger trg_business_calendar_updated before update on public.business_calendar
  for each row execute function public.touch_updated_at();

-- weekday: 0 = Monday ... 6 = Sunday (Python/ISO-1 convention). Several windows per day allowed.
create table public.business_calendar_hours (
  tenant_id   uuid not null,
  calendar_id uuid not null,
  weekday     smallint not null check (weekday between 0 and 6),
  start_time  time not null,
  end_time    time not null,
  primary key (calendar_id, weekday, start_time),
  foreign key (tenant_id, calendar_id)
    references public.business_calendar(tenant_id, calendar_id) on delete cascade,
  check (end_time > start_time)
);
-- NOTE: overlapping windows on the same weekday are rejected by the API (not by an exclusion constraint).

create table public.holiday (
  holiday_id   uuid primary key default uuid_generate_v4(),
  tenant_id    uuid not null,
  calendar_id  uuid not null,
  holiday_date date not null,
  name         text not null,
  created_at   timestamptz not null default now(),
  unique (calendar_id, holiday_date),
  foreign key (tenant_id, calendar_id)
    references public.business_calendar(tenant_id, calendar_id) on delete cascade
);

-- Default calendar: Mon-Fri 08:00-17:00 Africa/Johannesburg + South African public
-- holidays 2025-2028 (Sunday holidays carry a Monday "observed" entry).
-- Ad-hoc national holidays (e.g. election days) are NOT included: add them via the API.
create or replace function public.seed_default_calendar(p_tenant_id uuid)
returns uuid language plpgsql as $$
declare v_cal uuid; v_tz text;
begin
  select coalesce(time_zone, 'Africa/Johannesburg') into v_tz from public.tenant where tenant_id = p_tenant_id;
  insert into public.business_calendar (tenant_id, name, time_zone, is_default)
  values (p_tenant_id, 'Standard business hours', v_tz, true)
  returning calendar_id into v_cal;

  insert into public.business_calendar_hours (tenant_id, calendar_id, weekday, start_time, end_time)
  select p_tenant_id, v_cal, d, time '08:00', time '17:00' from generate_series(0,4) d;

  insert into public.holiday (tenant_id, calendar_id, holiday_date, name)
  select p_tenant_id, v_cal, h.d::date, h.n
  from (values
    ('2025-01-01', 'New Year''s Day'),
    ('2025-03-21', 'Human Rights Day'),
    ('2025-04-18', 'Good Friday'),
    ('2025-04-21', 'Family Day'),
    ('2025-04-27', 'Freedom Day'),
    ('2025-04-28', 'Freedom Day (observed)'),
    ('2025-05-01', 'Workers'' Day'),
    ('2025-06-16', 'Youth Day'),
    ('2025-08-09', 'National Women''s Day'),
    ('2025-09-24', 'Heritage Day'),
    ('2025-12-16', 'Day of Reconciliation'),
    ('2025-12-25', 'Christmas Day'),
    ('2025-12-26', 'Day of Goodwill'),
    ('2026-01-01', 'New Year''s Day'),
    ('2026-03-21', 'Human Rights Day'),
    ('2026-04-03', 'Good Friday'),
    ('2026-04-06', 'Family Day'),
    ('2026-04-27', 'Freedom Day'),
    ('2026-05-01', 'Workers'' Day'),
    ('2026-06-16', 'Youth Day'),
    ('2026-08-09', 'National Women''s Day'),
    ('2026-08-10', 'National Women''s Day (observed)'),
    ('2026-09-24', 'Heritage Day'),
    ('2026-12-16', 'Day of Reconciliation'),
    ('2026-12-25', 'Christmas Day'),
    ('2026-12-26', 'Day of Goodwill'),
    ('2027-01-01', 'New Year''s Day'),
    ('2027-03-21', 'Human Rights Day'),
    ('2027-03-22', 'Human Rights Day (observed)'),
    ('2027-03-26', 'Good Friday'),
    ('2027-03-29', 'Family Day'),
    ('2027-04-27', 'Freedom Day'),
    ('2027-05-01', 'Workers'' Day'),
    ('2027-06-16', 'Youth Day'),
    ('2027-08-09', 'National Women''s Day'),
    ('2027-09-24', 'Heritage Day'),
    ('2027-12-16', 'Day of Reconciliation'),
    ('2027-12-25', 'Christmas Day'),
    ('2027-12-26', 'Day of Goodwill'),
    ('2027-12-27', 'Day of Goodwill (observed)'),
    ('2028-01-01', 'New Year''s Day'),
    ('2028-03-21', 'Human Rights Day'),
    ('2028-04-14', 'Good Friday'),
    ('2028-04-17', 'Family Day'),
    ('2028-04-27', 'Freedom Day'),
    ('2028-05-01', 'Workers'' Day'),
    ('2028-06-16', 'Youth Day'),
    ('2028-08-09', 'National Women''s Day'),
    ('2028-09-24', 'Heritage Day'),
    ('2028-09-25', 'Heritage Day (observed)'),
    ('2028-12-16', 'Day of Reconciliation'),
    ('2028-12-25', 'Christmas Day'),
    ('2028-12-26', 'Day of Goodwill')
  ) as h(d, n);
  return v_cal;
end $$;

-- existing tenants
select public.seed_default_calendar(t.tenant_id)
from public.tenant t
where not exists (select 1 from public.business_calendar c where c.tenant_id = t.tenant_id);

-- new tenants
create or replace function public.tenant_seed_calendar_trg()
returns trigger language plpgsql as $$
begin
  perform public.seed_default_calendar(new.tenant_id);
  return new;
end $$;
create trigger trg_tenant_default_calendar
  after insert on public.tenant
  for each row execute function public.tenant_seed_calendar_trg();

-- =========================================================
-- sla_policy extensions
-- =========================================================
alter table public.sla_policy
  add column if not exists calendar_id uuid,
  add column if not exists warning_percent integer not null default 80,
  add column if not exists pause_statuses text[] not null default '{}',
  add column if not exists reopen_resolution_minutes integer;

alter table public.sla_policy
  add constraint fk_sla_policy_calendar_tenant
  foreign key (tenant_id, calendar_id) references public.business_calendar(tenant_id, calendar_id);
alter table public.sla_policy
  add constraint chk_sla_policy_targets check (
    response_minutes > 0 and resolution_minutes > 0
    and (reopen_resolution_minutes is null or reopen_resolution_minutes > 0)) not valid;
alter table public.sla_policy
  add constraint chk_sla_policy_warning check (warning_percent between 1 and 99);
-- Only statuses that can legitimately pause a clock may be listed.
alter table public.sla_policy
  add constraint chk_sla_policy_pause_statuses check (
    pause_statuses <@ array['waiting_on_requester','waiting_on_third_party']::text[]);

-- Reject ambiguous overlapping rules: one ACTIVE policy per exact scope.
-- Legacy duplicates: deactivate older rows so the index can be created (reported below).
do $$
declare r record;
begin
  for r in
    select policy_id from (
      select policy_id,
             row_number() over (
               partition by tenant_id,
                            coalesce(customer_id,'00000000-0000-0000-0000-000000000000'::uuid),
                            coalesce(service_id,'00000000-0000-0000-0000-000000000000'::uuid),
                            coalesce(ticket_type,''), coalesce(priority,'')
               order by created_at desc, policy_id) rn
      from public.sla_policy where is_active) x
    where rn > 1
  loop
    update public.sla_policy set is_active = false where policy_id = r.policy_id;
    raise notice 'Deactivated duplicate SLA policy % (ambiguous scope)', r.policy_id;
  end loop;
end $$;

create unique index uq_sla_policy_active_scope on public.sla_policy (
  tenant_id,
  coalesce(customer_id,'00000000-0000-0000-0000-000000000000'::uuid),
  coalesce(service_id,'00000000-0000-0000-0000-000000000000'::uuid),
  coalesce(ticket_type,''),
  coalesce(priority,'')
) where is_active;

-- =========================================================
-- ticket_sla extensions: warning times + permanent breach evidence
-- =========================================================
alter table public.ticket_sla
  add column if not exists calendar_id uuid,
  add column if not exists response_warning_at timestamptz,
  add column if not exists resolution_warning_at timestamptz,
  add column if not exists response_breached_at timestamptz,
  add column if not exists resolution_breached_at timestamptz;

-- =========================================================
-- sla_pause: every pause interval, with reason
-- =========================================================
create table public.sla_pause (
  pause_id    uuid primary key default uuid_generate_v4(),
  tenant_id   uuid not null,
  ticket_id   uuid not null,
  status      text not null,
  reason      text,
  started_at  timestamptz not null,
  ended_at    timestamptz,
  created_at  timestamptz not null default now(),
  foreign key (tenant_id, ticket_id) references public.ticket(tenant_id, ticket_id) on delete cascade,
  check (ended_at is null or ended_at >= started_at)
);
create unique index uq_sla_pause_one_open on public.sla_pause(ticket_id) where ended_at is null;
create index idx_sla_pause_ticket on public.sla_pause(tenant_id, ticket_id, started_at);

-- =========================================================
-- ticket.first_resolved_at: the ORIGINAL resolution (never cleared)
-- =========================================================
alter table public.ticket add column if not exists first_resolved_at timestamptz;
update public.ticket set first_resolved_at = resolved_at
where first_resolved_at is null and resolved_at is not null;

-- =========================================================
-- ticket_resolution_history: one row per resolution cycle.
--   cycle 1 opens at ticket creation; each reopen closes the cycle and opens the next.
-- =========================================================
create table public.ticket_resolution_history (
  history_id         uuid primary key default uuid_generate_v4(),
  tenant_id          uuid not null,
  ticket_id          uuid not null,
  cycle_no           integer not null check (cycle_no >= 1),
  opened_at          timestamptz not null,
  opened_reason      text,
  opened_by          uuid references auth.users(id),
  resolved_at        timestamptz,
  resolved_by        uuid references auth.users(id),
  resolution_summary text,
  closed_at          timestamptz,
  closed_by          uuid references auth.users(id),
  reopened_at        timestamptz,
  reopened_by        uuid references auth.users(id),
  reopen_reason      text,
  resolution_due_at  timestamptz,
  sla_result         text check (sla_result in ('running','met','breached','excluded')),
  created_at         timestamptz not null default now(),
  unique (ticket_id, cycle_no),
  foreign key (tenant_id, ticket_id) references public.ticket(tenant_id, ticket_id) on delete cascade,
  check (resolved_at is null or resolved_at >= opened_at)
);
create index idx_resolution_history_ticket on public.ticket_resolution_history(tenant_id, ticket_id, cycle_no);
-- At most one open (not yet reopened) cycle per ticket.
create unique index uq_resolution_history_one_open
  on public.ticket_resolution_history(ticket_id) where reopened_at is null;

-- Start cycle 1 whenever a ticket is inserted (covers seed data and API inserts).
create or replace function public.ticket_init_resolution_cycle()
returns trigger language plpgsql as $$
begin
  insert into public.ticket_resolution_history
    (tenant_id, ticket_id, cycle_no, opened_at, opened_by,
     resolved_at, resolution_summary, closed_at)
  values (new.tenant_id, new.ticket_id, 1, new.created_at, new.created_by,
          new.resolved_at, new.resolution_summary, new.closed_at);
  if new.resolved_at is not null and new.first_resolved_at is null then
    update public.ticket set first_resolved_at = new.resolved_at where ticket_id = new.ticket_id;
  end if;
  return new;
end $$;
create trigger trg_ticket_init_cycle
  after insert on public.ticket
  for each row execute function public.ticket_init_resolution_cycle();

-- Backfill cycle 1 for tickets that already exist (current resolution state only;
-- earlier reopen cycles of legacy tickets were never recorded and cannot be reconstructed).
insert into public.ticket_resolution_history
  (tenant_id, ticket_id, cycle_no, opened_at, opened_by, resolved_at, resolution_summary, closed_at)
select t.tenant_id, t.ticket_id, 1, t.created_at, t.created_by, t.resolved_at, t.resolution_summary, t.closed_at
from public.ticket t
where not exists (select 1 from public.ticket_resolution_history h where h.ticket_id = t.ticket_id);

-- Evidence guard: history is append-only; once set, resolution facts cannot change or be removed.
create or replace function public.guard_resolution_history()
returns trigger language plpgsql as $$
begin
  if tg_op = 'DELETE' then
    raise exception 'ticket_resolution_history rows cannot be deleted' using errcode = '42501';
  end if;
  if (old.resolved_at        is not null and new.resolved_at        is distinct from old.resolved_at)
  or (old.resolved_by        is not null and new.resolved_by        is distinct from old.resolved_by)
  or (old.resolution_summary is not null and new.resolution_summary is distinct from old.resolution_summary)
  or (old.reopened_at        is not null and new.reopened_at        is distinct from old.reopened_at)
  or (old.reopened_by        is not null and new.reopened_by        is distinct from old.reopened_by)
  or (new.opened_at is distinct from old.opened_at)
  or (new.cycle_no  is distinct from old.cycle_no)
  or (new.ticket_id is distinct from old.ticket_id) then
    raise exception 'historical resolution evidence cannot be overwritten' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger trg_guard_resolution_history
  before update or delete on public.ticket_resolution_history
  for each row execute function public.guard_resolution_history();

-- Ticket creation time can never change.
create or replace function public.guard_ticket_created_at()
returns trigger language plpgsql as $$
begin
  if new.created_at is distinct from old.created_at
     or new.reference is distinct from old.reference
     or new.tenant_id is distinct from old.tenant_id then
    raise exception 'ticket created_at, reference and tenant_id are immutable' using errcode = '42501';
  end if;
  if old.first_resolved_at is not null and new.first_resolved_at is distinct from old.first_resolved_at then
    raise exception 'ticket first_resolved_at is immutable once set' using errcode = '42501';
  end if;
  return new;
end $$;
create trigger trg_guard_ticket_immutable
  before update on public.ticket
  for each row execute function public.guard_ticket_created_at();

-- =========================================================
-- ticket_group_history: every transfer, with reason; never deletes ticket age.
-- =========================================================
create table public.ticket_group_history (
  history_id     uuid primary key default uuid_generate_v4(),
  tenant_id      uuid not null,
  ticket_id      uuid not null,
  from_group_id  uuid,
  to_group_id    uuid not null,
  reason         text not null check (btrim(reason) <> ''),
  transferred_by uuid references auth.users(id),
  transferred_at timestamptz not null default now(),
  foreign key (tenant_id, ticket_id)   references public.ticket(tenant_id, ticket_id) on delete cascade,
  foreign key (tenant_id, from_group_id) references public.resolver_group(tenant_id, group_id),
  foreign key (tenant_id, to_group_id)   references public.resolver_group(tenant_id, group_id)
);
create index idx_group_history_ticket on public.ticket_group_history(tenant_id, ticket_id, transferred_at);
