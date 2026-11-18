-- CVTS Service Desk feature merge: knowledge base, change detail and tenant priority matrix.
-- Kept after the existing 0001-0007 baseline migrations; no existing migration is replaced.

-- Knowledge base with versioned content and feedback.
create table public.knowledge_article (
  article_id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references public.tenant(tenant_id) on delete cascade,
  owner_id uuid references auth.users(id) on delete set null,
  title text not null,
  summary text,
  category text,
  service_id uuid,
  audience text not null default 'everyone'
    check (audience in ('everyone','internal','customer_specific')),
  customer_id uuid references public.customer_organisation(customer_id) on delete set null,
  status text not null default 'draft'
    check (status in ('draft','in_review','published','retired')),
  review_due date,
  current_version integer not null default 1,
  published_at timestamptz,
  retired_at timestamptz,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index idx_ka_tenant_status on public.knowledge_article(tenant_id, status);
create index idx_ka_tenant_audience on public.knowledge_article(tenant_id, audience);
create trigger trg_knowledge_article_updated before update on public.knowledge_article
  for each row execute function public.touch_updated_at();

create table public.article_version (
  version_id uuid primary key default gen_random_uuid(),
  article_id uuid not null references public.knowledge_article(article_id) on delete cascade,
  tenant_id uuid not null references public.tenant(tenant_id) on delete cascade,
  version_number integer not null,
  title text not null,
  body text not null,
  approved_by uuid references auth.users(id) on delete set null,
  published_at timestamptz not null default now(),
  created_at timestamptz not null default now(),
  unique(article_id, version_number)
);
create index idx_av_article on public.article_version(article_id, version_number desc);

create table public.article_feedback (
  feedback_id uuid primary key default gen_random_uuid(),
  article_id uuid not null references public.knowledge_article(article_id) on delete cascade,
  tenant_id uuid not null references public.tenant(tenant_id) on delete cascade,
  user_id uuid not null references auth.users(id) on delete cascade,
  helpful boolean not null,
  comment text,
  created_at timestamptz not null default now()
);
create index idx_feedback_article on public.article_feedback(article_id, helpful);

-- Change records extend the existing ticket table (type = 'change').
-- affected_service_id is intentionally not FK-bound: this baseline uses catalogue_item,
-- not the separate service table assumed by the incoming branch.
create table public.change_detail (
  change_id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references public.tenant(tenant_id) on delete cascade,
  ticket_id uuid not null unique references public.ticket(ticket_id) on delete cascade,
  reason text not null,
  affected_service_id uuid,
  planned_window_start timestamptz,
  planned_window_end timestamptz,
  risk text check (risk in ('low','medium','high')),
  impact text check (impact in ('low','medium','high')),
  implementation_plan text,
  backout_plan text,
  outcome text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index idx_change_detail_tenant on public.change_detail(tenant_id);
create index idx_change_detail_ticket on public.change_detail(ticket_id);
create index idx_change_detail_window on public.change_detail(planned_window_start, planned_window_end);
create trigger trg_change_detail_updated before update on public.change_detail
  for each row execute function public.touch_updated_at();

-- Tenant-configurable impact x urgency -> priority mapping.
create table public.priority_matrix (
  matrix_id uuid primary key default gen_random_uuid(),
  tenant_id uuid not null references public.tenant(tenant_id) on delete cascade,
  impact text not null check (impact in ('low','medium','high')),
  urgency text not null check (urgency in ('low','medium','high')),
  priority text not null check (priority in ('low','normal','high','urgent')),
  updated_at timestamptz not null default now(),
  unique (tenant_id, impact, urgency)
);
create index idx_priority_matrix_tenant on public.priority_matrix(tenant_id);
create trigger trg_priority_matrix_updated before update on public.priority_matrix
  for each row execute function public.touch_updated_at();

-- The incoming change workflow uses 'received'; preserve every existing status.
alter table public.ticket drop constraint if exists ticket_status_check;
alter table public.ticket add constraint ticket_status_check check (status in (
  'new','triage','pending_approval','in_progress','waiting_on_requester',
  'waiting_on_third_party','received','resolved','closed','cancelled'
));

-- RLS read policies follow the same tenant claim pattern as the existing system.
alter table public.knowledge_article enable row level security;
alter table public.article_version enable row level security;
alter table public.article_feedback enable row level security;
alter table public.change_detail enable row level security;
alter table public.priority_matrix enable row level security;
create policy ka_read_tenant on public.knowledge_article for select
  using (tenant_id = public.current_tenant());
create policy av_read_tenant on public.article_version for select
  using (tenant_id = public.current_tenant());
create policy af_read_tenant on public.article_feedback for select
  using (tenant_id = public.current_tenant());
create policy change_detail_read_tenant on public.change_detail for select
  using (tenant_id = public.current_tenant());
create policy priority_matrix_read_tenant on public.priority_matrix for select
  using (tenant_id = public.current_tenant());

-- Private Supabase Storage bucket. API validates ticket ownership and issues signed URLs.
insert into storage.buckets (id, name, public, file_size_limit, allowed_mime_types)
values ('attachments', 'attachments', false, 10485760, array[
  'application/pdf','image/png','image/jpeg','application/msword',
  'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
  'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
  'text/plain','text/csv','application/zip'
]) on conflict (id) do nothing;
