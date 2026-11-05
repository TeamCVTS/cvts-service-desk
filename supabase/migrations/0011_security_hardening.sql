-- 0011_security_hardening.sql
-- (a) The auth.users profile trigger: SECURITY DEFINER with an EMPTY search_path and fully
--     qualified names, EXECUTE revoked from every API role.
-- (b) Close the REST/RPC surface: PostgREST exposes public-schema FUNCTIONS to anon/authenticated
--     through /rpc when EXECUTE is granted (the default grants it to PUBLIC). Revoke it, and stop
--     future objects from being auto-granted to API roles.
-- Idempotent and safe to re-run. Roles are checked for existence so the migration also runs on
-- plain PostgreSQL (used by the integration tests).

create or replace function public.handle_new_auth_user()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
begin
  insert into public.app_user (user_id, email)
  values (new.id, new.email)
  on conflict (user_id) do nothing;
  return new;
end $$;

-- A trigger function never needs to be callable by API roles (trigger firing does not check the
-- caller's EXECUTE privilege), so lock it down completely.
revoke all on function public.handle_new_auth_user() from public;

do $$
declare r text;
begin
  foreach r in array array['anon','authenticated'] loop
    if exists (select 1 from pg_roles where rolname = r) then
      execute format('revoke all on function public.handle_new_auth_user() from %I', r);
      -- every existing function in public: no RPC access for API roles
      execute format('revoke execute on all functions in schema public from %I', r);
      execute format('revoke all on all sequences in schema public from %I', r);
      -- future objects created by the migration role are not auto-granted to API roles
      execute format('alter default privileges in schema public revoke all on tables from %I', r);
      execute format('alter default privileges in schema public revoke all on sequences from %I', r);
      execute format('alter default privileges in schema public revoke execute on functions from %I', r);
    end if;
  end loop;
end $$;

revoke execute on all functions in schema public from public;
alter default privileges in schema public revoke execute on functions from public;

-- The only direct-read grants API roles keep (own-row policies from 0010 limit them):
do $$
begin
  if exists (select 1 from pg_roles where rolname = 'authenticated') then
    grant select on public.app_user, public.tenant_membership to authenticated;
  end if;
end $$;
