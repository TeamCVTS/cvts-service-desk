-- LOCAL DEVELOPMENT helper. Run with psql after creating a user in Supabase Studio:
--   psql "$SUPABASE_DB_URL" -v email="agent@example.com" -v role="agent" \
--        -v group="Service Desk" -f supabase/scripts/grant_dev_user.sql
-- role: tenant_admin | group_lead | agent | requester | customer_manager
-- (:group is only used for staff roles; requesters/customer managers are linked
--  to a customer contact separately - see README "Linking a client user").
\set ON_ERROR_STOP on
begin;

with u as (select id from auth.users where email = :'email'),
     t as (select tenant_id from public.tenant where slug = 'cvts')
insert into public.tenant_membership (user_id, tenant_id, role, is_active)
select u.id, t.tenant_id, :'role', true from u, t
on conflict (user_id, tenant_id, role) do update set is_active = true;

-- staff roles: add to the named group
insert into public.group_member (tenant_id, group_id, user_id)
select g.tenant_id, g.group_id, u.id
from auth.users u
join public.resolver_group g on g.name = :'group'
where u.email = :'email' and :'role' in ('agent','group_lead','tenant_admin')
on conflict (group_id, user_id) do update set is_active = true;

commit;
