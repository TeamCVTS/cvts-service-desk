-- 0010_rls_audit_hardening.sql
-- Defence in depth for direct database/REST access.
--
-- Architecture: ALL business-data access goes through the API, which connects with
-- a privileged role (bypasses RLS) and enforces roles/groups/customers itself.
-- The web app uses supabase-js ONLY for authentication.
--
-- FINDING (fixed here): policies from 0001-0005 allowed ANY authenticated user whose JWT
-- carried a tenant_id claim to SELECT every ticket, internal note, customer and
-- attachment of the tenant straight through the Supabase REST API, bypassing the
-- API's requester/internal-note filtering. They are dropped. With RLS enabled and no
-- policy, anon/authenticated roles are denied by default.

-- ---------- drop over-broad read policies (policy objects only; no data touched) ----------
drop policy if exists tenant_read_own        on public.tenant;
drop policy if exists membership_read_own    on public.tenant_membership;
drop policy if exists audit_read_tenant      on public.audit_event;
drop policy if exists customer_org_read      on public.customer_organisation;
drop policy if exists customer_site_read     on public.customer_site;
drop policy if exists customer_contact_read  on public.customer_contact;
drop policy if exists tenant_ticket_seq_own  on public.tenant_ticket_seq;
drop policy if exists ticket_read            on public.ticket;
drop policy if exists activity_read          on public.ticket_activity;
drop policy if exists attachment_read        on public.attachment;
drop policy if exists sla_policy_read        on public.sla_policy;
drop policy if exists ticket_sla_read        on public.ticket_sla;

-- ---------- enable RLS on every Phase-2 table (no policies => deny by default) ----------
alter table public.app_user                     enable row level security;
alter table public.resolver_group               enable row level security;
alter table public.group_member                 enable row level security;
alter table public.customer_manager_assignment  enable row level security;
alter table public.permission_grant             enable row level security;
alter table public.service                      enable row level security;
alter table public.catalogue_category           enable row level security;
alter table public.catalogue_item               enable row level security;
alter table public.catalogue_form_field         enable row level security;
alter table public.service_request_submission   enable row level security;
alter table public.service_request_answer       enable row level security;
alter table public.approval                     enable row level security;
alter table public.knowledge_article            enable row level security;
alter table public.knowledge_article_version    enable row level security;
alter table public.knowledge_article_feedback   enable row level security;
alter table public.ticket_knowledge_link        enable row level security;
alter table public.change_record                enable row level security;
alter table public.notification                 enable row level security;
alter table public.business_calendar            enable row level security;
alter table public.business_calendar_hours      enable row level security;
alter table public.holiday                      enable row level security;
alter table public.sla_pause                    enable row level security;
alter table public.ticket_resolution_history    enable row level security;
alter table public.ticket_group_history         enable row level security;

-- ---------- the only direct-read policies: a user's own identity rows ----------
create policy app_user_read_self on public.app_user
  for select using (user_id = auth.uid());
create policy membership_read_self on public.tenant_membership
  for select using (user_id = auth.uid());

-- ---------- strip default Supabase table grants from API-only roles ----------
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    revoke all on all tables in schema public from anon;
  end if;
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    revoke all on all tables in schema public from authenticated;
    grant select on public.app_user, public.tenant_membership to authenticated;
  end if;
end $$;

-- ---------- audit trail is append-only ----------
create or replace function public.audit_event_append_only()
returns trigger language plpgsql as $$
begin
  raise exception 'audit_event is append-only (% not permitted)', tg_op using errcode = '42501';
end $$;
create trigger trg_audit_event_no_update
  before update or delete on public.audit_event
  for each row execute function public.audit_event_append_only();
create trigger trg_audit_event_no_truncate
  before truncate on public.audit_event
  for each statement execute function public.audit_event_append_only();

-- ---------- ticket timeline entries are immutable (no edits) ----------
create or replace function public.ticket_activity_no_update()
returns trigger language plpgsql as $$
begin
  raise exception 'ticket_activity entries cannot be edited' using errcode = '42501';
end $$;
create trigger trg_ticket_activity_no_update
  before update on public.ticket_activity
  for each row execute function public.ticket_activity_no_update();

-- ---------- helper indexes for scoped queues ----------
create index if not exists idx_ticket_tenant_group_status on public.ticket(tenant_id, group_id, status);
create index if not exists idx_ticket_tenant_requester   on public.ticket(tenant_id, requester_contact_id);
create index if not exists idx_ticket_sla_due            on public.ticket_sla(tenant_id, resolution_due_at);
