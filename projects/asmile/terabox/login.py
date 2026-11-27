#!/usr/bin/env python3
"""Primo accesso a TeraBox nel profilo Chrome degli agenti (~/.claude_pw_profile, lo stesso di Hugging Face/Tailscale).
Lo fa Daniele una volta: si apre Chrome sulla pagina di login, entri, e quando la sessione c'e' si chiude da solo.
Uso: ~/.asmile_depth_venv/bin/python projects/asmile/terabox/login.py
"""
import os, time
from playwright.sync_api import sync_playwright

with sync_playwright() as p:
    ctx = p.chromium.launch_persistent_context(os.path.expanduser("~/.claude_pw_profile"), channel="chrome",
                                               headless=False, viewport=None,
                                               args=["--disable-blink-features=AutomationControlled"])
    pg = ctx.new_page()
    pg.goto("https://www.terabox.com/main?category=all")   # porta da sola al login se non sei dentro
    print("Entra in TeraBox nella finestra di Chrome (aspetto fino a 10 minuti)...")
    for _ in range(600):
        if any(c["name"] == "ndus" for c in ctx.cookies("https://www.terabox.com")):
            print("Sessione TeraBox salvata nel profilo: fatto.")
            break
        time.sleep(1)
    else:
        print("Nessun accesso in 10 minuti: rilancia quando vuoi.")
    ctx.close()
