// Twofarms Telemetry · read-car-photo
// Reads a VIN plate or a car photo with an AI vision model and returns the VIN and number plate.
// mode "profile": works out the car's engine from the VIN (public NHTSA decoder) and what the photos showed.
// mode "car": the same for a car already on the server, from everything we know about it (VIN, the engine computer's
//   software ID and protocol, the readings it offers, photo facts), with web search; the spec is saved to the car
//   (cars.details.engine, spec_version 2) unless someone has edited it by hand. Both clients call this for any car
//   without a version-2 spec, so a tester's new car is set up without anyone opening the set-up screen.
// Only signed-in users can call it (the function requires a valid sign-in token).
// The Anthropic API key is a server secret (ANTHROPIC_API_KEY); it never reaches the app.
import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "jsr:@supabase/supabase-js@2";

const CORS = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
};
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { ...CORS, "Content-Type": "application/json" } });

const PROMPT = `You read vehicle identification from a photo taken by a car owner. The photo shows a VIN plate or sticker, a compliance plate, or a car with its number plate.
Reply with one JSON object and nothing else, with these keys:
"vin": the 17-character Vehicle Identification Number exactly as written (capital letters and digits; a VIN never contains I, O or Q), or null if no VIN is legible,
"vin_confidence": "high", "medium" or "low",
"registration": the number plate characters without spaces or separators, or null if no number plate is legible,
"registration_state": the Australian state or territory if the plate shows it (e.g. "QLD"), else null,
"make": the manufacturer if visible or implied by the VIN, else null,
"model": the model, from the plate, badges or the car's shape (e.g. "A4 Cabriolet", "Impreza", "Sprinter"), else null,
"model_year": the model year if printed (or from the build or compliance date), else null. Don't take it from the VIN's 10th character unless the VIN is a North American one: cars built in Japan for Australia (VINs starting with J, e.g. JF1GG9KW4LG... is a 2006 Subaru, not 2020) don't code the year there,
"build_date": a build or manufacture date if printed (e.g. "06/2008"), else null,
"body": the body style if a car is visible (e.g. "convertible", "sedan", "wagon", "van"), else null,
"colour": the paint colour in plain words if a car is visible, else null,
"fuel": "petrol" or "diesel" if a badge, plate or the VIN makes it clear, else null,
"engine_code": the engine code if printed (often the letters before the engine number, e.g. "BFB", "EJ20", "OM642"), else null,
"engine_number": the full engine number if printed, else null,
"transmission_code": the gearbox or transmission code if printed, else null,
"paint_code": the paint code if printed, else null,
"suggested_name": a short name for the car from what you can see, make + model + year if known (e.g. "Audi A4 Cabriolet 2008"), else null,
"notes": one short sentence on anything uncertain, else null.
Never guess characters you cannot read: use null or lower the confidence instead.`;

async function askClaude(key: string, content: unknown[], opt: { model?: string; tools?: unknown[]; max_tokens?: number } = {}): Promise<{ out?: any; fail?: Response }> {
  let r: Response;
  try { r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "authorization": "Bearer " + key, "anthropic-version": "2026-10-21", "content-type": "application/json" },
    body: JSON.stringify({
      model: opt.model || Deno.env.get("READER_MODEL") || "claude-haiku-5-5",
      max_tokens: opt.max_tokens || 8000,   // the model thinks first (on by default); stamped VINs can take a few thousand tokens
      messages: [{ role: "user", content }],
      ...(opt.tools ? { tools: opt.tools } : {}),
    }),
  }); } catch (e) { console.log("READER-FAIL", "Could not reach Anthropic:", String(e)); return { fail: json({ error: "Could not reach the AI service.", detail: String(e) }, 502) }; }
  if (!r.ok) {
    const detail = (await r.text()).slice(0, 500);
    console.log("READER-FAIL", "Anthropic API refused: " + r.status + " " + detail);
    return { fail: json({ error: "The AI reader refused the request (" + r.status + ").", detail }, 502) };
  }
  return { out: await r.json() };
}
function jsonFrom(out: any): { res?: Record<string, any>; fail?: Response } {
  const text = (out.content || []).filter((c: { type: string }) => c.type === "text").map((c: { text: string }) => c.text).join("");
  const lastText = [...(out.content || [])].reverse().find((c: { type: string }) => c.type === "text");
  const m = (lastText && lastText.text.match(/\{[\s\S]*\}/)) || text.match(/\{[\s\S]*\}/);
  if (!m) { console.log("READER-FAIL", "No JSON in answer:", out.stop_reason, JSON.stringify(out).slice(0, 800)); return { fail: json({ error: "The AI reader gave no usable answer (" + out.stop_reason + ").", detail: JSON.stringify(out).slice(0, 300) }, 502) }; }
  try { return { res: JSON.parse(m[0]) }; } catch (e) { console.log("READER-FAIL", "Bad JSON in answer:", String(e), text.slice(0, 800)); return { fail: json({ error: "The AI reader gave no usable answer (bad JSON).", detail: text.slice(0, 300) }, 502) }; }
}

