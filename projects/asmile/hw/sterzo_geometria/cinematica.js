// cinematica.js — stessa matematica di cinematica.py (controllata da test_js_py.sh). Valori di default = VALORI DI PROVA.
(function (root) {
  'use strict';
  const D2R = Math.PI / 180, R2D = 180 / Math.PI, G = 9.81;
  const OGGI = { R: 266, rt: 30, tau: -12, sigma: 0, e: -61.6, s: 68.1, gamma0: 0, toe0: 0, T: 926.2, L_ass: 1150,
                 xc: 800, h: 730, m: 115, ack: 1, tp: 15, v: 4 };
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
  const norm = a => mul(a, 1 / Math.hypot(a[0], a[1], a[2]));
  function rot(v, u, a) {
    const c = Math.cos(a), s = Math.sin(a), k = dot(u, v) * (1 - c);
    return add(add(mul(v, c), mul(cross(u, v), s)), mul(u, k));
  }
  function giu(a) { const d = [0, 0, -1]; return norm(sub(d, mul(a, dot(a, d)))); }

  function ruota(p) {
    const t = p.tau * D2R, sg = p.sigma * D2R;
    const u = norm([-Math.tan(t), -Math.tan(sg), 1]);
    let ny = [0, 1, 0]; ny = norm(sub(ny, mul(u, dot(u, ny))));
    const nx = cross(ny, u);
    const g0 = p.gamma0 * D2R, a0 = [0, Math.cos(g0), -Math.sin(g0)];
    const contatto = (C, a) => { const Cc = add(C, mul(giu(a), p.R - p.rt)); return add(Cc, [0, 0, -p.rt]); };
    const C = add(mul(nx, p.e), mul(ny, p.s));
    const P0 = contatto(C, a0);
    const shift = [0, p.T / 2 - P0[1], -P0[2]];
    const A = shift, C0 = add(C, shift);
    return {
      stato(dd) {
        const d = dd * D2R;
        const Cx = add(A, rot(sub(C0, A), u, d));
        const a = rot(a0, u, d);
        const Pc = contatto(Cx, a);
        const lam = (Pc[2] - A[2]) / u[2];
        const Gt = add(A, mul(u, lam));
        const f = norm(cross(a, [0, 0, 1]));
        const lat = [-f[1], f[0], 0];
        const r = sub(Pc, Gt);
        const trail = -dot(r, f), scrub = dot(r, lat);
        const camber = -Math.asin(Math.max(-1, Math.min(1, a[2]))) * R2D;
        const yaw = Math.atan2(f[1], f[0]) * R2D;
        const brake_arm = dot(cross(r, mul(f, -1)), u);
        const rp = sub(r, mul(f, p.tp));
        const Mlat = dot(cross(rp, lat), u);
        return { dh: -Pc[2], camber, yaw, trail, scrub, px: Pc[0] - A[0], py: Pc[1], brake_arm, Mlat, Pc, G: Gt, Cc: Cx, a, u, A };  // Cc,a,u,A: solo per il disegno 3D (vista3d)
      }
    };
  }
  function passo(p) { return p.L_ass + ruota(p).stato(0).px; }
  function ackermann(dm, p) {
    if (dm <= 0) return [0, 0];
    const k = p.T / passo(p), cot = x => 1 / Math.tan(x * D2R);
    const f = di => cot(2 * dm - di) - cot(di) - k;
    let a = dm, b = Math.min(89, 2 * dm), fa = f(a);
    for (let i = 0; i < 80; i++) { const mid = 0.5 * (a + b), fm = f(mid); if ((fa > 0) === (fm > 0)) { a = mid; fa = fm; } else b = mid; }
    const di = 0.5 * (a + b), dout = 2 * dm - di;
    return [dm + p.ack * (di - dm), dm + p.ack * (dout - dm)];
  }
  function pilota(p, dm) {
    const sg = dm >= 0 ? 1 : -1, [di, dout] = ackermann(Math.abs(dm), p), w = ruota(p), toe = p.toe0;
    let eL, eR;
    if (sg > 0) { eL = di - toe; eR = -(dout + toe); } else { eL = -dout - toe; eR = di - toe; }
    const sL = w.stato(eL), sR0 = w.stato(eR), sR = Object.assign({}, sR0, { yaw: -sR0.yaw });
    const roll = Math.atan((sR.dh - sL.dh) / p.T), L0 = passo(p);
    const pitch = Math.atan(((sL.dh + sR.dh) / 2) / L0), xs = p.xc / L0;
    const zcg = xs * (sL.dh + sR.dh) / 2 + p.h * Math.cos(roll) * Math.cos(pitch);
    return { d_m: dm, di, do: dout, eL, eR, L: sL, R: sR, rollio: roll * R2D, beccheggio: pitch * R2D,
             alzata_media: (sL.dh + sR.dh) / 2, V: p.m * G * zcg / 1000, passo: L0, xs };
  }
  const cambTerra = st => [st.L.camber + st.rollio, st.R.camber - st.rollio];
  function coppiaStatica(p, dm, dd = 0.25) {
    return -(pilota(p, dm + dd).V - pilota(p, dm - dd).V) / (2 * dd * D2R);
  }
  function coppiaDinamica(p, dm) {
    if (dm === 0) return 0;
    const sg = dm > 0 ? 1 : -1, st = pilota(p, Math.abs(dm));
    const ay = p.v * p.v * Math.tan(Math.abs(dm) * D2R) / st.passo * 1000;
    const Fy = 0.5 * st.xs * p.m * ay;
    return sg * Fy * (st.L.Mlat + st.R.Mlat) / 1000;
  }
  const coppiaTotale = (p, dm) => coppiaStatica(p, dm) + coppiaDinamica(p, dm);
  function rigidezze(p, dd = 1) {
    const k = f => -(f(p, dd) - f(p, -dd)) / (2 * dd * D2R);
    return { stat: k(coppiaStatica), din: k(coppiaDinamica), tot: k(coppiaTotale) };
  }
  const ayG = (p, d) => p.v * p.v * Math.tan(Math.abs(d) * D2R) / passo(p) * 1000 / G;
  const ayRibalta = p => (p.T / 2) / p.h;
  function angoloFisicoMax(p, dmax = 30) {
    const lim = 0.9 * ayRibalta(p); let d = 0;
    while (d < dmax && ayG(p, d + 0.5) <= lim) d += 0.5;
    return d;
  }
  function ritornaAlCentro(p, dmax = 30, step = 2) {
    dmax = Math.min(dmax, Math.max(angoloFisicoMax(p, dmax), step));
    for (let d = step; d <= dmax + 1e-9; d += step) if (coppiaTotale(p, d) >= 0) return false;
    return true;
  }
  function impuntata(p, g = 0.3) {
    const L0 = passo(p), b = L0 - p.xc;
    return { b, limite_g: b / p.h, carico_post_frac: (b - g * p.h) / L0, passo: L0 };
  }
  function sintesi(p, d = 30) {
    const s0 = ruota(p).stato(0), st = pilota(p, d), k = rigidezze(p), imp = impuntata(p), [cL, cR] = cambTerra(st);
    return { trail0: s0.trail, scrub0: s0.scrub, brake_arm0: s0.brake_arm, px0: s0.px, rollio_dentro: st.rollio,
             beccheggio: st.beccheggio, alzata: st.alzata_media, camber_int: st.L.camber, camber_est: st.R.camber,
             camber_int_terra: cL, camber_est_terra: cR, yaw_int: st.L.yaw, yaw_est: st.R.yaw, K_stat: k.stat,
             K_din: k.din, K_tot: k.tot, ritorna: ritornaAlCentro(p), limite_frenata_g: imp.limite_g, b: imp.b,
             passo: imp.passo, trail_int: st.L.trail, trail_est: st.R.trail };
  }
  const API = { OGGI, ruota, passo, ackermann, pilota, cambTerra, coppiaStatica, coppiaDinamica, coppiaTotale,
                rigidezze, ritornaAlCentro, impuntata, sintesi, ayG, ayRibalta, angoloFisicoMax };
  if (typeof module !== 'undefined' && module.exports) module.exports = API; else root.CIN = API;
})(typeof window !== 'undefined' ? window : this);
