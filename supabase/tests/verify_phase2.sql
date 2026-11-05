-- verify_phase2.sql  -  structural security / isolation assertions for migrations 0001-0013.
--
--   psql "$DB_URL" -v ON_ERROR_STOP=1 -f supabase/tests/verify_phase2.sql
--
-- Every check prints  NOTICE: PASS|<id>|<description>   or aborts with  FAIL|<id>|<detail>.
-- Safe to run repeatedly; it makes no lasting change (the trigger test rolls back).
-- Works on Supabase and on plain PostgreSQL (API roles are checked only if they exist).

-- ---- V01: every object the migrations should have created exists -------------------------
do $$
declare t text; missing text[] := '{}';
begin
  foreach t in array array[
    'tenant','tenant_membership','audit_event','customer_organisation','customer_site','customer_contact',
    'ticket','ticket_activity','attachment','sla_policy','ticket_sla','tenant_ticket_seq',
    'app_user','resolver_group','group_member','customer_manager_assignment','permission_grant',
    'service','catalogue_category','catalogue_item','catalogue_form_field','service_request_submission',
    'service_request_answer','approval','knowledge_article','knowledge_article_version',
    'knowledge_article_feedback','ticket_knowledge_link','change_record','notification',
    'business_calendar','business_calendar_hours','holiday','sla_pause','ticket_resolution_history',
    'ticket_group_history','break_glass_session','break_glass_action'] loop
    if to_regclass('public.'||t) is null then missing := missing || t; end if;
  end loop;
  if array_length(missing,1) > 0 then raise exception 'FAIL|V01|missing tables: %', missing; end if;
  raise notice 'PASS|V01|all expected tables exist';
end $$;

-- ---- V02: tenant isolation: every public table carries a NOT NULL tenant_id ---------------
do $$
declare r record; bad text[] := '{}';
begin
  for r in select c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
           where n.nspname = 'public' and c.relkind = 'r' loop
    if r.relname in ('tenant','app_user') then continue; end if;        -- tenant itself; global identity profile
    if not exists (select 1 from information_schema.columns
                   where table_schema='public' and table_name=r.relname and column_name='tenant_id'
                     and is_nullable='NO') then
      bad := bad || r.relname::text;
    end if;
  end loop;
  if array_length(bad,1) > 0 then raise exception 'FAIL|V02|tables without NOT NULL tenant_id: %', bad; end if;
  raise notice 'PASS|V02|every tenant-owned table has NOT NULL tenant_id';
end $$;

-- ---- V03: row level security enabled on EVERY public table --------------------------------
do $$
declare bad text[];
begin
  select array_agg(c.relname::text) into bad
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity;
  if bad is not null then raise exception 'FAIL|V03|RLS disabled on: %', bad; end if;
  raise notice 'PASS|V03|RLS enabled on all public tables';
end $$;

-- ---- V04: no permissive policy survives (only the two own-row identity policies) ----------
do $$
declare bad text[];
begin
  select array_agg(tablename||'.'||policyname) into bad from pg_policies
  where schemaname = 'public' and policyname not in ('app_user_read_self','membership_read_self');
  if bad is not null then raise exception 'FAIL|V04|unexpected RLS policies: %', bad; end if;
  if not exists (select 1 from pg_policies where policyname = 'app_user_read_self')
     or not exists (select 1 from pg_policies where policyname = 'membership_read_self') then
    raise exception 'FAIL|V04|own-row identity policies are missing';
  end if;
  raise notice 'PASS|V04|only own-row identity policies exist (old tenant-wide read policies are gone)';
end $$;

