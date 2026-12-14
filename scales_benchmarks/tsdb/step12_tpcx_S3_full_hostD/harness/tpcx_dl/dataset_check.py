"""B2: capsule TPCx datasets S0-S3 (SHA-256 vs TPCX_DATASETS_SHA256.json) and row-by-row equality with the frozen
in-memory generator used by the harness (stage9 events(), 630 steps = 130 seed + 500 bench, stations of the scale).
    python -B dataset_check.py CAPSULE_DATASETS_DIR OUT.json"""
import csv, gzip, hashlib, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import env_setup as ES  # noqa: E402
from methodology.tpcx_iot.stage9.experiment import events  # noqa: E402
d = Path(sys.argv[1]); man = json.loads((d / 'TPCX_DATASETS_SHA256.json').read_text()); res = {}
for s in ('S0', 'S1', 'S2', 'S3'):
    f = d / f'tpcx/{s}/dataset/tpcx_events.csv.gz'
    sha = hashlib.sha256(f.read_bytes()).hexdigest()
    rd = csv.DictReader(gzip.open(f, 'rt')); n = mism = 0
    gen = (e for step in range(630) for e in events(stations=ES.STATIONS[s], sensors=3, steps=1, first_step=step))
    for row, e in zip(rd, gen):
        n += 1
        ok = (row['driver_system_id'] == e['driver_system_id'] and row['sensor_name'] == e['sensor_name'] and int(row['event_ts']) == e['event_ts']
              and row['event_id'] == str(e['event_id']) and float(row['sensor_reading']) == e['sensor_reading'] and row['padding'] == e['padding'])
        mism += not ok
    res[s] = {'sha256': sha, 'sha256_matches_manifest': sha == man[f'tpcx/{s}/dataset/tpcx_events.csv.gz'], 'rows': n,
              'expected_rows': ES.STATIONS[s] * 3 * 630, 'rows_equal_frozen_generator': mism == 0 and n == ES.STATIONS[s] * 3 * 630}
    print(s, res[s])
Path(sys.argv[2]).write_text(json.dumps(res, indent=1)); sys.exit(0 if all(r['sha256_matches_manifest'] and r['rows_equal_frozen_generator'] for r in res.values()) else 2)
