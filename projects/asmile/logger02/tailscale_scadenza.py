"""Disattiva la scadenza della chiave del nodo Tailscale di un logger (pannello, profilo Playwright). Uso: ... loggerNN"""
import asyncio, os, re, sys
from playwright.async_api import async_playwright
async def main(nome):
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(os.path.expanduser('~/.claude_pw_profile'), headless=True, channel='chrome')
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()
        try:
            await pg.goto('https://console.tailscale.com/admin/machines', wait_until='networkidle', timeout=60000)
            await pg.wait_for_timeout(3000)
            if 'login' in pg.url: sys.exit('STOP: sessione Tailscale scaduta')
            riga = pg.locator('tr', has_text=nome).first
            if not await riga.count(): sys.exit('STOP: nodo %s non trovato nel pannello' % nome)
            print('riga:', (await riga.inner_text())[:160].replace('\n', ' | '))
            await riga.locator('button').last.click(); await pg.wait_for_timeout(1200)
            voce = pg.get_by_role('menuitem', name=re.compile('Disable key expiry', re.I))
            if not await voce.count():
                print('voce «Disable key expiry» assente (già disattivata?)'); return
            await voce.first.click(); await pg.wait_for_timeout(2500)
            print('scadenza disattivata per', nome)
        finally:
            await ctx.close()
asyncio.run(main(sys.argv[1]))
