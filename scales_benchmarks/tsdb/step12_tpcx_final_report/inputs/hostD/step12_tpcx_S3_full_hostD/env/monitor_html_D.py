"""Machine-D entry point for the frozen harness/tpcx_dl/monitor_html.py (file NOT modified; freeze verify passes).
Only adaptation: the harness disk gate queries shutil.disk_usage('/var/lib/docker'); with snap Docker on D that path
does not exist, the Docker root is /var/snap/docker/common/var-lib-docker (same filesystem /dev/nvme0n1p2). The query is
redirected there; free-space value is identical to the filesystem's. Everything else (args, affinity, outputs) unchanged."""
import runpy
import shutil
import sys
from pathlib import Path

HARNESS = Path(__file__).resolve().parents[1] / 'harness' / 'tpcx_dl' / 'monitor_html.py'
DOCKER_ROOT = '/var/snap/docker/common/var-lib-docker'
_orig = shutil.disk_usage
shutil.disk_usage = lambda p: _orig(DOCKER_ROOT if str(p) == '/var/lib/docker' else p)
sys.argv = [str(HARNESS)] + sys.argv[1:]
runpy.run_path(str(HARNESS), run_name='__main__')
