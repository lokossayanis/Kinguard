-- KinGuard schema v1 (#5). Never edit after merge: add a new migration instead.
--
-- Data minimization: no message text, no sender name, no group title is stored.
-- Items keep ids, channel, timestamps, the reader's enum labels and entity HASHES.
--
-- Access: the backend connects with the service role (bypasses RLS) and filters every
-- query by the owner. RLS is the second line of defense for any direct Supabase access:
-- a signed-in user only sees rows of their own account; anonymous users see nothing.

create extension if not exists vector;

-- enums mirror backend/app/cases/labels.py, trajectory.py and entities/models.py ---------
create type channel as enum (
  'whatsapp_notification', 'telegram_notification', 'messenger_notification', 'sms',
  'manual_share', 'whatsapp_bot'
);
create type stage as enum ('none', 'contact', 'trust', 'isolation', 'urgency', 'payment');
create type alert_level as enum ('none', 'watch', 'warn_user', 'alert_trusted');
create type item_status as enum ('pending', 'processed', 'skipped', 'failed');
create type entity_kind as enum ('url', 'domain', 'phone', 'wallet', 'amount', 'sender');
create type monitored_app as enum ('whatsapp', 'telegram', 'messenger', 'sms');
create type ui_language as enum ('en', 'fr');

-- accounts ----------------------------------------------------------------------------------
create table users (
  id              text primary key,
  auth_user_id    uuid unique,                      -- Supabase Auth user, when there is one
  name            text not null check (char_length(name) between 1 and 60),
  country         char(2) not null default 'BJ' check (country ~ '^[A-Z]{2}$'),
  language        ui_language not null default 'fr',
  trusted_name    text check (char_length(trusted_name) between 1 and 60),
  trusted_phone   text check (trusted_phone ~ '^\+[1-9][0-9]{6,14}$'),
  paused          boolean not null default false,
  monitored_apps  monitored_app[] not null default '{whatsapp,telegram,messenger,sms}',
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

-- cases -------------------------------------------------------------------------------------
create table cases (
  id                 text primary key,
  user_id            text not null references users (id) on delete cascade,
  stage              stage not null default 'contact',
  level              alert_level not null default 'none',
  risk               smallint not null default 0 check (risk between 0 and 100),
  signals            text[] not null default '{}',
  facts              text[] not null default '{}',
  channels           text[] not null default '{}',
  turns              integer not null default 0 check (turns >= 0),
  first_alert_turn   integer,
  fast_path          boolean not null default false,
  merged_into        text references cases (id),
  closed             boolean not null default false,
  guard_armed_until  timestamptz,                    -- payment guard (#46)
  created_at         timestamptz not null default now(),
  updated_at         timestamptz not null default now(),
  check (stage <> 'none'),
  check (merged_into is null or merged_into <> id)
);
create index cases_user_open on cases (user_id, updated_at desc) where merged_into is null;

-- items -------------------------------------------------------------------------------------
create table items (
  id                text primary key,
  user_id           text not null references users (id) on delete cascade,
  device_id         text references devices (id) on delete set null,  -- null for the bot
  client_item_id    text not null check (char_length(client_item_id) between 1 and 64),
  channel           channel not null,
  occurred_at       timestamptz not null,
  received_at       timestamptz not null default now(),
  status            item_status not null default 'pending',
  case_id           text references cases (id) on delete set null,
  -- what the reader said (enums only) and what code established
  stage_label       stage,
  signals           text[] not null default '{}',
  confidence        real check (confidence between 0 and 1),
  label_language    text check (char_length(label_language) <= 8),
  reader_degraded   boolean not null default false,
  conversation_key  char(64),
  momo_spoofed      boolean not null default false,
  url_verdicts      text[] not null default '{}',
  embedding         vector,                          -- dimension fixed when a model is chosen
  unique (device_id, client_item_id)
);
create index items_case on items (case_id, occurred_at);
create index items_user_conversation on items (user_id, conversation_key);

create table item_entities (
  item_id  text not null references items (id) on delete cascade,
  kind     entity_kind not null,
  hash     char(64) not null,                        -- HMAC-SHA256, see entities/hashing.py
  tags     text[] not null default '{}',
  primary key (item_id, kind, hash)
);
create index item_entities_hash on item_entities (hash);

-- why an item joined its case (shown on the timeline)
create table item_links (
  item_id      text not null references items (id) on delete cascade,
  position     smallint not null,
  kind         text not null check (kind in ('entity', 'conversation', 'similarity', 'new_case')),
  entity_kind  entity_kind,
  entity_hash  char(64),
  score        real,
  primary key (item_id, position)
);

create table case_events (
  id       bigint generated always as identity primary key,
  case_id  text not null references cases (id) on delete cascade,
  at       timestamptz not null,
  item_id  text references items (id) on delete set null,
  kind     text not null,  -- opened, item_attached, merged, stage, level, fast_path, guard_*
  data     jsonb not null default '{}'
);
create index case_events_case on case_events (case_id, at);

-- drills (#33) ------------------------------------------------------------------------------
create table drills (
  id          text primary key,
  scam_type   text not null,
  country     char(2),                                -- null: every country
  language    ui_language not null,
  template    jsonb not null,                         -- team-written, never model output
  created_at  timestamptz not null default now()
);

create table drill_attempts (
  id          bigint generated always as identity primary key,
  user_id     text not null references users (id) on delete cascade,
  drill_id    text not null references drills (id) on delete cascade,
  answer      text not null check (char_length(answer) <= 40),
  correct     boolean not null,
  points      smallint not null default 0 check (points >= 0),
  at          timestamptz not null default now()
);
create index drill_attempts_user on drill_attempts (user_id, at desc);

-- row level security ------------------------------------------------------------------------
-- The account of the signed-in Supabase user, if any.
create function current_account() returns text
  language sql stable security definer set search_path = public
  as $$ select id from users where auth_user_id = auth.uid() $$;

alter table users           enable row level security;
alter table pairing_codes   enable row level security;
alter table devices         enable row level security;
alter table cases           enable row level security;
alter table items           enable row level security;
alter table item_entities   enable row level security;
alter table item_links      enable row level security;
alter table case_events     enable row level security;
alter table drills          enable row level security;
alter table drill_attempts  enable row level security;

create policy own_account on users for select to authenticated
  using (id = current_account());
create policy own_cases on cases for select to authenticated
  using (user_id = current_account());
create policy own_items on items for select to authenticated
  using (user_id = current_account());
create policy own_case_events on case_events for select to authenticated
  using (case_id in (select id from cases where user_id = current_account()));
create policy own_drill_attempts on drill_attempts for select to authenticated
  using (user_id = current_account());
create policy drills_readable on drills for select to authenticated using (true);
-- pairing_codes, devices, item_entities, item_links: no policy, so only the backend
-- (service role) can read them. Token hashes and entity hashes never reach a client.