/* Public VIN decoder (US NHTSA vPIC). Best for US-market cars; for others it often still gives the maker, year and engine basics. */
async function vpic(vin: string): Promise<Record<string, string>> {
  try {
    const r = await fetch("https://vpic.nhtsa.dot.gov/api/vehicles/DecodeVinValues/" + vin + "?format=json", { signal: AbortSignal.timeout(6000) });
    const row = (await r.json()).Results?.[0] || {};
    const keep: Record<string, string> = {};
    for (const k of ["Make", "Model", "ModelYear", "Series", "Trim", "BodyClass", "DisplacementL", "EngineCylinders", "EngineConfiguration", "EngineModel", "EngineHP", "EngineKW", "FuelTypePrimary", "Turbo", "TransmissionStyle", "TransmissionSpeeds", "DriveType", "PlantCountry", "Manufacturer", "ErrorText"])
      if (row[k] && row[k] !== "Not Applicable") keep[k] = String(row[k]).slice(0, 200);
    return keep;
  } catch (e) { return { error: "VIN database not reachable: " + String(e) }; }
}

const PROFILE_PROMPT = `You build the profile of one car for a car telemetry app. The app reads the car over its OBD port with an ELM327 adapter; the profile sets the gauge ranges, the warnings after each drive and any extra maker-specific readings.
The facts below can include: photo facts (VIN plate, badges, engine and gearbox codes), a public VIN database (the US NHTSA decoder, which is often incomplete or wrong for cars sold outside the US: trust the VIN's own meaning and the photos over it), and what the car's engine computer reported (its software/calibration ID, protocol, which standard readings it offers, diesel or petrol). A calibration ID or ROM ID is often a part number that pins down the exact engine variant: use it. The car is in Australia unless the facts say otherwise.
Work out the exact engine and gearbox this car most likely has. The engine number usually starts with the exact engine variant (e.g. "EJ201" in "EJ201GWTAE" is the SOHC version, not the EJ204 or EJ205): use the full variant. Use web search when you are not sure of a figure or of which engine the car has; prefer the maker's own figures and specialist sources.
Then reply with one JSON object and nothing else, with these keys:
"name": e.g. "Audi A4 · 1.8T BFB", "short": e.g. "Audi A4 1.8T",
"make", "model", "model_year": number or null: the model year, or your best estimate from the build date, chassis code, engine number and gearbox code (e.g. a GG-series Impreza with an EJ204 is 2005 to 2007: give the most likely year). The VIN's 10th character is the model year only in North American VINs; cars built in Japan for Australia (VINs starting with J) don't code it there, so ignore it for them, and treat a model_year in the facts that matches it as unreliable,
"model_years": the range of model years this engine and body were sold in, e.g. "2005-2007", or null,
"engine": plain description, e.g. "1.8 L turbo petrol, 4 cylinders", "engine_code": string or null,
"powertrain": "combustion", "hybrid", "plug-in hybrid" or "electric",
"fuel": "petrol", "diesel" or "electric" (for an electric car leave every engine figure below null), "displacement_l": number, "cylinders": number, "aspiration": "turbo", "supercharged" or "natural",
"power_kw": number, "power_rpm": number, "torque_nm": number, "torque_rpm_low": number, "torque_rpm_high": number (the flat top of the torque curve; the same as low if it peaks at one speed),
"redline_rpm": number, "idle_rpm": number,
"lug_rpm": the engine speed below which full load strains this engine (about where its torque comes in), number,
"transmission": e.g. "5-speed automatic (Multitronic CVT)", "gears": number of fixed forward gears, or null for a CVT,
"coolant_hot_c": the coolant temperature just above the normal operating band, worth a caution (usually 103 to 110 for modern petrol engines; not the thermostat opening temperature), "coolant_too_hot_c": the temperature that means overheating,
"oil_hot_c", "oil_too_hot_c": the same for engine oil temperature, or null,
"intake_hot_c": intake air temperature under load worth a caution (heat soak; lower for turbo engines), number,
"boost_max_kpa": for a turbo or supercharged engine, the factory peak boost above atmospheric pressure in kPa (e.g. 1.0 bar = 100), else null,
"boost_min_full_load_kpa": the least boost above atmospheric you'd expect at full load above the torque peak on a healthy engine, else null,
"battery_kwh", "usable_kwh": traction battery size for an electric car or hybrid, else null, "battery_chemistry": e.g. "NMC", "LFP", or null,
"motor_kw": total motor power for an electric car, else null, "max_ac_kw", "max_dc_kw": charging limits, else null, "range_km": rated range (WLTP if known), else null,
"weak_points": up to 5 known problems of this engine or car that telemetry could catch early, each {"title": short, "watch": one of "coolant", "oil", "boost", "battery", "fuel_trim", "intake", "rail", "exhaust", "gearbox", "rpm", "other", "detail": one sentence on what the readings would show},
"maker_readings": readings beyond standard OBD that this exact engine computer is known to answer and that are worth having (e.g. oil temperature, actual boost, gearbox temperature, DPF soot load, injector corrections), at most 6. Each {"key": snake_case, "name": plain name, "unit", "ecu": the CAN request header as 3 hex digits ("7E0" engine, "7E1" gearbox) or null on a non-CAN car, "request": the request as hex, mode 22 with a 2-byte identifier (e.g. "22F40C") or mode 21 with a 1-byte local identifier (e.g. "2101"), "formula": how to get the value from the data bytes after the echoed identifier, using A, B, C, D for the first four bytes and only + - * / ( ) and numbers (e.g. "(A*256+B)/10-40"), "min", "max": the range a correct reading stays in, "hot", "too_hot": caution and warning thresholds or null, "why": one short phrase}. The app tests each one on the car and drops any that doesn't answer in range, but only list readings you have good grounds for (documented for this maker and engine computer); an empty list is better than guesses,
"dtc_meanings": the maker-specific fault codes (P1xxx, P2xxx and others not in the generic SAE list) most often seen on this car, as {"P1234": "plain meaning"}, at most 30, or {},
"confidence": "high", "medium" or "low", how sure you are this is the right engine,
"alternatives": other engines this car could have, one short phrase, or null,
"needs": what would make the profile more certain, as a list from "vin_photo", "engine_code", "model", "year", "fuel", or [],
"basis": one or two sentences on what you based this on,
"review_note": one sentence for the team on anything they should check by hand, or null.
Use null for anything you cannot estimate sensibly.`;

