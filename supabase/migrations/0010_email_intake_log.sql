-- Email-to-ticket intake: remembers which mailbox messages were already handled,
-- so a message can never create two tickets (even if polls overlap or retry).
create table if not exists public.email_intake_log (
  log_id        uuid primary key default gen_random_uuid(),
  tenant_id     uuid not null references public.tenant(tenant_id) on delete cascade,
  message_id    text not null,
  from_address  text,
  subject       text,
  outcome       text not null default 'processing'
                  check (outcome in ('processing', 'ticket', 'reply', 'skipped')),
  ticket_id     uuid references public.ticket(ticket_id) on delete set null,
  created_at    timestamptz not null default now(),
  unique (tenant_id, message_id)
);

create index if not exists email_intake_log_tenant_created_idx
  on public.email_intake_log (tenant_id, created_at desc);

alter table public.email_intake_log enable row level security;
