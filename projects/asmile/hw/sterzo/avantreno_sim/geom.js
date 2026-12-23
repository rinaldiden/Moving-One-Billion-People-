// geom.js — stessa cinematica di geom.py (x avanti, y sinistra, z su, mm). Ruota SINISTRA; destra = specchio a sterzo opposto.
const G3 = (() => {
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
  const norm = a => mul(a, 1 / Math.hypot(a[0], a[1], a[2]));
  const rad = d => d * Math.PI / 180, deg = r => r * 180 / Math.PI;
  const rot = (v, u, a) => {
    const c = Math.cos(a), s = Math.sin(a);
    return add(add(mul(v, c), mul(cross(u, v), s)), mul(u, dot(u, v) * (1 - c)));
  };
  const giu = a => { let d = [0, 0, -1]; d = sub(d, mul(a, dot(a, d))); return norm(d); };

  function ruota(p) {
    const { R, tau, sigma, e, s, gamma0 = 0, T } = p;
    const u = norm([-Math.tan(rad(tau)), -Math.tan(rad(sigma)), 1]);
    let ny = [0, 1, 0]; ny = norm(sub(ny, mul(u, dot(u, ny))));
    const nx = cross(ny, u);
    const g0 = rad(gamma0);
    const a0 = [0, Math.cos(g0), -Math.sin(g0)];
    const C = add(mul(nx, e), mul(ny, s));
    const P0 = add(C, mul(giu(a0), R));
    const sh = [0, T / 2 - P0[1], -P0[2]];
    const A = sh, C0 = add(C, sh);

    function stato(dDeg) {
      const d = rad(dDeg);
      const Cd = add(A, rot(sub(C0, A), u, d));
      const a = rot(a0, u, d);
      const P = add(Cd, mul(giu(a), R));
      const lam = (P[2] - A[2]) / u[2];
      const Gp = add(A, mul(u, lam));
      const f = norm(cross(a, [0, 0, 1]));
      const lat = [-f[1], f[0], 0];
      const r = sub(P, Gp);
      return {
        dh: -P[2], camber: -deg(Math.asin(Math.max(-1, Math.min(1, a[2])))),
        trail: -dot(r, f), scrub: dot(r, lat), px: P[0] - A[0],
        brakeArm: dot(cross(r, mul(f, -1)), u), C: Cd, P, G: Gp, a, f, A, u
      };
    }
    return { p, u, A, stato };
  }

  function ackermann(dm, L, Tk) {
    if (Math.abs(dm) < 1e-6) return [0, 0];
    const sg = Math.sign(dm), Rm = L / Math.tan(rad(Math.abs(dm)));
    return [sg * deg(Math.atan(L / (Rm - Tk / 2))), sg * deg(Math.atan(L / (Rm + Tk / 2)))];
  }

  // sterzo a sinistra (+): ruota sx interna, dx esterna (specchio della sx a -d_out)
  function curva(w, dm, L) {
    const [di, dout] = ackermann(dm, L, w.p.T);
    const inn = w.stato(di), out = w.stato(-dout);
    const T = w.p.T;
    return {
      dIn: di, dOut: dout, inn, out,
      leanIn: deg(Math.atan((out.dh - inn.dh) / T)),
      dhMean: (inn.dh + out.dh) / 2,
      pitch: deg(Math.atan(((inn.dh + out.dh) / 2) / L))
    };
  }

  return { ruota, curva, ackermann, rot, add, sub, mul, cross, dot, norm, rad, deg };
})();
if (typeof module !== "undefined") module.exports = G3;
