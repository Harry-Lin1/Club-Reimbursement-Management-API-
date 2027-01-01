create domain category_type as text
    check (value in ('portfolio', 'activity', 'other'));

create domain claim_status as text
    check (value in ('submitted', 'approved', 'rejected', 'paid', 'withdrawn'));

create domain role_type as text
    check (value in ('member', 'treasurer', 'exec'));

create table funds (
    id serial primary key,
    name text unique not null,
    category category_type not null
);

create table budgets (
    id serial primary key,
    fund_id int not null references funds(id),
    period text not null,
    allocated_amount numeric(10,2) not null check (allocated_amount >= 0),
    unique (fund_id, period),
    check (period ~ '^[0-9]{4}-[0-9]{2}$') -- 2025-26
);

create table users (
    id serial primary key,
    name text not null,
    email text unique not null,
    password_hash text not null,
    role role_type not null,
    created_at timestamptz not null default now()
);

create table claims (
    id serial primary key,
    budget_id int not null references budgets(id),
    user_id int not null references users(id),
    amount numeric(10,2) not null check (amount > 0),
    description text not null,
    receipt_url text not null,
    status claim_status not null default 'submitted',
    submitted_at timestamptz not null default now()
);

create table claim_audit_log (
    id serial primary key,
    claim_id int not null references claims(id),
    previous_status claim_status not null,
    new_status claim_status not null,
    actor_user_id int not null references users(id),
    changed_at timestamptz not null default now()
);

create index claim_audit_log_claim_changed_idx
    on claim_audit_log (claim_id, changed_at, id);
