-- Paint Arena contact form storage.
-- Run this once in the Supabase SQL Editor for the project used by Render.

create table if not exists public.contact_settings (
  id smallint primary key check (id = 1),
  recipient_email text not null,
  subject text not null,
  enabled boolean not null default true,
  updated_at timestamptz not null default now(),
  constraint contact_settings_recipient_length check (char_length(recipient_email) between 3 and 254),
  constraint contact_settings_subject_length check (char_length(subject) between 1 and 200)
);

insert into public.contact_settings (id, recipient_email, subject, enabled)
values (1, 'KShug25@gmail.com', 'Paint Arena contact message', true)
on conflict (id) do nothing;

create table if not exists public.contact_messages (
  id uuid primary key default gen_random_uuid(),
  created_at timestamptz not null default now(),
  sent_at timestamptz,
  name text not null,
  reply_to text not null,
  message text not null,
  recipient_email text not null,
  subject text not null,
  sender_email text not null,
  status text not null default 'pending'
    check (status in ('pending', 'sent', 'failed')),
  resend_id text,
  error_detail text
);

create index if not exists contact_messages_created_at_desc_idx
  on public.contact_messages (created_at desc);

-- These tables are accessed only by the server using the Supabase service-role key.
alter table public.contact_settings enable row level security;
alter table public.contact_messages enable row level security;
revoke all on public.contact_settings from anon, authenticated;
revoke all on public.contact_messages from anon, authenticated;
grant all on public.contact_settings to service_role;
grant all on public.contact_messages to service_role;

notify pgrst, 'reload schema';
