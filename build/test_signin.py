import asyncio, json, time
from playwright.async_api import async_playwright
async def main():
    async with async_playwright() as p:
        b = await p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
        ctx = await b.new_context(viewport={'width': 1200, 'height': 800}); pg = await ctx.new_page(); errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        await pg.route('**/*supabase.co/**', lambda r: r.fulfill(status=204, body=''))
        sess = {'access_token': 'x.y.z', 'refresh_token': 'r', 'token_type': 'bearer', 'expires_in': 3600, 'expires_at': int(time.time()) + 3600, 'user': {'id': 'u1', 'email': 'andreas@example.com', 'aud': 'authenticated'}}
        await pg.add_init_script("localStorage.setItem('sb-lkfyvoevgffydbrvyokd-auth-token', %s)" % json.dumps(json.dumps(sess)))
        await pg.goto('file:///home/claude/obd-phone-test/signin.html?next=index.html'); await pg.wait_for_timeout(1500)
        print('url', pg.url.split('/')[-1]); print('who visible:', await pg.is_visible('#who'), '| form visible:', await pg.is_visible('#f'), '|', await pg.inner_text('#who'))
        await pg.screenshot(path='/home/claude/work/signin_who.png')
        await pg.add_init_script("")  # keep
        await pg.click('#whoOut'); await pg.wait_for_timeout(800)
        keys = await pg.evaluate("Object.keys(localStorage)")
        print('after sign out: who', await pg.is_visible('#who'), 'form', await pg.is_visible('#f'), 'msg', await pg.inner_text('#msg'), 'keys', keys)
        print('errors', errs); await b.close()
asyncio.run(main())
