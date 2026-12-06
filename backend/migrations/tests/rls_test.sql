-- RLS and constraint checks for schema v1. Runs in a transaction and rolls back.
--   psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -f migrations/tests/rls_test.sql
-- Needs the Supabase roles and auth.uid() (Supabase project or the supabase/postgres image).
begin;

insert into users (id, auth_user_id, name) values
  ('usr_a', '00000000-0000-0000-0000-00000000000a', 'Awa'),
  ('usr_b', '00000000-0000-0000-0000-00000000000b', 'Koffi');
insert into devices (id, user_id, token_hash, model, os_version, app_version)
  values ('dev_a', 'usr_a', repeat('a', 64), 'TECNO', 34, '0.1.0');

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
end $$;

-- Anonymous: nothing.
reset role;
set local role anon;
select set_config('request.jwt.claims', '{"role": "anon"}', true),
       set_config('request.jwt.claim.sub', '', true);
do $$
begin
  assert (select count(*) from users) = 0, 'anon must see no account';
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
end $$;

select 'rls_test: all checks passed' as result;
rollback;
