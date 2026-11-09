-- seed.sql
-- Demo data for local development: one tenant (CVTS), two customer
-- organisations, resolver groups, SLA policies, a service catalogue and a few
-- incidents. Login users are created afterwards by:
--     python apps/api/scripts/seed_users.py
-- (they need Supabase Auth accounts, which SQL can't create).

do $$
declare
  v_tenant   uuid;
  v_ns       uuid;   -- Northstar Health
  v_hl       uuid;   -- Harbour Logistics
  v_site     uuid;
  v_olivia   uuid;
  v_phoenix  uuid;
  v_g_desk   uuid;
  v_g_net    uuid;
  v_g_apps   uuid;
  v_t1 uuid; v_t2 uuid; v_t3 uuid; v_t4 uuid;
begin
  insert into public.tenant (slug, name, status, time_zone)
  values ('cvts', 'CVTS', 'active', 'Africa/Johannesburg')
  returning tenant_id into v_tenant;

  -- ---------- customers ----------
  insert into public.customer_organisation (tenant_id, code, name, status, notes)
  values (v_tenant, 'NSH-001', 'Northstar Health', 'active', 'Pilot customer for local development.')
  returning customer_id into v_ns;
  insert into public.customer_organisation (tenant_id, code, name, status, notes)
  values (v_tenant, 'HBR-002', 'Harbour Logistics', 'active', 'Second customer, used to check customer-to-customer isolation.')
  returning customer_id into v_hl;

  insert into public.customer_site (tenant_id, customer_id, name, address, time_zone)
  values (v_tenant, v_ns, 'Johannesburg - Sandton', '1 Rivonia Rd, Sandton', 'Africa/Johannesburg')
  returning site_id into v_site;

  insert into public.customer_contact (tenant_id, customer_id, site_id, name, email, role)
  values (v_tenant, v_ns, v_site, 'Olivia Rhye', 'olivia.rhye@northstar.example', 'Finance Operations')
  returning contact_id into v_olivia;
  insert into public.customer_contact (tenant_id, customer_id, site_id, name, email, role)
  values (v_tenant, v_ns, v_site, 'Phoenix Baker', 'phoenix.baker@northstar.example', 'IT Liaison')
  returning contact_id into v_phoenix;
  insert into public.customer_contact (tenant_id, customer_id, name, email, role)
  values (v_tenant, v_hl, 'Thabo Mokoena', 'thabo.mokoena@harbour.example', 'Operations Manager');

  update public.customer_organisation set primary_contact_id = v_olivia where customer_id = v_ns;

  -- ---------- resolver groups ----------
  insert into public.resolver_group (tenant_id, name, description)
  values (v_tenant, 'Service Desk', 'First line: triage, access, devices')
  returning group_id into v_g_desk;
  insert into public.resolver_group (tenant_id, name, description)
  values (v_tenant, 'Network & Infrastructure', 'VPN, connectivity, servers')
  returning group_id into v_g_net;
  insert into public.resolver_group (tenant_id, name, description)
  values (v_tenant, 'Applications', 'Business application support')
  returning group_id into v_g_apps;

  -- ---------- SLA policies (minutes) ----------
  insert into public.sla_policy (tenant_id, name, priority, response_minutes, resolution_minutes) values
    (v_tenant, 'Default',          null,     480, 4320),
    (v_tenant, 'Urgent incidents', 'urgent',  30,  240),
    (v_tenant, 'High priority',    'high',   120,  480),
    (v_tenant, 'Normal priority',  'normal', 480, 2880),
    (v_tenant, 'Low priority',     'low',   1440, 7200);

  -- ---------- service catalogue ----------
  insert into public.catalogue_item
    (tenant_id, slug, name, blurb, needs_approval, title_field, fields, tasks, routing_group_id) values
  (v_tenant, 'new_laptop', 'New laptop', 'Replace or add a work laptop.', true, 'spec',
   '[{"key":"spec","label":"Preferred spec","kind":"select","required":true,"options":["Standard 14-inch","Developer 16-inch, 32 GB","Lightweight 13-inch"]},
     {"key":"reason","label":"Why do you need it?","kind":"text","required":true,"placeholder":"e.g. Current laptop is over 4 years old"}]',
   '["Manager budget confirmed","Device ordered","Device imaged and enrolled","Handed over and signed for"]', v_g_desk),
  (v_tenant, 'software_install', 'Software install', 'Get an app installed on your device.', true, 'software',
   '[{"key":"software","label":"Software name","kind":"text","required":true,"placeholder":"e.g. Figma"},
     {"key":"justification","label":"Business justification","kind":"text","required":true,"placeholder":"What will you use it for?"}]',
   '["Licence availability checked","Software installed","User confirmed it works"]', v_g_desk),
  (v_tenant, 'shared_folder_access', 'Shared folder access', 'Access to a team or project folder.', true, 'path',
   '[{"key":"path","label":"Folder path","kind":"text","required":true,"placeholder":"e.g. Finance/Reports"},
     {"key":"level","label":"Access level","kind":"select","required":true,"options":["Read only","Read and write"]}]',
   '["Data owner approval recorded","Permissions applied","User notified"]', v_g_desk),
  (v_tenant, 'password_reset', 'Password reset', 'Locked out or forgot a password.', false, 'system',
   '[{"key":"system","label":"Which account?","kind":"select","required":true,"options":["Windows login","Email","VPN","Other"]},
     {"key":"phone","label":"Phone number to reach you","kind":"text","required":true,"placeholder":"082 000 0000"}]',
   '["Identity verified","Password reset","User confirmed access"]', v_g_desk),
  (v_tenant, 'new_starter_setup', 'New starter setup', 'Accounts and equipment for a new colleague.', true, 'name',
   '[{"key":"name","label":"New starter''s name","kind":"text","required":true},
     {"key":"startDate","label":"Start date","kind":"date","required":true}]',
   '["Accounts created","Laptop prepared","Access groups assigned","Welcome pack sent"]', v_g_desk),
  (v_tenant, 'vpn_access', 'VPN access', 'Connect securely from outside the office.', true, null,
   '[{"key":"purpose","label":"What do you need it for?","kind":"text","required":true},
     {"key":"until","label":"Needed until","kind":"date","required":false}]',
   '["Manager approval checked","VPN profile created","Setup guide sent"]', v_g_net);

  -- ---------- sample incidents ----------
  insert into public.tenant_ticket_seq (tenant_id, last_value) values (v_tenant, 1004)
  on conflict (tenant_id) do update set last_value = 1004;

  insert into public.ticket (tenant_id, reference, type, title, description, status, priority,
                             impact, urgency, channel, customer_id, requester_contact_id,
                             requester_name, requester_email, group_id)
  values (v_tenant, 1001, 'incident', 'Unable to connect to the company VPN',
          'VPN client times out on connection. Restarted laptop and client, still failing.',
          'in_progress', 'high', 'medium', 'high', 'agent', v_ns, v_olivia,
          'Olivia Rhye', 'olivia.rhye@northstar.example', v_g_net)
  returning ticket_id into v_t1;
  insert into public.ticket (tenant_id, reference, type, title, description, status, priority,
                             channel, customer_id, requester_contact_id,
                             requester_name, requester_email, group_id)
  values (v_tenant, 1002, 'incident', 'Cannot open the finance shared drive',
          'Getting "access denied" on the finance shared drive since this morning.',
          'new', 'normal', 'agent', v_ns, v_phoenix,
          'Phoenix Baker', 'phoenix.baker@northstar.example', v_g_desk)
  returning ticket_id into v_t2;
  insert into public.ticket (tenant_id, reference, type, title, description, status, priority,
                             channel, customer_id, requester_contact_id,
                             requester_name, requester_email, group_id,
                             resolution_summary, resolved_at, first_response_at)
  values (v_tenant, 1003, 'incident', 'Monitor not detected by docking station',
          'External monitor not detected when laptop is docked.',
          'resolved', 'normal', 'agent', v_ns, v_olivia,
          'Olivia Rhye', 'olivia.rhye@northstar.example', v_g_desk,
          'Replaced faulty dock; monitor now detects correctly.', now(), now())
  returning ticket_id into v_t3;
  insert into public.ticket (tenant_id, reference, type, title, description, status, priority,
                             channel, customer_id, requester_name, requester_email, group_id)
  values (v_tenant, 1004, 'incident', 'Warehouse scanners offline',
          'All handheld scanners at the Durban warehouse cannot sync.',
          'triage', 'urgent', 'agent', v_hl,
          'Thabo Mokoena', 'thabo.mokoena@harbour.example', v_g_net)
  returning ticket_id into v_t4;

  insert into public.ticket_activity (tenant_id, ticket_id, kind, author_name, body) values
    (v_tenant, v_t1, 'system', null, 'Ticket created via agent'),
    (v_tenant, v_t1, 'public', 'Jordan Davis', 'Hi Olivia, I am checking the VPN gateway and your account access now.'),
    (v_tenant, v_t2, 'system', null, 'Ticket created via agent'),
    (v_tenant, v_t3, 'system', null, 'Ticket created via agent'),
    (v_tenant, v_t3, 'public', 'Jordan Davis', 'Replaced the dock and verified the display. Please confirm all is well.'),
    (v_tenant, v_t4, 'system', null, 'Ticket created via agent');

  -- SLA snapshots for the seeded tickets, from the matching policy
  insert into public.ticket_sla (ticket_id, tenant_id, policy_id, response_due_at, resolution_due_at,
                                 response_result, resolution_result)
  select t.ticket_id, t.tenant_id, p.policy_id,
         t.created_at + make_interval(mins => p.response_minutes),
         t.created_at + make_interval(mins => p.resolution_minutes),
         case when t.first_response_at is not null then 'met' else 'running' end,
         case when t.resolved_at is not null then 'met' else 'running' end
  from public.ticket t
  join lateral (
    select * from public.sla_policy sp
    where sp.tenant_id = t.tenant_id and sp.is_active
      and (sp.priority is null or sp.priority = t.priority)
    order by (sp.priority is not null) desc
    limit 1
  ) p on true
  where t.tenant_id = v_tenant;

  raise notice 'Seeded tenant % (4 tickets, 6 catalogue items, 3 groups)', v_tenant;
end $$;
