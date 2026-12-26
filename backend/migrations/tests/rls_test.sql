-- RLS and constraint checks for all the migrations. Runs in a transaction and rolls back.
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/tests/rls_test.sql
-- Needs the Supabase roles and auth.uid() (Supabase project or the supabase/postgres image).
begin;

insert into users (id, auth_user_id, name) values
  ('usr_a', '00000000-0000-0000-0000-00000000000a', 'Awa'),
  ('usr_b', '00000000-0000-0000-0000-00000000000b', 'Koffi');
insert into devices (id, user_id, token_hash, model, os_version, app_version)
  values ('dev_a', 'usr_a', repeat('a', 64), 'TECNO', 34, '0.1.0');
insert into incidents (id, type, centroid, radius_m, opened_at, updated_at)
  values ('inc_a', 'road_crash', 'SRID=4326;POINT(2.4183 6.3654)', 12, now(), now());
insert into incident_events (incident_id, state, at) values ('inc_a', 'reported', now());
insert into reports (id, incident_id, device_id, reporter_key, client_report_id, type, role,
                     position, accuracy_m, source, fixed_at, received_at)
  values ('rep_a', 'inc_a', 'dev_a', 'dev:dev_a', '11111111-1111-1111-1111-111111111111',
          'road_crash', 'victim', 'SRID=4326;POINT(2.4183 6.3654)', 12, 'gps', now(), now());
insert into units (id, name) values ('unit_1', 'Ambulance 1');
update incidents set unit_id = 'unit_1' where id = 'inc_a';
insert into incident_positions (incident_id, device_id, position, accuracy_m, source, fixed_at,
                                received_at)
  values ('inc_a', 'dev_a', 'SRID=4326;POINT(2.42 6.37)', 8, 'gps', now(), now());
insert into facilities (id, name, kind, position)
  values ('fac_1', 'CNHU-HKM', 'hospital', 'SRID=4326;POINT(2.4204 6.3600)');
insert into responders (id, name, phone, position)
  values ('zem-1', 'Koffi', '+2290197000009', 'SRID=4326;POINT(2.4190 6.3660)');
insert into responder_alerts (incident_id, responder_id, distance_m, alerted_at)
  values ('inc_a', 'zem-1', 100, now());

-- Signed in as A.
set local role authenticated;
-- Both settings: recent Supabase reads request.jwt.claims, older auth.uid() the .sub one.
select set_config('request.jwt.claims', '{"sub": "00000000-0000-0000-0000-00000000000a", "role": "authenticated"}', true),
       set_config('request.jwt.claim.sub', '00000000-0000-0000-0000-00000000000a', true);
do $$
begin
  assert (select count(*) from users) = 1, 'A must see only their account';
  assert (select id from users) = 'usr_a', 'A must see only usr_a';
  assert (select count(*) from pairing_codes) = 0, 'pairing codes are never visible to clients';
  assert (select count(*) from devices) = 0, 'token hashes are never visible to clients';
  assert (select count(*) from reports) = 0, 'even your own reports go through the API';
  assert (select count(*) from incidents) = 0, 'incidents go through the API';
  assert (select count(*) from incident_events) = 0, 'incident events go through the API';
  assert (select count(*) from units) = 0, 'units go through the API';
  assert (select count(*) from facilities) = 0, 'facilities go through the API';
  assert (select count(*) from incident_positions) = 0, 'positions go through the API';
  assert (select count(*) from responders) = 0, 'responders go through the API';
  assert (select count(*) from responder_alerts) = 0, 'responder alerts go through the API';
end $$;

-- Anonymous: nothing.
reset role;
set local role anon;
select set_config('request.jwt.claims', '{"role": "anon"}', true),
       set_config('request.jwt.claim.sub', '', true);
do $$
begin
  assert (select count(*) from users) = 0, 'anon must see no account';
  assert (select count(*) from reports) = 0, 'anon must see no report';
  assert (select count(*) from incidents) = 0, 'anon must see no incident';
  assert (select count(*) from incident_positions) = 0, 'anon must see no position';
  assert (select count(*) from responders) = 0, 'anon must see no responder';
