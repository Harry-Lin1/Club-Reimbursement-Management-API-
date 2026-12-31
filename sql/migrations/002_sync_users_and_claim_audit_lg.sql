-- 002_sync_users_and_claim_audit_log.sql

alter table users add column if not exists name text;

update users
set name = split_part(email, '@', 1)
where name is null;

alter table users alter column name set not null;

create table if not exists claim_audit_log (
    id serial primary key,
    claim_id integer not null references claims(id) on delete cascade,
    actor_user_id integer references users(id) on delete set null,
    action text not null,
    previous_status text,
    new_status text,
    note text,
    changed_at timestamptz not null default now()
);

create index if not exists idx_claim_audit_log_claim_id
    on claim_audit_log (claim_id, changed_at desc);