-- KinGuard schema v1: accounts, pairing codes and devices.
-- Rewritten at the Dec 6 pivot, before any deployment: the anti-scam tables (cases, items,
-- entities, drills) are gone. Reports and incidents come in a new migration (#62).
-- After the first deployment, never edit a migration: add a new one.
--
-- Access: the backend connects with the service role (bypasses RLS) and filters every
-- query by the owner. RLS is the second line of defense for any direct Supabase access:
-- a signed-in user only sees their own account; anonymous users see nothing.

create type ui_language as enum ('en', 'fr');

-- accounts ----------------------------------------------------------------------------------
create table users (
  id              text primary key,
  auth_user_id    uuid unique,                      -- Supabase Auth user, when there is one
  name            text not null check (char_length(name) between 1 and 60),
  country         char(2) not null default 'BJ' check (country ~ '^[A-Z]{2}$'),
  language        ui_language not null default 'fr',
  -- the relative who receives the alert link when this person is the victim
  trusted_name    text check (char_length(trusted_name) between 1 and 60),
  trusted_phone   text check (trusted_phone ~ '^\+[1-9][0-9]{6,14}$'),
  created_at      timestamptz not null default now(),
  check ((trusted_name is null) = (trusted_phone is null))
);

create table pairing_codes (
  code        char(6) primary key check (code ~ '^[0-9]{6}$'),
  user_id     text not null references users (id) on delete cascade,
  expires_at  timestamptz not null
);

create table devices (
  id           text primary key,
  user_id      text not null references users (id) on delete cascade,
  token_hash   char(64) not null unique,           -- sha256 of the token, never the token
  model        text not null check (char_length(model) <= 100),
  os_version   smallint not null check (os_version between 1 and 100),
  app_version  text not null check (char_length(app_version) <= 32),
  locale       text not null default '' check (char_length(locale) <= 35),
  created_at   timestamptz not null default now(),
  revoked_at   timestamptz
);
create index devices_user on devices (user_id);

-- row level security ------------------------------------------------------------------------
-- The account of the signed-in Supabase user, if any.
create function current_account() returns text
  language sql stable security definer set search_path = public
  as $$ select id from users where auth_user_id = auth.uid() $$;

alter table users          enable row level security;
alter table pairing_codes  enable row level security;
alter table devices        enable row level security;

create policy own_account on users for select to authenticated
  using (id = current_account());
-- pairing_codes, devices: no policy, so only the backend (service role) can read them.
-- Token hashes never reach a client.