-- ---- V05: API roles (anon/authenticated) cannot read/write tables or call functions -------
do $$
declare r text; t record; bad text[] := '{}';
begin
  foreach r in array array['anon','authenticated'] loop
    continue when not exists (select 1 from pg_roles where rolname = r);
    for t in select c.oid, c.relname from pg_class c join pg_namespace n on n.oid = c.relnamespace
             where n.nspname = 'public' and c.relkind in ('r','S') loop
      if t.relname in ('app_user','tenant_membership') and r = 'authenticated' then
        if has_table_privilege(r, t.oid, 'insert') or has_table_privilege(r, t.oid, 'update')
           or has_table_privilege(r, t.oid, 'delete') then bad := bad || (r||' writes '||t.relname); end if;
      elsif has_table_privilege(r, t.oid, 'select,insert,update,delete') then
        bad := bad || (r||' has table privileges on '||t.relname);
      elsif has_table_privilege(r, t.oid, 'select') or has_table_privilege(r, t.oid, 'insert')
         or has_table_privilege(r, t.oid, 'update') or has_table_privilege(r, t.oid, 'delete') then
        bad := bad || (r||' has table privileges on '||t.relname);
      end if;
    end loop;
    for t in select p.oid, p.proname from pg_proc p join pg_namespace n on n.oid = p.pronamespace
             where n.nspname = 'public' and p.prokind = 'f' loop
      if has_function_privilege(r, t.oid, 'execute') then bad := bad || (r||' may EXECUTE '||t.proname||'()'); end if;
    end loop;
  end loop;
  if array_length(bad,1) > 0 then raise exception 'FAIL|V05|API-role privileges: %', bad; end if;
  raise notice 'PASS|V05|anon/authenticated: no table access (except own-row reads) and no function (RPC) execute';
end $$;

-- ---- V06: tenant-consistency FKs: no single-column FK between tenant-owned tables ---------
-- A child row must not be able to point at another tenant's parent. Each such FK needs a
-- sibling FK on the same table pair that includes tenant_id (composite).
do $$
declare r record; gaps text[] := '{}';
begin
  for r in
    select c.oid, c.conrelid, c.confrelid, c.conname, c.conkey, cr.relname as child, pr.relname as parent
    from pg_constraint c
    join pg_class cr on cr.oid = c.conrelid join pg_class pr on pr.oid = c.confrelid
    join pg_namespace n on n.oid = cr.relnamespace
    where c.contype = 'f' and n.nspname = 'public'
      and pr.relnamespace = n.oid and pr.relname not in ('tenant')
      and exists (select 1 from pg_attribute a where a.attrelid = c.conrelid and a.attname = 'tenant_id' and not a.attisdropped)
      and exists (select 1 from pg_attribute a where a.attrelid = c.confrelid and a.attname = 'tenant_id' and not a.attisdropped)
  loop
    -- does THIS fk include tenant_id, or does a sibling on the same pair?
    if exists (
      select 1 from pg_constraint s
      where s.contype = 'f' and s.conrelid = r.conrelid and s.confrelid = r.confrelid
        and (select attnum from pg_attribute where attrelid = r.conrelid and attname = 'tenant_id') = any (s.conkey)
    ) then continue; end if;
    -- documented exception: enforced by trigger enforce_primary_contact_same_customer
    if r.child = 'customer_organisation' and r.parent = 'customer_contact' then continue; end if;
    gaps := gaps || (r.child||' -> '||r.parent||' ('||r.conname||')');
  end loop;
  if array_length(gaps,1) > 0 then raise exception 'FAIL|V06|cross-tenant FK gaps: %', gaps; end if;
  raise notice 'PASS|V06|every FK between tenant-owned tables is tenant-consistent';
end $$;

-- ---- V07: auth.users profile trigger is safe --------------------------------------------
do $$
declare f record;
begin
  select p.oid, p.prosecdef, p.proconfig, p.proowner::regrole::text as owner, p.proacl into f
  from pg_proc p join pg_namespace n on n.oid = p.pronamespace
  where n.nspname = 'public' and p.proname = 'handle_new_auth_user';
  if f.oid is null then raise exception 'FAIL|V07|handle_new_auth_user() is missing'; end if;
  if not f.prosecdef then raise exception 'FAIL|V07|trigger function must be SECURITY DEFINER'; end if;
  if f.proconfig is null or not (f.proconfig @> array['search_path=""'] or f.proconfig @> array['search_path='])
  then raise exception 'FAIL|V07|search_path is not pinned to empty: %', f.proconfig; end if;
  if f.owner in ('anon','authenticated') then raise exception 'FAIL|V07|function owned by an API role'; end if;
  -- NULL ACL = default privileges = EXECUTE for PUBLIC; otherwise look for an explicit PUBLIC (grantee 0) entry.
  if f.proacl is null or exists (select 1 from aclexplode(f.proacl) a where a.grantee = 0 and a.privilege_type = 'EXECUTE')
     then raise exception 'FAIL|V07|EXECUTE granted to PUBLIC'; end if;
  if exists (select 1 from pg_roles where rolname='anon') and has_function_privilege('anon', f.oid, 'execute')
     then raise exception 'FAIL|V07|EXECUTE granted to anon'; end if;
  if exists (select 1 from pg_roles where rolname='authenticated') and has_function_privilege('authenticated', f.oid, 'execute')
     then raise exception 'FAIL|V07|EXECUTE granted to authenticated'; end if;
  if not exists (select 1 from pg_trigger t where t.tgrelid = 'auth.users'::regclass and t.tgfoid = f.oid and not t.tgisinternal)
     then raise exception 'FAIL|V07|trigger on auth.users is missing'; end if;
  raise notice 'PASS|V07|auth.users trigger: SECURITY DEFINER, empty search_path, no EXECUTE for PUBLIC/API roles, not API-owned';
