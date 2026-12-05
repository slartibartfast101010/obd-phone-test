// Twofarms Telemetry · read-car-photo
// Reads a VIN plate or a car photo with an AI vision model and returns the VIN and number plate.
// mode "profile": works out the car's engine from the VIN (public NHTSA decoder) and what the photos showed.
// Only signed-in users can call it (the function requires a valid sign-in token).
// The Anthropic API key is a server secret (ANTHROPIC_API_KEY); it never reaches the app.
import "jsr:@supabase/functions-js/edge-runtime.d.ts";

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
"model_year": the model year if printed or reliably implied by the VIN, else null,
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

async function askClaude(key: string, content: unknown[]): Promise<{ out?: any; fail?: Response }> {
  let r: Response;
  try { r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "authorization": "Bearer " + key, "anthropic-version": "2026-10-21", "content-type": "application/json" },
    body: JSON.stringify({
      model: Deno.env.get("READER_MODEL") || "claude-haiku-5-5",
      max_tokens: 8000,   // the model thinks first (on by default); stamped VINs can take a few thousand tokens
      messages: [{ role: "user", content }],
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
  const m = text.match(/\{[\s\S]*\}/);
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

const PROFILE_PROMPT = `You build an engine profile for a car telemetry app from what is known about one car. The facts below come from photos of the car and its VIN plate, and from a public VIN database (the US NHTSA decoder, which can be incomplete or wrong for cars sold outside the US: trust the photos and the VIN's own meaning over it when they disagree).
Work out the exact engine and gearbox this car most likely has, using your knowledge of the maker's models for that market, year and engine code. The engine number usually starts with the exact engine variant (e.g. "EJ201" in "EJ201GWTAE" is the SOHC version, not the EJ204 or EJ205): use that full variant, not just the family code. A transmission code identifies manual or automatic. Then reply with one JSON object and nothing else, with these keys:
"name": e.g. "Audi A4 · 1.8T BFB", "short": e.g. "Audi A4 1.8T",
"engine": plain description, e.g. "1.8 L turbo petrol, 4 cylinders", "engine_code": string or null,
"fuel": "petrol" or "diesel", "displacement_l": number, "cylinders": number, "aspiration": "turbo", "supercharged" or "natural",
"power_kw": number, "power_rpm": number, "torque_nm": number, "torque_rpm_low": number, "torque_rpm_high": number (the flat top of the torque curve; the same as low if it peaks at one speed),
"redline_rpm": number, "idle_rpm": number,
"transmission": e.g. "5-speed automatic (Multitronic CVT)", "gears": number of fixed forward gears, or null for a CVT,
"coolant_hot_c": the coolant temperature just above the normal operating band, worth a caution (usually 103 to 110 for modern petrol engines; not the thermostat opening temperature), "coolant_too_hot_c": the temperature that means overheating,
"confidence": "high", "medium" or "low", how sure you are this is the right engine,
"alternatives": other engines this car could have, one short phrase, or null,
"basis": one sentence on what you based this on.
Use null for anything you cannot estimate sensibly.`;

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return json({ error: "Use POST." }, 405);
  const key = Deno.env.get("ANTHROPIC_API_KEY");
  if (!key) return json({ error: "The reader isn't set up on the server yet (no API key)." }, 503);

  let body: { image?: string; media_type?: string; mode?: string; car?: Record<string, unknown> };
  try { body = await req.json(); } catch { return json({ error: "Send JSON: { image: <base64 JPEG> }." }, 400); }

  if ((body as any).mode === "profile") {
    const car = (body as any).car || {};
    const vin = typeof car.vin === "string" && /^[A-HJ-NPR-Z0-9]{17}$/.test(car.vin) ? car.vin : null;
    const db = vin ? await vpic(vin) : {};
    const facts = JSON.stringify({ from_photos: car, vin_database: db }, null, 1).slice(0, 6000);
    const a = await askClaude(key, [{ type: "text", text: PROFILE_PROMPT + "\n\nFacts:\n" + facts }]);
    if (a.fail) return a.fail;
    const j = jsonFrom(a.out); if (j.fail) return j.fail;
    return json({ ...j.res, vin_database: db, model_used: a.out.model });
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
