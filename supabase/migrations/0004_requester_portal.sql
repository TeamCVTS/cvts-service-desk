-- 0004_requester_portal.sql
-- Link auth users to customer_contact; snapshot requester details on tickets.

-- =========================================================
-- Link auth.users -> customer_contact
-- =========================================================
alter table public.customer_contact
  add column if not exists user_id uuid references auth.users(id) on delete set null;

create index if not exists idx_customer_contact_user
  on public.customer_contact(user_id);

-- =========================================================
-- Snapshot requester details on tickets (spec §3)
-- =========================================================
alter table public.ticket
  add column if not exists requester_name  text,
  add column if not exists requester_email text,
  add column if not exists requester_phone text;

-- =========================================================
-- Reasons for waiting / cancelled states (spec §5.1)
-- =========================================================
alter table public.ticket
  add column if not exists status_reason text;

-- Backfill existing tickets from their current contact record
update public.ticket t
set requester_name  = c.name,
    requester_email = c.email,
    requester_phone = c.phone
from public.customer_contact c
where t.requester_contact_id = c.contact_id
  and t.requester_name is null;