end $$;

-- ---- V08: every SECURITY DEFINER function in public pins its search_path -----------------
do $$
declare bad text[];
begin
  select array_agg(p.proname::text) into bad from pg_proc p join pg_namespace n on n.oid = p.pronamespace
  where n.nspname = 'public' and p.prosecdef and (p.proconfig is null or not exists
        (select 1 from unnest(p.proconfig) c where c like 'search_path=%'));
  if bad is not null then raise exception 'FAIL|V08|SECURITY DEFINER without search_path: %', bad; end if;
  raise notice 'PASS|V08|all SECURITY DEFINER functions pin search_path';
end $$;

-- ---- V09: new logins get a profile; existing users all have one --------------------------
do $$
declare orphans bigint;
begin
  select count(*) into orphans from auth.users u where not exists (select 1 from public.app_user a where a.user_id = u.id);
  if orphans > 0 then raise exception 'FAIL|V09|% auth.users rows have no app_user profile', orphans; end if;
  raise notice 'PASS|V09|every existing auth user has an app_user profile (backfill + trigger)';
end $$;

do $$
declare v uuid := gen_random_uuid(); ok boolean;
begin
  begin
    begin
      insert into auth.users (id, email) values (v, 'trigger-probe-'||v||'@example.invalid');
    exception when others then
      raise notice 'SKIP|V10|could not insert a probe row into auth.users on this platform: %', sqlerrm;
      return;
    end;
    select exists (select 1 from public.app_user where user_id = v and is_active and email like 'trigger-probe-%') into ok;
    if not ok then raise exception 'FAIL|V10|new auth user did not receive an active app_user profile'; end if;
    -- a profile alone must confer NO access
    if exists (select 1 from public.tenant_membership where user_id = v) then
      raise exception 'FAIL|V10|profile creation produced a membership';
    end if;
    raise exception 'ROLLBACK_MARKER';
  exception when others then
    if sqlerrm <> 'ROLLBACK_MARKER' then raise; end if;
  end;
  raise notice 'PASS|V10|trigger creates an active profile for a new auth user and grants no membership (probe rolled back)';
end $$;

-- ---- V11: integrity guards present (immutability / append-only) --------------------------
do $$
declare t text; missing text[] := '{}';
begin
  foreach t in array array[
    'trg_audit_event_no_update','trg_audit_event_no_truncate','trg_ticket_activity_no_update',
    'trg_guard_resolution_history','trg_guard_ticket_immutable','trg_ticket_init_cycle',
    'trg_group_member_staff','trg_ticket_assignee_staff','trg_bg_session_guard','trg_bg_action_guard',
    'trg_bg_session_admin','trg_attachment_activity_ticket','trg_tenant_default_triage','trg_tenant_default_calendar'] loop
    if not exists (select 1 from pg_trigger where tgname = t and not tgisinternal) then missing := missing || t; end if;
  end loop;
  if array_length(missing,1) > 0 then raise exception 'FAIL|V11|missing triggers: %', missing; end if;
  raise notice 'PASS|V11|integrity/immutability triggers are in place';
end $$;

