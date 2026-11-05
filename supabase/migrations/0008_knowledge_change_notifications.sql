-- 0008_knowledge_change_notifications.sql
-- Knowledge articles + versions (audience incl. customer-restricted), change
-- records, notification records.

-- =========================================================
-- knowledge_article
--   audience: 'public'              -> portal + agents
--             'internal'            -> agents only
--             'customer_restricted' -> agents + users of ONE customer (customer_id required)
-- =========================================================
create table public.knowledge_article (
  article_id         uuid primary key default uuid_generate_v4(),
  tenant_id          uuid not null references public.tenant(tenant_id) on delete cascade,
  owner_id           uuid not null references auth.users(id),
  category           text,
  service_id         uuid,
  audience           text not null default 'internal'
                       check (audience in ('public','internal','customer_restricted')),
  customer_id        uuid,
  status             text not null default 'draft'
                       check (status in ('draft','in_review','published','retired')),
  current_version_id uuid,   -- latest published version (FK added after article_version exists)
  review_due         date,
  published_at       timestamptz,
  retired_at         timestamptz,
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now(),
  unique (tenant_id, article_id),
  foreign key (tenant_id, service_id)  references public.service(tenant_id, service_id),
  foreign key (tenant_id, customer_id) references public.customer_organisation(tenant_id, customer_id),
  -- customer-restricted content must name its customer; other audiences must not
  check ((audience = 'customer_restricted') = (customer_id is not null)),
  check (status <> 'published' or (published_at is not null and review_due is not null))
);
create index idx_kb_article_tenant_status on public.knowledge_article(tenant_id, status, audience);
create index idx_kb_article_customer on public.knowledge_article(tenant_id, customer_id);
create trigger trg_kb_article_updated before update on public.knowledge_article
  for each row execute function public.touch_updated_at();

create table public.knowledge_article_version (
  version_id    uuid primary key default uuid_generate_v4(),
  tenant_id     uuid not null,
  article_id    uuid not null,
  version_no    integer not null check (version_no >= 1),
  title         text not null,
  summary       text,
  body          text not null,
  state         text not null default 'draft' check (state in ('draft','in_review','approved','rejected','superseded')),
  authored_by   uuid references auth.users(id),
  approved_by   uuid references auth.users(id),
  approved_at   timestamptz,
  published_at  timestamptz,
  created_at    timestamptz not null default now(),
  unique (article_id, version_no),
  unique (tenant_id, version_id),
  foreign key (tenant_id, article_id)
    references public.knowledge_article(tenant_id, article_id) on delete cascade,
  -- an approved version needs an approver; the approver cannot be the author
  check (state <> 'approved' or (approved_by is not null and approved_at is not null)),
  check (approved_by is null or approved_by is distinct from authored_by)
);

alter table public.knowledge_article
  add constraint fk_kb_current_version
  foreign key (tenant_id, current_version_id)
  references public.knowledge_article_version(tenant_id, version_id);

create table public.knowledge_article_feedback (
  feedback_id uuid primary key default uuid_generate_v4(),
  tenant_id   uuid not null,
  article_id  uuid not null,
  user_id     uuid not null references auth.users(id),
  helpful     boolean not null,
  comment     text,
  created_at  timestamptz not null default now(),
  unique (article_id, user_id),
  foreign key (tenant_id, article_id)
    references public.knowledge_article(tenant_id, article_id) on delete cascade
);

create table public.ticket_knowledge_link (
  tenant_id  uuid not null,
  ticket_id  uuid not null,
  article_id uuid not null,
  linked_by  uuid references auth.users(id),
  linked_at  timestamptz not null default now(),
  primary key (ticket_id, article_id),
  foreign key (tenant_id, ticket_id)  references public.ticket(tenant_id, ticket_id) on delete cascade,
  foreign key (tenant_id, article_id) references public.knowledge_article(tenant_id, article_id) on delete cascade
);

-- =========================================================
-- change_record (1:1 with a ticket of type 'change')
-- =========================================================
create table public.change_record (
  change_id            uuid primary key default uuid_generate_v4(),
  tenant_id            uuid not null,
  ticket_id            uuid not null unique,
  change_class         text not null check (change_class in ('standard','normal','emergency')),
  state                text not null default 'draft' check (state in (
                          'draft','assessment','awaiting_approval','scheduled',
                          'implementation','review','closed','rejected','cancelled')),
  reason               text not null,
  service_id           uuid,
  impact               text check (impact in ('low','medium','high')),
  risk                 text check (risk in ('low','medium','high')),
  planned_start        timestamptz,
  planned_end          timestamptz,
  implementation_plan  text,
  backout_plan         text,
  decision_comment     text,
  approved_by          uuid references auth.users(id),
  approved_at          timestamptz,
  emergency_authorised_by uuid references auth.users(id),
  actual_start         timestamptz,
  actual_end           timestamptz,
  outcome              text,
  review_notes         text,
  state_reason         text,
  created_at           timestamptz not null default now(),
  updated_at           timestamptz not null default now(),
  unique (tenant_id, change_id),
  foreign key (tenant_id, ticket_id)  references public.ticket(tenant_id, ticket_id) on delete cascade,
  foreign key (tenant_id, service_id) references public.service(tenant_id, service_id),
  check (planned_end is null or planned_start is null or planned_end > planned_start),
  check (state not in ('rejected','cancelled') or coalesce(btrim(state_reason),'') <> ''),
  -- implementation cannot start before approval unless an authorised emergency
  check (state not in ('implementation','review','closed')
         or approved_at is not null
         or (change_class = 'emergency' and emergency_authorised_by is not null))
);
create index idx_change_record_state on public.change_record(tenant_id, state);
create trigger trg_change_record_updated before update on public.change_record
  for each row execute function public.touch_updated_at();

-- =========================================================
-- notification (outbox + in-app record; delivery is out of scope for Phase 2)
-- =========================================================
create table public.notification (
  notification_id uuid primary key default uuid_generate_v4(),
  tenant_id       uuid not null references public.tenant(tenant_id) on delete cascade,
  recipient_user_id uuid references auth.users(id),
  recipient_email text,
  channel         text not null default 'in_app' check (channel in ('in_app','email')),
  template        text not null,
  ticket_id       uuid,
  payload         jsonb not null default '{}'::jsonb,
  status          text not null default 'pending' check (status in ('pending','sent','failed','read')),
  attempts        integer not null default 0,
  last_error      text,
  created_at      timestamptz not null default now(),
  sent_at         timestamptz,
  read_at         timestamptz,
  foreign key (tenant_id, ticket_id) references public.ticket(tenant_id, ticket_id) on delete cascade,
  check (recipient_user_id is not null or recipient_email is not null)
);
create index idx_notification_recipient on public.notification(tenant_id, recipient_user_id, status);
create index idx_notification_pending on public.notification(status, created_at) where status = 'pending';
