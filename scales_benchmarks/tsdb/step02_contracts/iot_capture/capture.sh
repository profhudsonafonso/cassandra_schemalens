#!/usr/bin/env bash
# IoT-Benchmark parameter enrichment (Step 2): official GenerateQueryWorkLoad, campaign-B configuration verbatim,
# round-robin bridge (round 0 == frozen capture). No database is contacted; nothing outside this folder is written
# except the temporary build directory (build/, ignored by git).
#   IOT_UPSTREAM=<checkout of thulab/iot-benchmark @ 62e0dc10 with core/target/classes>  ./capture.sh [ROUNDS]
set -euo pipefail
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROUNDS="${1:-200}"
UP="${IOT_UPSTREAM:-/home/hudson/Documents/schemalens_cassandra/schemalens_rev3_new_java_B_20261105_193618/java_work/upstream_iot_benchmark}"
CP_FILE="${IOT_CORE_CLASSPATH:-$UP/../build_cache/core_classpath.txt}"
[[ "$(git -C "$UP" rev-parse HEAD)" == 62e0dc100e56443978c8b4c66472b1d8a7ef0238 ]] || { echo "upstream checkout is not at 62e0dc10"; exit 2; }
CP="$UP/core/target/classes:$(cat "$CP_FILE")"
rm -rf "$HERE/build"; mkdir -p "$HERE/build"
javac -encoding UTF-8 -cp "$CP" -d "$HERE/build" "$HERE"/java_bridge/cn/edu/tsinghua/iot/benchmark/tools/SchemaLensQueryCaptureRounds.java
java -Dfile.encoding=UTF-8 -Dbenchmark-conf="$HERE/java_config" -Dlog4j.configuration="file://$HERE/java_config/log4j.properties" \
     -cp "$HERE/build:$CP" cn.edu.tsinghua.iot.benchmark.tools.SchemaLensQueryCaptureRounds "$HERE/native_queries_rounds.jsonl" "$ROUNDS" 2>&1 | tee "$HERE/capture.log"
python3 - "$HERE" "$UP" "$ROUNDS" <<'EOF'
import hashlib, json, subprocess, sys, pathlib
here, up, rounds = pathlib.Path(sys.argv[1]), sys.argv[2], int(sys.argv[3])
f = here / 'native_queries_rounds.jsonl'
json.dump({'upstream_commit': subprocess.run(['git', '-C', up, 'rev-parse', 'HEAD'], capture_output=True, text=True).stdout.strip(),
           'java': subprocess.run(['java', '-version'], capture_output=True, text=True).stderr.splitlines()[0],
           'bridge_sha256': hashlib.sha256((here / 'java_bridge/cn/edu/tsinghua/iot/benchmark/tools/SchemaLensQueryCaptureRounds.java').read_bytes()).hexdigest(),
           'config_sha256': hashlib.sha256((here / 'java_config/config.properties').read_bytes()).hexdigest(),
           'rounds': rounds, 'events': sum(1 for _ in f.open()), 'capture_sha256': hashlib.sha256(f.read_bytes()).hexdigest()},
          open(here / 'CAPTURE_MANIFEST.json', 'w'), indent=2)
print(open(here / 'CAPTURE_MANIFEST.json').read())
EOF