const HEX = /^[0-9A-F]+$/;
/* Keep only maker readings the phone can safely run: hex request of mode 21/22, a 3-digit header, a formula of A-D, numbers and arithmetic. */
function cleanSpec(spec: Record<string, any>) {
  const mr = Array.isArray(spec.maker_readings) ? spec.maker_readings : [];
  spec.maker_readings = mr.filter((m: any) => m && typeof m.key === "string" && typeof m.request === "string" && typeof m.formula === "string")
    .map((m: any) => ({ ...m, key: m.key.toLowerCase().replace(/[^a-z0-9_]/g, "_").slice(0, 30), request: m.request.toUpperCase().replace(/\s/g, ""), ecu: typeof m.ecu === "string" ? m.ecu.toUpperCase().replace(/\s/g, "") : null }))
    .filter((m: any) => HEX.test(m.request) && /^2[12]/.test(m.request) && m.request.length >= 4 && m.request.length <= 6 && (!m.ecu || /^[0-9A-F]{3}$/.test(m.ecu))
      && /^[A-D0-9+\-*/(). ]+$/.test(m.formula) && Number.isFinite(+m.min) && Number.isFinite(+m.max) && +m.max > +m.min)
    .slice(0, 6);
  if (!spec.dtc_meanings || typeof spec.dtc_meanings !== "object" || Array.isArray(spec.dtc_meanings)) spec.dtc_meanings = {};
  const d: Record<string, string> = {};
  for (const [k, v] of Object.entries(spec.dtc_meanings).slice(0, 40)) if (/^[PCBU][0-9A-F]{4}$/.test(k) && typeof v === "string") d[k] = v.slice(0, 160);
  spec.dtc_meanings = d;
  if (!Array.isArray(spec.weak_points)) spec.weak_points = [];
  spec.weak_points = spec.weak_points.slice(0, 5);
  if (!Array.isArray(spec.needs)) spec.needs = [];
  return spec;
}
const SEARCH = [{ type: "web_search_20250305", name: "web_search", max_uses: 3 }];
async function buildSpec(key: string, facts: Record<string, unknown>) {
  const vin = typeof facts.vin === "string" && /^[A-HJ-NPR-Z0-9]{17}$/.test(facts.vin) ? facts.vin : null;
  const db = vin ? await vpic(vin) : {};
  const text = JSON.stringify({ ...facts, vin_database: db }, null, 1).slice(0, 8000);
  const content = [{ type: "text", text: PROFILE_PROMPT + "\n\nFacts:\n" + text }], model = Deno.env.get("SPEC_MODEL") || "claude-sonnet-5-5";
  let a = await askClaude(key, content, { model, tools: SEARCH, max_tokens: 16000 });
  if (a.fail) a = await askClaude(key, content, { model, max_tokens: 16000 });   // web search not available to this key: knowledge only
  if (a.fail) return { fail: a.fail };
  const j = jsonFrom(a.out); if (j.fail) return { fail: j.fail };
  const sources = [...new Set((a.out.content || []).filter((c: any) => c.type === "web_search_tool_result" && Array.isArray(c.content))
    .flatMap((c: any) => c.content.map((r: any) => r.url)).filter(Boolean))].slice(0, 12);
  const spec = cleanSpec({ ...j.res, spec_version: 2, looked_up_at: new Date().toISOString(), model_used: a.out.model, sources });
  return { spec, db };
}

