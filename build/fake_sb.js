// An in-memory stand-in for the Supabase client, enough for the apps' table calls in tests.
window.fakeSB = function (tables, invoke) {
  const T = tables;
  const q = tbl => {
    const st = { tbl, f: [], op: 'select', val: null, one: false };
    const rows = () => (T[tbl] || []).filter(r => st.f.every(fn => fn(r)));
    const run = () => {
      if (st.op === 'upsert') { const key = tbl === 'car_params' ? 'car_id' : 'id'; const list = Array.isArray(st.val) ? st.val : [st.val]; T[tbl] = T[tbl] || [];
        for (const v of list) { const i = T[tbl].findIndex(r => r[key] === v[key]); const nv = JSON.parse(JSON.stringify(v)); if (i >= 0) T[tbl][i] = nv; else T[tbl].push(nv);
          if (tbl === 'car_params') (T.car_params_history = T.car_params_history || []).push({ car_id: v.car_id, version: v.version, changed_by: v.updated_by }); }
        const out = list.map(v => JSON.parse(JSON.stringify(v))); return { data: st.one ? out[0] : out, error: null }; }
      if (st.op === 'update') { for (const r of rows()) Object.assign(r, JSON.parse(JSON.stringify(st.val))); return { data: null, error: null }; }
      if (st.op === 'insert') { const list = Array.isArray(st.val) ? st.val : [st.val]; T[tbl] = T[tbl] || []; const made = list.map(v => ({ id: 'id' + Math.random().toString(36).slice(2), ...JSON.parse(JSON.stringify(v)) })); T[tbl].push(...made); (T.__inserts = T.__inserts || []).push(tbl); const out = JSON.parse(JSON.stringify(made)); return { data: st.one ? out[0] : out, error: null }; }
      const r = JSON.parse(JSON.stringify(rows()));
      if (st.one) return { data: r[0] || null, error: st.strict && !r.length ? { message: 'no row' } : null };
      return { data: r, error: null };
    };
    const o = {
      select() { return o; }, order() { return o; }, limit() { return o; }, gte() { return o; },
      eq(k, v) { st.f.push(r => r[k] === v); return o; }, neq(k, v) { st.f.push(r => r[k] !== v); return o; },
      in(k, vs) { st.f.push(r => vs.includes(r[k])); return o; },
      is(k, v) { st.f.push(r => (r[k] ?? null) === v); return o; },
      not(k, op, v) { st.f.push(r => !((r[k] ?? null) === v)); return o; },
      single() { st.one = true; st.strict = true; return o; }, maybeSingle() { st.one = true; return o; },
      upsert(v) { st.op = 'upsert'; st.val = v; return o; }, update(v) { st.op = 'update'; st.val = v; return o; }, insert(v) { st.op = 'insert'; st.val = v; return o; },
      then(res, rej) { return Promise.resolve(run()).then(res, rej); },
    };
    return o;
  };
  SB.from = q;
  Object.defineProperty(SB, 'functions', { configurable: true, value: { invoke: invoke || (async () => ({ data: { skipped: 'test' }, error: null })) } });
  return T;
};
