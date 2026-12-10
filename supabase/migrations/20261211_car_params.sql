-- R51: per-car parameter sets and the alert knowledge base
create table if not exists public.alert_rules (
  id text primary key,
  version int not null default 1,
  title text not null,
  category text not null,
  severity text not null check (severity in ('red','yellow','blue')),
  description text not null,
  applies jsonb not null default '{}'::jsonb,   -- which cars: {engine:true}, {turbo:true}, {fuel:['diesel']}
  params jsonb not null default '[]'::jsonb,    -- [{key,label,unit,default,diesel?,spec?,learn?,step?}]
  enabled_default boolean not null default true,
  notes text,
  updated_at timestamptz not null default now()
);
alter table public.alert_rules enable row level security;
drop policy if exists "signed-in users read the alert rules" on public.alert_rules;
create policy "signed-in users read the alert rules" on public.alert_rules for select to authenticated using (true);

create table if not exists public.car_params (
  car_id uuid primary key references public.cars(id) on delete cascade,
  version int not null default 1,
  kb_stamp text,                                  -- rule ids and versions this set was built against
  spec_stamp text,                                -- the car spec (looked_up_at or edit time) it was built from
  spec jsonb not null default '{}'::jsonb,       -- the car's figures: torque band, redline, idle, power ...
  rules jsonb not null default '{}'::jsonb,      -- {rule_id: {on: bool, why?: text, v: {param: value}}}
  sources jsonb not null default '{}'::jsonb,    -- {"spec.redline_rpm" | "rule_id.param": "spec lookup" | "knowledge base" | "same engine: <car>" | "own drives" | "edited by <email>"}
  learned jsonb not null default '{}'::jsonb,    -- baselines from the car's own drives
  reviewed_by text, reviewed_at timestamptz,      -- checked by a person: then a template for cars with the same engine
  generated_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by text
);
alter table public.car_params enable row level security;
drop policy if exists "car params follow the car" on public.car_params;
create policy "car params follow the car" on public.car_params for all to authenticated
  using (exists (select 1 from public.cars c where c.id = car_id))
  with check (exists (select 1 from public.cars c where c.id = car_id));

create table if not exists public.car_params_history (
  id bigserial primary key,
  car_id uuid not null references public.cars(id) on delete cascade,
  version int not null,
  snapshot jsonb not null,
  changed_by text,
  changed_at timestamptz not null default now()
);
create index if not exists car_params_history_car on public.car_params_history (car_id, version);
alter table public.car_params_history enable row level security;
drop policy if exists "history follows the car (read)" on public.car_params_history;
create policy "history follows the car (read)" on public.car_params_history for select to authenticated using (exists (select 1 from public.cars c where c.id = car_id));
drop policy if exists "history follows the car (add)" on public.car_params_history;
create policy "history follows the car (add)" on public.car_params_history for insert to authenticated with check (exists (select 1 from public.cars c where c.id = car_id));

-- every saved version is kept
create or replace function public.car_params_keep_history() returns trigger language plpgsql set search_path = public as $$
begin
  insert into public.car_params_history (car_id, version, snapshot, changed_by)
  values (new.car_id, new.version, jsonb_build_object('spec', new.spec, 'rules', new.rules, 'sources', new.sources, 'learned', new.learned, 'kb_stamp', new.kb_stamp, 'spec_stamp', new.spec_stamp, 'reviewed_by', new.reviewed_by, 'reviewed_at', new.reviewed_at), new.updated_by);
  return new;
end $$;
drop trigger if exists car_params_history on public.car_params;
create trigger car_params_history after insert or update on public.car_params for each row execute function public.car_params_keep_history();

