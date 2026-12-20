-- KinGuard schema v4: buyer view (#65). A fleet console is a device with the role `buyer`;
-- it reads the incidents reported by the other devices of its own account.
-- After the first deployment, never edit a migration: add a new one.

alter type device_role add value if not exists 'buyer';

-- GET /fleet/incidents looks reports up by device.
create index if not exists reports_device on reports (device_id) where device_id is not null;
