"""
Crea la chiave auth Tailscale MONOUSO di un logger nuovo e la mette nel Portachiavi (claude-tailscale-<nome>).
Daniele 11/12/2026: «crea tailscale - per ogni logger nuovo che flashiamo lo farai».

Pannello console.tailscale.com con il profilo Playwright ~/.claude_pw_profile (login GitHub rinaldiden: rete
«rinaldiden.github»). Se la sessione è scaduta lo script si ferma e lo dice: serve il login di Daniele una volta.
La chiave NON viene mai stampata né scritta su file: va solo nel Portachiavi.

Uso:  ~/.asmile_depth_venv/bin/python logger02/crea_chiave_tailscale.py logger04
Poi:  bash logger02/chiave_tailscale.sh logger04      (la scrive nella NVS della A)
"""
import asyncio, os, re, subprocess, sys
from playwright.async_api import async_playwright

RETE = 'rinaldiden.github'


async def crea(nome):
    async with async_playwright() as p:
        ctx = await p.chromium.launch_persistent_context(os.path.expanduser('~/.claude_pw_profile'), headless=True, channel='chrome')
        pg = ctx.pages[0] if ctx.pages else await ctx.new_page()
        try:
            await pg.goto('https://console.tailscale.com/admin/settings/keys', wait_until='networkidle', timeout=60000)
            await pg.wait_for_timeout(2500)
            if 'login' in pg.url:
                sys.exit('STOP: sessione Tailscale scaduta nel profilo Playwright: serve il login di Daniele (GitHub rinaldiden)')
            corpo = await pg.inner_text('body')
            if RETE not in corpo:
                sys.exit('STOP: il pannello non è sulla rete %s (account sbagliato?)' % RETE)
            await pg.get_by_role('button', name='Generate auth key').first.click(timeout=15000)
            await pg.wait_for_timeout(1500)
            dlg = pg.get_by_role('dialog')
            await dlg.locator('input[type=text], input:not([type])').first.fill(nome)
            num = dlg.locator('input[type=number]')
            if await num.count():
                await num.first.fill('1')
            # Reusable, Ephemeral e Tags devono restare SPENTI (chiave monouso, nodo permanente, nessun tag)
            for chk in await dlg.locator('input[type=checkbox], [role=switch]').all():
                on = await chk.get_attribute('aria-checked') == 'true' or await chk.is_checked()
                if on:
                    sys.exit('STOP: un interruttore del modulo è acceso (Reusable/Ephemeral/Tags): non genero la chiave')
            await dlg.get_by_role('button', name='Generate key').click()
            await pg.wait_for_timeout(2500)
            testo = await pg.inner_text('body')
            vals = [await i.input_value() for i in await pg.locator('input').all()]
            cand = [v for v in vals + re.findall(r'tskey-auth-[A-Za-z0-9\-]+', testo) if v.startswith('tskey-auth-')]
            if not cand:
                sys.exit('STOP: chiave non trovata nella pagina dopo «Generate key»')
            k = cand[0]
            subprocess.run(['security', 'add-generic-password', '-U', '-s', 'claude-tailscale-' + nome, '-a', nome, '-w', k],
                           check=True)
            print('chiave monouso creata per %s e messa nel Portachiavi (claude-tailscale-%s), %d caratteri' % (nome, nome, len(k)))
        finally:
            await ctx.close()


if __name__ == '__main__':
    n = sys.argv[1] if len(sys.argv) > 1 else ''
    if not re.match(r'^logger[0-9]{2,3}$', n):
        sys.exit('uso: crea_chiave_tailscale.py loggerNN')
    asyncio.run(crea(n))
