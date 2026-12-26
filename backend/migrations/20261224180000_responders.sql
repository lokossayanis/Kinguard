-- KinGuard schema: trained responders near a confirmed incident.
-- After the first deployment, never edit a migration: add a new one.

-- A volunteer trained in first aid (a zem driver) who agreed to be alerted by SMS.
-- The position is the place they gave (their stand), never tracked.
create table responders (
  id        text primary key,
  name      text not null check (char_length(name) between 1 and 60),
  phone     text not null unique check (phone ~ '^\+[1-9][0-9]{6,14}$'),
  position  extensions.geography(point, 4326) not null,
  on_duty   boolean not null default false  -- opt-in: nobody is alerted by default
);
create index responders_on_duty on responders using gist (position) where on_duty;

-- One row per SMS: who was asked for which incident, and their answer.
create table responder_alerts (
  incident_id   text not null references incidents (id) on delete cascade,
  responder_id  text not null references responders (id) on delete cascade,
  distance_m    real not null check (distance_m >= 0),
  alerted_at    timestamptz not null,
  accepted      boolean,  -- null until they answer
  answered_at   timestamptz,
  primary key (incident_id, responder_id),
  check ((accepted is null) = (answered_at is null))
);
create index responder_alerts_responder on responder_alerts (responder_id, alerted_at desc);

alter table responders enable row level security;
alter table responder_alerts enable row level security;
-- No policy: only the backend reads and writes them.
