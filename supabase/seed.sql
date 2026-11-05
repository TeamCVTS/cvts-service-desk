-- seed.sql
-- Demo data for LOCAL DEVELOPMENT ONLY (never apply to a real environment).
-- It creates no users: create users in Supabase Studio, then run
-- supabase/scripts/grant_dev_user.sql to give them a role / group / contact link.

-- Dev-only helper (dropped at the end of this file): create a confirmed auth user with a known password.
create or replace function public.dev_seed_user(p_id uuid, p_email text) returns void
language plpgsql as $f$
begin
  insert into auth.users (instance_id, id, aud, role, email, encrypted_password, email_confirmed_at,
                          raw_app_meta_data, raw_user_meta_data, created_at, updated_at,
                          confirmation_token, recovery_token, email_change_token_new, email_change)
  values ('00000000-0000-0000-0000-000000000000', p_id, 'authenticated', 'authenticated', p_email,
          crypt('DevPassw0rd!', gen_salt('bf')), now(),
          '{"provider":"email","providers":["email"]}', '{}', now(), now(), '', '', '', '')
  on conflict (id) do nothing;
  insert into auth.identities (id, user_id, provider_id, identity_data, provider, last_sign_in_at, created_at, updated_at)
  values (gen_random_uuid(), p_id, p_id::text,
          jsonb_build_object('sub', p_id::text, 'email', p_email, 'email_verified', true),
          'email', now(), now(), now())
  on conflict do nothing;
end $f$;

do $$
declare
  v_tenant_id    uuid;
  v_customer_id  uuid;
  v_site_id      uuid;
  v_contact_id   uuid;
  v_contact2_id  uuid;
  v_ticket1_id   uuid;
  v_ticket2_id   uuid;
  v_ticket3_id   uuid;
  v_triage_id    uuid;
  v_desk_id      uuid;
