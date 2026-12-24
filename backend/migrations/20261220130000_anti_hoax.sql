-- KinGuard schema: anti-hoax (#72).
-- After the first deployment, never edit a migration: add a new one.

-- Why a dispatcher dismissed an incident. A hoax lowers the weight of its senders for
-- 30 days (counted from these rows, no score is stored); a duplicate does not.
alter table incidents
  add column dismissed_as text check (dismissed_as in ('hoax', 'duplicate')),
  add constraint incidents_dismissed_as_state
    check (dismissed_as is null or state = 'dismissed');

-- To count independent people, not senders (app/incidents/witnesses.py).
alter table reports
  -- 'usr:<account id>' for an ordinary paired phone, else the reporter key.
  add column witness_key text check (char_length(witness_key) <= 80),
  -- Keyed hash of the sender's network, never the address. Forgotten after a day.
  add column network_key text check (char_length(network_key) <= 80);
create index reports_network_to_forget on reports (received_at) where network_key is not null;
