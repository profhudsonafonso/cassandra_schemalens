"""Resource monitor for the gated TSBS S3 uniqueness replay: every 60 s logs memory, swap, worker RSS, disk free and progress.
Stops when the run process exits. Writes S3_MONITOR.csv (append-only)."""
import csv, os, shutil, subprocess, sys, time
from datetime import datetime, timezone
from pathlib import Path
HERE = Path(__file__).resolve().parent; pid = int(sys.argv[1]); out = HERE / 'S3_MONITOR.csv'; new = not out.exists()
with out.open('a', newline='') as f:
    w = csv.writer(f)
    if new:
        w.writerow(['utc', 'mem_available_gb', 'swap_used_gb', 'workers', 'worker_rss_sum_gb', 'worker_rss_max_gb', 'disk_free_gb', 'tmp_free_gb', 'jobs_done'])
    while os.path.exists(f'/proc/{pid}'):
        mi = dict(l.split(':') for l in open('/proc/meminfo')); kb = lambda k: int(mi[k].split()[0]) / 1e6
        ps = subprocess.run(['ps', '-C', 'python', '-o', 'rss=,args='], capture_output=True, text=True).stdout.splitlines()
        rss = [int(l.split()[0]) / 1e6 for l in ps if 'multiprocessing' in l or 'uniq8d' in l]
        w.writerow([datetime.now(timezone.utc).isoformat(timespec='seconds'), round(kb('MemAvailable'), 2), round(kb('SwapTotal') - kb('SwapFree'), 2), len(rss),
                    round(sum(rss), 2), round(max(rss or [0]), 2), round(shutil.disk_usage(HERE).free / 1e9, 1), round(shutil.disk_usage('/tmp').free / 1e9, 1),
                    len(list((HERE / 'jobs').glob('tsbs_S3_*.json')))]); f.flush()
        time.sleep(60)
