// Twofarms Telemetry · read-car-photo
// Reads a VIN plate or a car photo with an AI vision model and returns the VIN and number plate.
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
"suggested_name": a short name for the car from what you can see, make + model + year if known (e.g. "Audi A4 Cabriolet 2008"), else null,
"notes": one short sentence on anything uncertain, else null.
Never guess characters you cannot read: use null or lower the confidence instead.`;

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: CORS });
  if (req.method !== "POST") return json({ error: "Use POST." }, 405);
  const key = Deno.env.get("ANTHROPIC_API_KEY");
  if (!key) return json({ error: "The reader isn't set up on the server yet (no API key)." }, 503);

  let body: { image?: string; media_type?: string };
  try { body = await req.json(); } catch { return json({ error: "Send JSON: { image: <base64 JPEG> }." }, 400); }
  const image = (body.image || "").replace(/^data:[^,]+,/, "");
  const mediaType = ["image/jpeg", "image/png", "image/webp"].includes(body.media_type || "") ? body.media_type! : "image/jpeg";
  if (!image || image.length > 7_000_000) return json({ error: "Send one photo of up to about 5 MB." }, 400);

  let r: Response;
  try { r = await fetch("https://api.anthropic.com/v1/messages", {
    method: "POST",
    headers: { "authorization": "Bearer " + key, "anthropic-version": "2026-10-21", "content-type": "application/json" },
    body: JSON.stringify({
      model: Deno.env.get("READER_MODEL") || "claude-haiku-5-5",
      max_tokens: 8000,   // the model thinks first (on by default); stamped VINs can take a few thousand tokens
      messages: [{ role: "user", content: [
        { type: "image", source: { type: "base64", media_type: mediaType, data: image } },
        { type: "text", text: PROMPT },
      ] }],
    }),
  }); } catch (e) { console.log("READER-FAIL", "Could not reach Anthropic:", String(e)); return json({ error: "Could not reach the AI service.", detail: String(e) }, 502); }
  if (!r.ok) {
    const detail = (await r.text()).slice(0, 500);
    console.log("READER-FAIL", "Anthropic API refused: " + r.status + " " + detail);   // shows in the function logs (never includes the key)
    return json({ error: "The AI reader refused the request (" + r.status + ").", detail }, 502);
  }
  const out = await r.json();
  const text = (out.content || []).filter((c: { type: string }) => c.type === "text").map((c: { text: string }) => c.text).join("");
  const m = text.match(/\{[\s\S]*\}/);
  if (!m) { console.log("READER-FAIL", "No JSON in answer:", out.stop_reason, JSON.stringify(out).slice(0, 800)); return json({ error: "The AI reader gave no usable answer (no JSON).", detail: JSON.stringify(out).slice(0, 300) }, 502); }
  let res: Record<string, unknown>;
  try { res = JSON.parse(m[0]); } catch (e) { console.log("READER-FAIL", "Bad JSON in answer:", String(e), text.slice(0, 800)); return json({ error: "The AI reader gave no usable answer (bad JSON).", detail: text.slice(0, 300) }, 502); }
  // tidy and validate
  const vin = typeof res.vin === "string" ? res.vin.toUpperCase().replace(/[^A-Z0-9]/g, "") : null;
  res.vin = vin && /^[A-HJ-NPR-Z0-9]{17}$/.test(vin) ? vin : null;
  const rego = typeof res.registration === "string" ? res.registration.toUpperCase().replace(/[^A-Z0-9]/g, "") : null;
  res.registration = rego && rego.length >= 2 && rego.length <= 9 ? rego : null;
  res.model_used = out.model;
  return json(res);
});
