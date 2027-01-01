insert into funds (name, category) values
    ('CDT', 'portfolio'),
    ('IVP', 'portfolio'),
    ('O-week', 'activity');

insert into budgets (fund_id, period, allocated_amount) values
    (1, '2025-26', 200.00),
    (2, '2025-26', 300.00),
    (3, '2025-26', 1500.00);

insert into users (name, email, password_hash, role) values
    ('Treasurer', 'treasurer@example.invalid', '<treasurer Argon2 hash>', 'treasurer'),
    ('Exec', 'exec@example.invalid', '<exec Argon2 hash>', 'exec');