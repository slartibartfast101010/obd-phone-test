import asyncio, json
from playwright.async_api import async_playwright
from test_analysis import SPEC
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(); await ctx.set_offline(True); pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/*supabase.co/**', lambda r: r.abort())
        await pg.goto('file:///home/claude/obd-phone-test/index.html'); await pg.wait_for_timeout(1500)
        out = await pg.evaluate('''async (spec) => {
          const sent = [], upd = [];
          // a fake adapter: oil answers, the gearbox answers as a CAN multi-frame reply only at 7E1, the third one says NO DATA
          let hdr = '7DF';
          S.elm = { isCan: true, protocol: 'ISO 15765-4 (CAN 11/500)', send: async (c) => { sent.push(c);
            if (c.startsWith('ATSH')) { hdr = c.slice(4); return ['OK']; }
            if (c === '221310') return ['62 13 10 B4'];
            if (c === '221940') return hdr === '7E1' ? ['008', '0: 62 19 40 04 7E 00', '1: 00 AA AA AA AA AA AA'] : ['NO DATA'];
            return ['NO DATA']; } };
          REC.extra = { carId: 'c1' };
          SRV_CARS = [{ id: 'c1', name: 'T', details: { engine: spec } }];
          SB.from = () => { const q = { select() { return q; }, eq() { return q; }, single() { return Promise.resolve({ data: { details: { engine: spec, other: 1 } }, error: null }); },
            update(u) { upd.push(u); return { eq: () => Promise.resolve({ error: null }) }; } }; return q; };
          await testMaker('c1');
          return { sent, maker: S.maker.map(m => m.key), tested: upd.length ? upd[0].details.maker_tested : null, kept: upd.length ? Object.keys(upd[0].details) : null, values: { oil: S.values.mk_oil_temp, gb: S.values.mk_gearbox_temp } };
        }''', SPEC)
        print(json.dumps(out, indent=1)); print('errors', errs)
        await b.close()
asyncio.run(main())