begin
  -- Tenant
  insert into public.tenant (slug, name, status, time_zone)
  values ('cvts', 'CVTS', 'active', 'Africa/Johannesburg')
  returning tenant_id into v_tenant_id;

  -- Customer
  insert into public.customer_organisation (tenant_id, code, name, status, notes)
  values (v_tenant_id, 'NSH-001', 'Northstar Health', 'active',
          'Pilot customer for local development.')
  returning customer_id into v_customer_id;

  -- Site
  insert into public.customer_site (tenant_id, customer_id, name, address, time_zone)
  values (v_tenant_id, v_customer_id, 'Seattle - South Lake Union',
          '400 Boren Ave N, Seattle, WA', 'America/Los_Angeles')
  returning site_id into v_site_id;

  -- Contact 1 (Olivia Rhye)
  insert into public.customer_contact (tenant_id, customer_id, site_id, name, email, role)
  values (v_tenant_id, v_customer_id, v_site_id,
          'Olivia Rhye', 'olivia.rhye@northstar.example', 'Finance Operations')
  returning contact_id into v_contact_id;

  -- Contact 2 (Phoenix Baker)
  insert into public.customer_contact (tenant_id, customer_id, site_id, name, email, role)
  values (v_tenant_id, v_customer_id, v_site_id,
          'Phoenix Baker', 'phoenix.baker@northstar.example', 'IT Liaison')
  returning contact_id into v_contact2_id;

  update public.customer_organisation
     set primary_contact_id = v_contact_id
   where customer_id = v_customer_id;

  -- Demo users (LOCAL DEVELOPMENT ONLY). Fixed ids/emails; password for all: DevPassw0rd!
  -- Inserted the way GoTrue stores them (auth.users + auth.identities). The auth.users trigger from
  -- migration 0006 creates their app_user profile automatically. If your local GoTrue version
  -- rejects this insert, create the users in Studio and use supabase/scripts/grant_dev_user.sql.
  perform public.dev_seed_user('00000000-0000-4000-8000-0000000000a1', 'admin@cvts.test');
  perform public.dev_seed_user('00000000-0000-4000-8000-0000000000a2', 'lead@cvts.test');
  perform public.dev_seed_user('00000000-0000-4000-8000-0000000000a3', 'agent@cvts.test');
  perform public.dev_seed_user('00000000-0000-4000-8000-0000000000a4', 'requester@cvts.test');
  perform public.dev_seed_user('00000000-0000-4000-8000-0000000000a5', 'manager@cvts.test');
  perform public.dev_seed_user('00000000-0000-4000-8000-0000000000a6', 'platform@cvts.test');

  insert into public.tenant_membership (user_id, tenant_id, role) values
    ('00000000-0000-4000-8000-0000000000a1', v_tenant_id, 'tenant_admin'),
    ('00000000-0000-4000-8000-0000000000a2', v_tenant_id, 'group_lead'),
    ('00000000-0000-4000-8000-0000000000a3', v_tenant_id, 'agent'),
    ('00000000-0000-4000-8000-0000000000a4', v_tenant_id, 'requester'),
    ('00000000-0000-4000-8000-0000000000a5', v_tenant_id, 'customer_manager'),
    ('00000000-0000-4000-8000-0000000000a6', v_tenant_id, 'platform_admin');

  -- Groups: the tenant trigger already created 'Triage'; add one resolver group.
  select group_id into v_triage_id from public.resolver_group
   where tenant_id = v_tenant_id and is_triage;
  insert into public.resolver_group (tenant_id, name, description)
  values (v_tenant_id, 'Service Desk', 'First-line resolver group (demo)')
  returning group_id into v_desk_id;

  insert into public.group_member (tenant_id, group_id, user_id) values
    (v_tenant_id, v_triage_id, '00000000-0000-4000-8000-0000000000a2'),
    (v_tenant_id, v_desk_id,   '00000000-0000-4000-8000-0000000000a2'),
    (v_tenant_id, v_triage_id, '00000000-0000-4000-8000-0000000000a3'),
    (v_tenant_id, v_desk_id,   '00000000-0000-4000-8000-0000000000a3');
  update public.resolver_group set lead_user_id = '00000000-0000-4000-8000-0000000000a2' where group_id = v_desk_id;
  update public.customer_contact set user_id = '00000000-0000-4000-8000-0000000000a4' where contact_id = v_contact_id;
  insert into public.customer_manager_assignment (tenant_id, user_id, customer_id)
    values (v_tenant_id, '00000000-0000-4000-8000-0000000000a5', v_customer_id);

  -- Default SLA policy (business hours, Africa/Johannesburg calendar seeded by migration 0009)
  insert into public.sla_policy (tenant_id, name, response_minutes, resolution_minutes)
  values (v_tenant_id, 'Default', 60, 480);

  -- Ticket sequence (next real ticket will be 1004)
  insert into public.tenant_ticket_seq (tenant_id, last_value)
  values (v_tenant_id, 1003);

  -- Ticket 1: in_progress
  insert into public.ticket (
    tenant_id, reference, type, title, description,
    status, priority, channel, customer_id, requester_contact_id, group_id
  ) values (
    v_tenant_id, 1001, 'incident',
    'Unable to connect to the company VPN',
    'VPN client times out on connection. Restarted laptop and client, still failing.',
    'in_progress', 'high', 'agent', v_customer_id, v_contact_id, v_desk_id
  ) returning ticket_id into v_ticket1_id;

  insert into public.ticket_activity (tenant_id, ticket_id, kind, author_name, body)
  values
    (v_tenant_id, v_ticket1_id, 'system', null, 'Ticket created via agent'),
    (v_tenant_id, v_ticket1_id, 'public', 'Jordan Davis',
     'Hi Olivia, I am checking the VPN gateway and your account access now.');

  -- Ticket 2: new
  insert into public.ticket (
    tenant_id, reference, type, title, description,
    status, priority, channel, customer_id, requester_contact_id, group_id
  ) values (
    v_tenant_id, 1002, 'service_request',
    'Request access to the finance shared drive',
    'Need read-only access to the finance shared drive for month-end reporting.',
    'new', 'normal', 'agent', v_customer_id, v_contact2_id, v_triage_id
  ) returning ticket_id into v_ticket2_id;

  insert into public.ticket_activity (tenant_id, ticket_id, kind, author_name, body)
  values (v_tenant_id, v_ticket2_id, 'system', null, 'Ticket created via agent');

  -- Ticket 3: resolved
  insert into public.ticket (
    tenant_id, reference, type, title, description,
    status, priority, channel, customer_id, requester_contact_id, group_id,
    resolution_summary, resolved_at
  ) values (
    v_tenant_id, 1003, 'incident',
    'Monitor not detected by docking station',
    'External monitor not detected when laptop is docked.',
    'resolved', 'normal', 'agent', v_customer_id, v_contact_id, v_desk_id,
    'Replaced faulty dock; monitor now detects correctly.', now()
  ) returning ticket_id into v_ticket3_id;

  insert into public.ticket_activity (tenant_id, ticket_id, kind, author_name, body)
  values
    (v_tenant_id, v_ticket3_id, 'system', null, 'Ticket created via agent'),
    (v_tenant_id, v_ticket3_id, 'public', 'Jordan Davis',
     'Replaced the dock and verified the display. Please confirm all is well.');

  raise notice 'Seeded tenant % with 3 tickets', v_tenant_id;
end $$;

drop function public.dev_seed_user(uuid, text);