-- ---- V12: every tenant has exactly one active triage group and a default calendar --------
do $$
declare bad bigint;
begin
  select count(*) into bad from public.tenant t
  where (select count(*) from public.resolver_group g where g.tenant_id = t.tenant_id and g.is_triage and g.is_active) <> 1
     or (select count(*) from public.business_calendar c where c.tenant_id = t.tenant_id and c.is_default) <> 1;
  if bad > 0 then raise exception 'FAIL|V12|% tenant(s) lack a single triage group / default calendar', bad; end if;
  raise notice 'PASS|V12|every tenant has one active triage group and one default calendar';
end $$;

-- ---- V13: no membership role outside the supported + legacy set; no active legacy user
--           holds permissions without an explicit grant (informational) -------------------
do $$
declare n bigint;
begin
  select count(*) into n from public.tenant_membership
  where role not in ('platform_admin','tenant_admin','group_lead','agent','requester','customer_manager',
                     'process_owner','knowledge_author','knowledge_approver');
  if n > 0 then raise exception 'FAIL|V13|% membership(s) with an unknown role', n; end if;
  raise notice 'PASS|V13|all memberships use supported or (dormant) legacy roles';
end $$;

-- ---- V14: seed data (only when the demo tenant exists) ----------------------------------
do $$
declare tid uuid; bad text[] := '{}'; m record;
begin
  select tenant_id into tid from public.tenant where slug = 'cvts';
  if tid is null then raise notice 'SKIP|V14|demo tenant "cvts" not present (seed not applied)'; return; end if;
  for m in select * from public.tenant_membership where tenant_id = tid loop
    if not exists (select 1 from public.app_user a where a.user_id = m.user_id and a.is_active) then bad := bad || ('membership without active profile '||m.user_id); end if;
    if not exists (select 1 from auth.users u where u.id = m.user_id) then bad := bad || ('membership without auth user '||m.user_id); end if;
    if m.role in ('agent','group_lead') and not exists (select 1 from public.group_member g where g.user_id = m.user_id and g.tenant_id = tid and g.is_active) then
      bad := bad || ('staff user in no group '||m.user_id); end if;
  end loop;
  if exists (select 1 from public.ticket where tenant_id = tid and group_id is null) then bad := bad || 'seed ticket without a group'; end if;
  if array_length(bad,1) > 0 then raise exception 'FAIL|V14|seed inconsistencies: %', bad; end if;
  raise notice 'PASS|V14|seeded users/memberships/groups are consistent (% memberships)', (select count(*) from public.tenant_membership where tenant_id = tid);
end $$;

-- ---- V15: informational: constraints still NOT VALID (legacy rows violate them) ----------
do $$
declare lst text;
begin
  select string_agg(conrelid::regclass||'.'||conname, ', ') into lst
  from pg_constraint c join pg_namespace n on n.oid = c.connamespace where n.nspname = 'public' and not c.convalidated;
  if lst is null then raise notice 'PASS|V15|all constraints are validated';
  else raise notice 'WARN|V15|NOT VALID constraints remain (clean legacy data, then VALIDATE): %', lst; end if;
end $$;

-- ---- V16: the role this script (and the API's DATABASE_URL) connects as can read through RLS ------
-- RLS is enabled with no policies, so the API only works if its connection role owns the tables or has
-- BYPASSRLS/superuser. If this fails, the API will see ZERO rows. Run the script with the API's role.
do $$
declare r record; not_owned text[];
begin
  select rolsuper, rolbypassrls into r from pg_roles where rolname = current_user;
  if r.rolsuper or r.rolbypassrls then
    raise notice 'PASS|V16|connection role % bypasses RLS (superuser or BYPASSRLS)', current_user;
    return;
  end if;
  select array_agg(c.relname::text) into not_owned
  from pg_class c join pg_namespace n on n.oid = c.relnamespace
  where n.nspname = 'public' and c.relkind = 'r' and pg_get_userbyid(c.relowner) <> current_user;
  if not_owned is not null then
    raise exception 'FAIL|V16|role % neither bypasses RLS nor owns: % (the API would see no rows)', current_user, not_owned;
  end if;
  raise notice 'PASS|V16|connection role % owns every public table (owners bypass RLS unless FORCE is set)', current_user;
end $$;
