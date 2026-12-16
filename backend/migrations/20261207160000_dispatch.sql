-- KinGuard schema v3: dispatch (#64). The unit assigned to an incident, and the positions
-- a victim's phone sends while being transported.
-- After the first deployment, never edit a migration: add a new one.

alter table incidents
  add column unit_id text references units (id) on delete set null;

-- Position updates during an open incident only (POST /incidents/{id}/positions). Never
-- continuous tracking: the phone stops sending when the incident closes, and the server
-- refuses updates for a finished incident or from a phone that did not report it.
create table incident_positions (
  id           bigint generated always as identity primary key,
  incident_id  text not null references incidents (id) on delete cascade,
  device_id    text references devices (id) on delete set null,
  position     extensions.geography(point, 4326) not null,
  accuracy_m   real not null check (accuracy_m > 0 and accuracy_m <= 100000),
  source       position_source not null,
  fixed_at     timestamptz not null,
  received_at  timestamptz not null
);
create index incident_positions_incident on incident_positions (incident_id, received_at desc);

alter table incident_positions enable row level security;
-- No policy: only the backend reads and writes it.
