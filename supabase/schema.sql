-- =====================================================================
-- Twofarms Telemetry · full database schema (version 2)
-- Cars, drives, streamed batches, fleets and their members, private file storage.
-- Row-level security: a user sees their own cars and their fleets' cars, with
-- their drives, batches and files. Nobody can delete through the API.
-- =====================================================================

create extension if not exists pgcrypto;

-- ---------- fleets ----------
create table if not exists public.fleets (
  id          uuid primary key default gen_random_uuid(),
  name        text not null,
  created_by  uuid not null default auth.uid() references auth.users (id),
  created_at  timestamptz not null default now()
);
create table if not exists public.fleet_members (
  fleet_id  uuid not null references public.fleets (id),
  user_id   uuid not null references auth.users (id),
  role      text not null default 'member' check (role in ('owner', 'member')),
  added_at  timestamptz not null default now(),
  primary key (fleet_id, user_id)
);
create index if not exists fleet_members_user_idx on public.fleet_members (user_id);

-- ---------- cars ----------
create table if not exists public.cars (
  id          uuid primary key default gen_random_uuid(),
  owner       uuid not null default auth.uid() references auth.users (id),
  fleet_id    uuid references public.fleets (id),
  name        text not null,
  profile     text not null default 'petrol',
  vin         text,
  photo_path  text,
  details     jsonb not null default '{}'::jsonb,
  created_at  timestamptz not null default now()
);
create index if not exists cars_owner_idx on public.cars (owner);
create index if not exists cars_fleet_idx on public.cars (fleet_id);

-- ---------- drives ----------
create table if not exists public.drives (
  id          uuid primary key default gen_random_uuid(),
  owner       uuid not null default auth.uid() references auth.users (id),
  car_id      uuid not null references public.cars (id),
  started_at  timestamptz not null,
  ended_at    timestamptz,
  kind        text not null check (kind in ('raw log', 'values table', 'stream')),
  source      text,
  file_path   text,
  summary     jsonb not null default '{}'::jsonb,
  archived    boolean not null default false,
  created_at  timestamptz not null default now(),
  unique (car_id, started_at, kind)
);
create index if not exists drives_car_idx on public.drives (car_id, started_at);

-- ---------- batches (live streaming) ----------
create table if not exists public.batches (
  drive_id     uuid not null references public.drives (id),
  seq          integer not null,
  owner        uuid not null default auth.uid() references auth.users (id),
  first_at     timestamptz,
  last_at      timestamptz,
  raw          jsonb not null default '[]'::jsonb,
  rows         jsonb not null default '[]'::jsonb,
  received_at  timestamptz not null default now(),
  primary key (drive_id, seq)
);

-- ---------- access checks (in a schema the API doesn't expose) ----------
create schema if not exists private;
revoke all on schema private from public;
grant usage on schema private to authenticated;

create or replace function private.is_member(fid uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.fleet_members m where m.fleet_id = fid and m.user_id = auth.uid());
$$;
create or replace function private.can_see_car(cid uuid) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.cars c where c.id = cid
                 and (c.owner = auth.uid() or (c.fleet_id is not null and private.is_member(c.fleet_id))));
$$;
create or replace function private.can_see_car_path(path text) returns boolean
language sql stable security definer set search_path = '' as $$
  select exists (select 1 from public.cars c
                 where c.id::text = (storage.foldername(path))[2] and private.can_see_car(c.id));
$$;
revoke all on function private.is_member(uuid), private.can_see_car(uuid), private.can_see_car_path(text) from public, anon;
grant execute on function private.is_member(uuid), private.can_see_car(uuid), private.can_see_car_path(text) to authenticated;

-- ---------- row-level security ----------
alter table public.fleets        enable row level security;
alter table public.fleet_members enable row level security;
alter table public.cars          enable row level security;
alter table public.drives        enable row level security;
alter table public.batches       enable row level security;

create policy "fleets: members read" on public.fleets for select to authenticated using (private.is_member(id));
create policy "fleet members: members read" on public.fleet_members for select to authenticated using (private.is_member(fleet_id));

create policy "cars: read" on public.cars for select to authenticated
  using (owner = auth.uid() or (fleet_id is not null and private.is_member(fleet_id)));
create policy "cars: add" on public.cars for insert to authenticated
  with check (owner = auth.uid() and (fleet_id is null or private.is_member(fleet_id)));
create policy "cars: change" on public.cars for update to authenticated
  using (owner = auth.uid() or (fleet_id is not null and private.is_member(fleet_id)))
  with check ((fleet_id is null and owner = auth.uid()) or (fleet_id is not null and private.is_member(fleet_id)));

create policy "drives: read" on public.drives for select to authenticated using (private.can_see_car(car_id));
create policy "drives: add" on public.drives for insert to authenticated with check (owner = auth.uid() and private.can_see_car(car_id));
create policy "drives: change" on public.drives for update to authenticated using (private.can_see_car(car_id)) with check (private.can_see_car(car_id));

create policy "batches: read" on public.batches for select to authenticated
  using (exists (select 1 from public.drives d where d.id = drive_id and private.can_see_car(d.car_id)));
create policy "batches: add" on public.batches for insert to authenticated
  with check (owner = auth.uid() and exists (select 1 from public.drives d where d.id = drive_id and private.can_see_car(d.car_id)));

-- Exactly the rights the app needs. No deletes, nothing for signed-out visitors.
revoke all on public.fleets, public.fleet_members, public.cars, public.drives, public.batches from anon, authenticated;
grant select on public.fleets, public.fleet_members to authenticated;
grant select, insert, update on public.cars, public.drives to authenticated;
grant select, insert on public.batches to authenticated;

-- ---------- private file storage: <uploader id>/<car id>/<file> ----------
insert into storage.buckets (id, name, public)
values ('drive-files', 'drive-files', false), ('car-photos', 'car-photos', false)
on conflict (id) do nothing;

create policy "car files: read" on storage.objects for select to authenticated
  using (bucket_id in ('drive-files', 'car-photos') and private.can_see_car_path(name));
create policy "car files: add" on storage.objects for insert to authenticated
  with check (bucket_id in ('drive-files', 'car-photos') and (storage.foldername(name))[1] = auth.uid()::text
              and private.can_see_car_path(name));
create policy "car files: change" on storage.objects for update to authenticated
  using (bucket_id in ('drive-files', 'car-photos') and (storage.foldername(name))[1] = auth.uid()::text)
  with check (bucket_id in ('drive-files', 'car-photos') and (storage.foldername(name))[1] = auth.uid()::text
              and private.can_see_car_path(name));
