-- 0013_tenant_isolation_gaps.sql
-- Closes the remaining places where a tenant-owned row could reference ANOTHER tenant's row.
-- Found by auditing every FK in 0001-0005 against the composite-key pattern introduced in 0006:
--   customer_site.customer_id, customer_contact.customer_id, attachment.activity_id, sla_policy.customer_id
-- were single-column FKs. Composite (tenant_id, id) FKs are added alongside them.
-- Added NOT VALID (enforced for all new/updated rows), then validated below when the data is clean.

alter table public.customer_site
  add constraint fk_site_customer_tenant
  foreign key (tenant_id, customer_id)
  references public.customer_organisation(tenant_id, customer_id) on delete cascade not valid;

alter table public.customer_contact
  add constraint fk_contact_customer_tenant
  foreign key (tenant_id, customer_id)
  references public.customer_organisation(tenant_id, customer_id) on delete cascade not valid;

alter table public.attachment
  add constraint fk_attachment_activity_tenant
  foreign key (tenant_id, activity_id)
  references public.ticket_activity(tenant_id, activity_id) on delete cascade not valid;

alter table public.sla_policy
  add constraint fk_sla_policy_customer_tenant
  foreign key (tenant_id, customer_id)
  references public.customer_organisation(tenant_id, customer_id) on delete cascade not valid;

-- An audit event can only point at a break-glass session of the SAME tenant (0012 added a
-- single-column FK; the session has unique (tenant_id, session_id)).
alter table public.audit_event
  add constraint fk_audit_bg_session_tenant
  foreign key (tenant_id, break_glass_session_id)
  references public.break_glass_session(tenant_id, session_id) not valid;

-- An attachment linked to an activity must belong to the SAME ticket as that activity.
create or replace function public.enforce_attachment_activity_same_ticket()
returns trigger language plpgsql set search_path = '' as $$
begin
  if new.activity_id is not null and not exists (
    select 1 from public.ticket_activity a
    where a.activity_id = new.activity_id and a.ticket_id = new.ticket_id and a.tenant_id = new.tenant_id
  ) then
    raise exception 'attachment activity must belong to the same ticket' using errcode = '23514';
  end if;
  return new;
end $$;
create trigger trg_attachment_activity_ticket
  before insert or update of activity_id, ticket_id on public.attachment
  for each row execute function public.enforce_attachment_activity_same_ticket();

-- Validate every NOT VALID constraint in public (0006-0013) that the existing data satisfies.
-- Constraints that legacy data violates stay NOT VALID (still enforced for new rows) and are
-- reported with a NOTICE so they can be cleaned up and validated manually.
do $$
declare r record;
begin
  for r in
    select c.conrelid::regclass as tbl, c.conname
    from pg_constraint c
    join pg_namespace n on n.oid = c.connamespace
    where n.nspname = 'public' and not c.convalidated
  loop
    begin
      execute format('alter table %s validate constraint %I', r.tbl, r.conname);
    exception when others then
      raise notice 'constraint % on % NOT validated (legacy rows violate it): %', r.conname, r.tbl, sqlerrm;
    end;
  end loop;
end $$;