end $$;
reset role;

-- Constraints.
do $$
begin
  begin
    insert into users (id, name, trusted_name, trusted_phone) values ('usr_x', 'X', 'Awa', '0196000000');
    raise exception 'a non-E.164 trusted phone was accepted';
  exception when check_violation then null;
  end;
  begin
    insert into users (id, name, trusted_name) values ('usr_y', 'Y', 'Awa');
    raise exception 'a trusted name without a phone was accepted';
  exception when check_violation then null;
  end;
  begin
    insert into devices (id, user_id, token_hash, model, os_version, app_version)
      values ('dev_dup', 'usr_b', repeat('a', 64), 'X', 34, '0.1.0');
    raise exception 'a duplicate token hash was accepted';
  exception when unique_violation then null;
  end;
  begin
    update devices set reputation = 1.5 where id = 'dev_a';
    raise exception 'a reputation above 1 was accepted';
  exception when check_violation then null;
  end;
  begin
    insert into reports (id, incident_id, reporter_key, client_report_id, type, role, position,
                         accuracy_m, source, fixed_at, received_at)
      values ('rep_dup', 'inc_a', 'dev:dev_a', '11111111-1111-1111-1111-111111111111',
              'fire', 'witness', 'SRID=4326;POINT(2.4 6.3)', 10, 'gps', now(), now());
    raise exception 'a retried report was stored twice';
  exception when unique_violation then null;
  end;
  begin
    insert into reports (id, incident_id, reporter_key, client_report_id, type, role, position,
                         accuracy_m, source, fixed_at, received_at)
      values ('rep_sp', 'inc_a', 'web:x', gen_random_uuid(), 'fire', 'witness',
              'SRID=4326;POINT(2.4 6.3)', 10, 'saved_place', now(), now());
    raise exception 'a saved_place source without its label was accepted';
  exception when check_violation then null;
  end;
  begin
    insert into reports (id, incident_id, reporter_key, client_report_id, type, role, position,
                         accuracy_m, source, fixed_at, received_at)
      values ('rep_acc', 'inc_a', 'web:x', gen_random_uuid(), 'fire', 'witness',
              'SRID=4326;POINT(2.4 6.3)', 0, 'gps', now(), now());
    raise exception 'a zero accuracy was accepted';
  exception when check_violation then null;
  end;
  begin
    insert into incidents (id, type, state, centroid, radius_m, opened_at, updated_at)
      values ('inc_x', 'fire', 'lost', 'SRID=4326;POINT(2.4 6.3)', 10, now(), now());
    raise exception 'an unknown incident state was accepted';
  exception when invalid_text_representation then null;
  end;
  begin
    insert into incident_positions (incident_id, position, accuracy_m, source, fixed_at,
                                    received_at)
      values ('inc_a', 'SRID=4326;POINT(2.42 6.37)', -1, 'gps', now(), now());
    raise exception 'a negative accuracy was accepted';
  exception when check_violation then null;
  end;
  begin
    update incidents set dismissed_as = 'hoax' where id = 'inc_a';
    raise exception 'a dismissal reason was accepted on an open incident';
  exception when check_violation then null;
  end;
  begin
    update incidents set state = 'dismissed', dismissed_as = 'boring' where id = 'inc_a';
    raise exception 'an unknown dismissal reason was accepted';
  exception when check_violation then null;
  end;
  assert not (select on_duty from responders where id = 'zem-1'), 'alerts are opt-in';
  begin
    update responder_alerts set accepted = true where incident_id = 'inc_a';
    raise exception 'an answer without its time was accepted';
  exception when check_violation then null;
  end;
  -- Distances are in metres: the report sits about 640 m from the facility.
  assert (select extensions.st_distance(r.position, f.position) between 600 and 700
            from reports r, facilities f where r.id = 'rep_a' and f.id = 'fac_1'),
         'geography distances must be in metres';
end $$;

select 'rls_test: all checks passed' as result;
rollback;