/* R52: a model year that matches position 10 of a Japan-built VIN (which doesn't code the year there) came from a misreading */
const YEAR_CH = "ABCDEFGHJKLMNPRSTVWXY123456789";
function yearFromVinOnly(vin: unknown, year: number): boolean {
  if (typeof vin !== "string" || vin.length !== 17 || vin[0] !== "J") return false;
  const i = YEAR_CH.indexOf(vin[9]); return i >= 0 && (year === 2010 + i || year === 1980 + i);
}

/* A signed-in user's client: reads and writes only what that user may (row-level security). */
function userClient(req: Request) {
  return createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_ANON_KEY") || req.headers.get("apikey") || "", {
    global: { headers: { Authorization: req.headers.get("Authorization") || "" } }, auth: { persistSession: false } });
}
async function carMode(req: Request, key: string, carId: string, force: boolean) {
  const sb = userClient(req);
  const { data: car, error } = await sb.from("cars").select("id,name,vin,make,model,model_year,registration,profile,details").eq("id", carId).single();
  if (error || !car) return json({ error: "No such car, or no access to it." }, 404);
  const d = car.details || {};
  if (d.engine && d.engine.edited && !force) return json({ skipped: "edited by hand", engine: d.engine });
  if (d.engine && d.engine.spec_version >= 2 && !force) return json({ skipped: "already looked up", engine: d.engine });
  if (d.spec_pending && Date.now() - Date.parse(d.spec_pending) < 4 * 60000 && !force) return json({ skipped: "lookup already running" }, 202);
  await sb.from("cars").update({ details: { ...d, spec_pending: new Date().toISOString() } }).eq("id", carId);
  const fp = d.fingerprint || {};
  const facts = {
    name: car.name, vin: car.vin, make: car.make, model: car.model, model_year: car.model_year, registration_state: d.registration_state || null,
    from_photos: Object.fromEntries(["engine_code", "engine_number", "transmission_code", "build_date", "body", "fuel", "colour", "paint_code"].filter(k => d[k]).map(k => [k, d[k]])),
    engine_computer: fp.protocol ? { calibration_or_rom_id: fp.calid || null, protocol: fp.protocol, standard_readings_offered: fp.pids || null, ignition: fp.power === "electric" ? "none reported (likely electric)" : fp.diesel ? "compression (diesel)" : "spark (petrol)", ...(fp.fuel_code != null ? { j1979_fuel_type_code: fp.fuel_code } : {}) } : null,
    powertrain_seen: d.powertrain || fp.power || null, ...(d.ev && d.ev.reported_by_driver ? { driver_says: "electric car; gave no standard OBD data" } : {}),
    earlier_guess: d.engine ? { name: d.engine.name, engine_code: d.engine.engine_code, confidence: d.engine.confidence } : null,
    market: "Australia",
  };
  const b = await buildSpec(key, facts);
  // read again: the phone may have changed the car meanwhile
  const { data: now } = await sb.from("cars").select("details,profile,make,model,model_year").eq("id", carId).single();
  const nd = { ...((now && now.details) || d) }; delete nd.spec_pending;
  if (b.fail) { nd.spec_error = new Date().toISOString(); await sb.from("cars").update({ details: nd }).eq("id", carId); return b.fail; }
  const spec = b.spec!;
  if (nd.engine && nd.engine.edited && !force) { await sb.from("cars").update({ details: nd }).eq("id", carId); return json({ skipped: "edited by hand meanwhile" }); }
  nd.engine = spec; delete nd.spec_error;
  const patch: Record<string, unknown> = { details: nd, profile: "car:" + carId };
  if (now && !now.make && spec.make) patch.make = String(spec.make).slice(0, 60);
  if (now && !now.model && spec.model) patch.model = String(spec.model).slice(0, 80);
  if (now && Number.isInteger(spec.model_year) && (!now.model_year || yearFromVinOnly(car.vin, now.model_year))) patch.model_year = spec.model_year;
  const u = await sb.from("cars").update(patch).eq("id", carId);
  if (u.error) return json({ error: "Couldn't save the spec: " + u.error.message }, 500);
  return json({ engine: spec, vin_database: b.db });
}

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return json({ error: "Use POST." }, 405);
  const key = Deno.env.get("ANTHROPIC_API_KEY");
  if (!key) return json({ error: "The reader isn't set up on the server yet (no API key)." }, 503);

  let body: { image?: string; media_type?: string; mode?: string; car?: Record<string, unknown> };
  try { body = await req.json(); } catch { return json({ error: "Send JSON: { image: <base64 JPEG> }." }, 400); }

  if ((body as any).mode === "car") {
    const id = String((body as any).car_id || "");
    if (!/^[0-9a-f-]{36}$/.test(id)) return json({ error: "Send { mode: 'car', car_id }." }, 400);
    return carMode(req, key, id, !!(body as any).force);
  }
  if ((body as any).mode === "profile") {
    const car = (body as any).car || {};
    const b = await buildSpec(key, { vin: car.vin || null, from_photos: car, market: car.market || "Australia" });
    if (b.fail) return b.fail;
    return json({ ...b.spec, vin_database: b.db });
  }
  const image = (body.image || "").replace(/^data:[^,]+,/, "");
  const mediaType = ["image/jpeg", "image/png", "image/webp"].includes(body.media_type || "") ? body.media_type! : "image/jpeg";
  if (!image || image.length > 7_000_000) return json({ error: "Send one photo of up to about 5 MB." }, 400);
  const a = await askClaude(key, [
    { type: "image", source: { type: "base64", media_type: mediaType, data: image } },
    { type: "text", text: PROMPT },
  ]);
  if (a.fail) return a.fail;
  const out = a.out;
  const j = jsonFrom(out); if (j.fail) return j.fail;
  const res = j.res!;
  // tidy and validate
  const vin = typeof res.vin === "string" ? res.vin.toUpperCase().replace(/[^A-Z0-9]/g, "") : null;
  res.vin = vin && /^[A-HJ-NPR-Z0-9]{17}$/.test(vin) ? vin : null;
  const rego = typeof res.registration === "string" ? res.registration.toUpperCase().replace(/[^A-Z0-9]/g, "") : null;
  res.registration = rego && rego.length >= 2 && rego.length <= 9 ? rego : null;
  res.model_used = out.model;
  return json(res);
});