insert into public.alert_rules (id, version, title, category, severity, description, applies, params) values
('red_zone', 1, 'Revs in the red zone', 'engine', 'red', 'Engine speed at or above the warning line just below the redline.', '{"engine": true}'::jsonb, '[{"key": "margin_rpm", "label": "Warning starts below the redline by", "unit": "rpm", "default": 500, "diesel": 400}]'::jsonb),
('coolant', 1, 'Coolant hot / too hot', 'cooling', 'red', 'Coolant temperature above this engine''s normal band (caution) or at overheating (warning). Also colours the coolant gauge.', '{"engine": true}'::jsonb, '[{"key": "hot_c", "label": "Hot from", "unit": "°C", "default": 105, "spec": "coolant_hot_c", "learn": "coolant_hot"}, {"key": "too_hot_c", "label": "Too hot from", "unit": "°C", "default": 112, "spec": "coolant_too_hot_c"}, {"key": "min_s", "label": "Hot for at least", "unit": "s", "default": 10}]'::jsonb),
('oil_temp', 1, 'Oil hot / too hot', 'cooling', 'red', 'Engine oil temperature (standard reading, or a maker-specific one) above this engine''s limits.', '{"engine": true}'::jsonb, '[{"key": "hot_c", "label": "Hot from", "unit": "°C", "default": 125, "spec": "oil_hot_c"}, {"key": "too_hot_c", "label": "Too hot from", "unit": "°C", "default": 140, "spec": "oil_too_hot_c"}]'::jsonb),
('maker_limits', 1, 'Maker readings over their limits', 'engine', 'red', 'Maker-specific readings (gearbox temperature, DPF load and others) above the limits in the car''s spec.', '{}'::jsonb, '[]'::jsonb),
('battery', 1, 'Battery not charging', 'electrical', 'yellow', 'Battery voltage stays low with the engine running: alternator, belt or wiring.', '{"engine": true}'::jsonb, '[{"key": "min_v", "label": "Below", "unit": "V", "default": 13.0, "step": 0.1}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 10}]'::jsonb),
('fuel_mixture', 1, 'Fuel mixture off', 'fuel', 'yellow', 'Total fuel trim (short + long term) far from this car''s normal, per cylinder bank: vacuum leaks, injectors, airflow sensor.', '{"fuel": ["petrol"]}'::jsonb, '[{"key": "max_pct", "label": "Total trim beyond ±", "unit": "%", "default": 10}, {"key": "baseline_pct", "label": "This car''s normal total trim", "unit": "%", "default": 0, "learn": "trim_baseline", "step": 0.1}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 0}]'::jsonb),
('banks_differ', 1, 'Engine banks running differently', 'fuel', 'yellow', 'One cylinder bank''s total fuel trim differs from the other''s with the engine warm: a leak, injector or sensor on that side (V6, V8, flat engines).', '{"fuel": ["petrol"]}'::jsonb, '[{"key": "diff_pct", "label": "Banks differ by at least", "unit": "%", "default": 8}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 30}]'::jsonb),
('lugging', 1, 'Lugging the engine', 'driving', 'yellow', 'Full load at low revs strains the drivetrain and, on a diesel, makes soot.', '{"engine": true}'::jsonb, '[{"key": "below_rpm", "label": "Full load below", "unit": "rpm", "default": 1600, "diesel": 1400, "spec": "lug_rpm"}, {"key": "load_pct", "label": "Load at least", "unit": "%", "default": 85}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 4}]'::jsonb),
('low_boost', 1, 'Low boost at full load', 'boost', 'yellow', 'Too little boost at full throttle: a split intercooler hose, leaking clamp or a lazy turbo.', '{"turbo": true}'::jsonb, '[{"key": "min_kpa", "label": "Boost under", "unit": "kPa", "default": 40, "spec": "boost_min_full_load_kpa"}, {"key": "from_rpm", "label": "Above", "unit": "rpm", "default": 2200}, {"key": "load_pct", "label": "Load at least", "unit": "%", "default": 90}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 3}]'::jsonb),
('over_boost', 1, 'Over-boost', 'boost', 'red', 'Boost well above the factory peak: wastegate or boost control. Only where the standard reading (max 255 kPa) can show it.', '{"turbo": true}'::jsonb, '[{"key": "max_kpa", "label": "Factory peak boost", "unit": "kPa", "default": null, "spec": "boost_max_kpa"}, {"key": "over_pct", "label": "Warn above the peak by", "unit": "%", "default": 15}]'::jsonb),
('hot_intake', 1, 'Hot intake air under load', 'engine', 'yellow', 'Heat soak: the intercooler or airbox isn''t keeping up, costing power.', '{"engine": true}'::jsonb, '[{"key": "hot_c", "label": "Intake air from", "unit": "°C", "default": 60, "spec": "intake_hot_c"}, {"key": "load_pct", "label": "Load at least", "unit": "%", "default": 70}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 0}]'::jsonb),
('cold_work', 1, 'Worked hard while cold', 'driving', 'yellow', 'High revs or heavy load before the engine has warmed up.', '{"engine": true}'::jsonb, '[{"key": "cold_c", "label": "Coolant under", "unit": "°C", "default": 60}, {"key": "rpm", "label": "Revs from", "unit": "rpm", "default": 3000}, {"key": "load_pct", "label": "or load from", "unit": "%", "default": 80}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 2}]'::jsonb),
('long_idle', 1, 'Long idle', 'driving', 'blue', 'Standing with the engine running: wasted fuel, and on a diesel unburnt fuel and soot.', '{"engine": true}'::jsonb, '[{"key": "min_s", "label": "Standing for at least", "unit": "s", "default": 300}]'::jsonb),
('harsh_braking', 1, 'Harsh braking', 'driving', 'yellow', 'Slowing faster than a set rate (12 km/h per second ≈ 0.34 g).', '{}'::jsonb, '[{"key": "kmh_s", "label": "Slowing at", "unit": "km/h per s", "default": 12}]'::jsonb),
('hard_accel', 1, 'Hard acceleration', 'driving', 'yellow', 'Gaining speed faster than a set rate.', '{}'::jsonb, '[{"key": "kmh_s", "label": "Gaining", "unit": "km/h per s", "default": 12}]'::jsonb),
('stopped_hot', 1, 'Stopped straight after hard work', 'driving', 'yellow', 'Engine switched off right after heavy load, without letting the turbo cool.', '{"turbo": true}'::jsonb, '[{"key": "load_pct", "label": "Load from", "unit": "%", "default": 80}, {"key": "window_s", "label": "In the last", "unit": "s", "default": 60}]'::jsonb),
('dpf_regen', 1, 'DPF regeneration (and interrupted burns)', 'exhaust', 'blue', 'Exhaust or catalyst temperature held high: the particulate filter burning off soot; flagged when the engine is switched off mid-burn.', '{"fuel": ["diesel"]}'::jsonb, '[{"key": "temp_c", "label": "Exhaust from", "unit": "°C", "default": 550}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 30}]'::jsonb),
('rail_low', 1, 'Fuel rail pressure low under load', 'fuel', 'yellow', 'Common-rail pressure too low at full load: fuel filter, pump or pressure regulator.', '{"fuel": ["diesel"]}'::jsonb, '[{"key": "min_bar", "label": "Under", "unit": "bar", "default": 600}, {"key": "from_rpm", "label": "Above", "unit": "rpm", "default": 2000}, {"key": "load_pct", "label": "Load at least", "unit": "%", "default": 85}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 2}]'::jsonb),
('rich_load', 1, 'Rich mixture under load (smoke)', 'fuel', 'yellow', 'Diesel lambda too low under load: air leak, turbo or injector issue.', '{"fuel": ["diesel"]}'::jsonb, '[{"key": "lambda", "label": "Lambda under", "unit": "λ", "default": 1.15, "step": 0.01}, {"key": "load_pct", "label": "Load at least", "unit": "%", "default": 70}]'::jsonb),
('pedal_sensors', 1, 'Accelerator pedal sensors disagree', 'electrical', 'red', 'The two pedal position sensors should move together.', '{}'::jsonb, '[{"key": "diff_pct", "label": "Differ by more than", "unit": "%", "default": 12}, {"key": "min_s", "label": "For at least", "unit": "s", "default": 2}]'::jsonb),
('fuel_level', 1, 'Refuelled / fuel lost while parked', 'fuel', 'blue', 'Refuels during or between drives, and fuel level dropping while parked (leak or theft).', '{}'::jsonb, '[{"key": "refuel_pct", "label": "Refuel: level up by", "unit": "%", "default": 10}, {"key": "drop_pct", "label": "Parked: level down by", "unit": "%", "default": 5}]'::jsonb),
('boost_range', 1, 'Boost above the reading''s range', 'boost', 'blue', 'The standard boost reading tops out at 255 kPa; real boost was higher.', '{"turbo": true}'::jsonb, '[]'::jsonb),
('fault_codes', 1, 'Fault codes', 'faults', 'red', 'Stored, pending and permanent fault codes read at connect, with meanings from the generic list and the maker''s codes in the spec.', '{}'::jsonb, '[]'::jsonb),
('mil_distance', 1, 'Driven with the warning light on', 'faults', 'blue', 'Distance driven since the check-engine light came on.', '{}'::jsonb, '[]'::jsonb),
('data_gap', 1, 'No data', 'data', 'blue', 'A gap in the recording: adapter dropout, or the engine was off.', '{}'::jsonb, '[{"key": "gap_s", "label": "Gaps longer than", "unit": "s", "default": 5}]'::jsonb)
on conflict (id) do update set version = excluded.version, title = excluded.title, category = excluded.category, severity = excluded.severity,
  description = excluded.description, applies = excluded.applies, params = excluded.params, updated_at = now()
  where public.alert_rules.version < excluded.version;
