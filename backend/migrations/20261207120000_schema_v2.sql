-- KinGuard schema v2: emergency reports and incidents (#62).
-- Positions are PostGIS geography points (WGS 84) so that distances are in metres.
-- After the first deployment, never edit a migration: add a new one.
--
-- Access: same rule as v1. The backend (service role) filters every query itself; RLS is
-- on for every table with no policy, so a direct Supabase client sees nothing here. The
-- dispatch map and the pre-alert sheet go through the API.

create extension if not exists postgis with schema extensions;

create type device_role     as enum ('public', 'partner', 'responder', 'dispatcher');
create type incident_type   as enum ('road_crash', 'childbirth', 'injury', 'fire', 'flood', 'other');
create type position_source as enum ('gps', 'network', 'saved_place', 'manual');
create type reporter_role   as enum ('witness', 'victim');
create type incident_state  as enum (
  'reported', 'confirmed', 'assigned', 'en_route', 'arrived', 'closed', 'dismissed'
);

-- devices: who may confirm, and how much a device's reports weigh (anti-hoax, #71) ------
alter table devices
  add column role       device_role not null default 'public',
  add column reputation real not null default 1 check (reputation between 0 and 1);

-- incidents ---------------------------------------------------------------------------------
create table incidents (
  id          text primary key,
  type        incident_type not null,
  state       incident_state not null default 'reported',
  centroid    extensions.geography(point, 4326) not null,
  radius_m    real not null check (radius_m >= 0),
  confidence  real not null default 0 check (confidence between 0 and 1),
  opened_at   timestamptz not null,
  updated_at  timestamptz not null
);
-- Fusion (#63) looks for open incidents near a new report.
create index incidents_open_centroid on incidents using gist (centroid)
  where state not in ('closed', 'dismissed');
create index incidents_state on incidents (state, opened_at desc);

-- Every state change with its time: the dispatch timers report → confirmation →
-- assignment → arrival come from here (#64).
create table incident_events (
  id           bigint generated always as identity primary key,
  incident_id  text not null references incidents (id) on delete cascade,
  state        incident_state not null,
  at           timestamptz not null,
  device_id    text references devices (id) on delete set null,  -- who did it, if anyone
  note         text check (char_length(note) <= 200)
);
create index incident_events_incident on incident_events (incident_id, at);

-- reports -----------------------------------------------------------------------------------
-- One row per report from a witness or a victim. The position is the one at alert time
-- only. Raw reports are deleted after 30 days; aggregate delays are kept (docs/architecture.md).
create table reports (
  id                text primary key,
  incident_id       text not null references incidents (id) on delete cascade,
  device_id         text references devices (id) on delete set null,  -- null: web (PWA)
  -- Stable pseudonymous key of the sender: 'dev:<device id>' or 'web:<hmac of the PWA id>'.
  -- Fusion counts distinct reporter keys, never the same one twice.
  reporter_key      text not null check (char_length(reporter_key) <= 80),
  client_report_id  uuid not null,
  type              incident_type not null,
  role              reporter_role not null,
  position          extensions.geography(point, 4326) not null,
  accuracy_m        real not null check (accuracy_m > 0 and accuracy_m <= 100000),
  source            position_source not null,
  fixed_at          timestamptz not null,
  received_at       timestamptz not null,
  landmark          text check (char_length(landmark) <= 200),
  saved_place       text check (char_length(saved_place) <= 40),
  check ((source = 'saved_place') = (saved_place is not null)),
  -- Retries (offline queue, SMS fallback) send the same client_report_id.
  unique (reporter_key, client_report_id)
);
create index reports_incident on reports (incident_id, received_at);
create index reports_received on reports (received_at);  -- 30-day purge

-- dispatch: simulated ambulances and receiving facilities (#64, #68) ------------------------
create table units (
  id           text primary key,
  name         text not null check (char_length(name) between 1 and 60),
  position     extensions.geography(point, 4326),
  position_at  timestamptz,
  available    boolean not null default true
);

create table facilities (
  id        text primary key,
  name      text not null check (char_length(name) between 1 and 100),
  kind      text not null check (kind in ('hospital', 'clinic', 'maternity', 'fire_station')),
  position  extensions.geography(point, 4326) not null,
  phone     text check (phone ~ '^\+[1-9][0-9]{6,14}$')
);

-- row level security ------------------------------------------------------------------------
alter table incidents        enable row level security;
alter table incident_events  enable row level security;
alter table reports          enable row level security;
alter table units            enable row level security;
alter table facilities       enable row level security;
-- No policy: only the backend reads and writes these tables.
