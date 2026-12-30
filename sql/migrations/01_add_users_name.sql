 begin;

   alter table users add column name text;

   -- Backfill existing users with verified names before making the column required.
   -- Example only; replace with your own safe data source:
   -- update users set name = 'Example Name' where id = 1;

   do $$
   begin
       if exists (select 1 from users where name is null) then
           raise exception 'Backfill users.name for every existing user first';
       end if;
   end
   $$;

   alter table users alter column name set not null;

   commit;