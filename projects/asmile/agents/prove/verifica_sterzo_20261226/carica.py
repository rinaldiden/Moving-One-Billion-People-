import json,numpy as np,csv
R="/Users/danielerinaldi/progetti/Moving-One-Billion-People-/projects/asmile/asmile-loggers.noindex/asmile-001/"
GIRI={"22/12":(R+"_asmile_bordo/sterzo_20261222_160045.jsonl",None),
      "24/12":(R+"_asmile_bordo/sterzo_20261224_172623.jsonl",None),
      "26/12":(R+"_log_20261226_154249/sterzo_20261226_154251.jsonl",R+"_log_20261226_154249/sensors_20261226_150337.csv")}
def sterzo(p): return [json.loads(l) for l in open(p) if l.startswith('{')]
def hub(p):
    H=list(csv.DictReader(open(p)))
    return {k:np.array([float(r[k]) if r[k] else np.nan for r in H]) for k in ('t_ms','enc_steer_raw','vesc_rpm','vesc_i_motor','vesc_t_ms','steer_out_a','steer_out_t_ms','enc_wheel_cum')}
