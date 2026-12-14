"""Build ENV_FINGERPRINT_C.json with the same fields as capsule ENV_FINGERPRINT_A.json and ENV_PARITY_REPORT.md."""
import json, subprocess, hashlib, glob, os, sys, datetime, platform
CAP = '/home/hudson/Documents/schemalens/capsule/schemalens_env_capsule'
REPO = '/home/hudson/Documents/schemalens/cassandra_schemalens'
OUT = os.path.dirname(os.path.abspath(__file__)) + '/..'
A = json.load(open(f'{CAP}/ENV_FINGERPRINT_A.json'))
def sh(c): return subprocess.run(c, shell=True, executable="/bin/bash", capture_output=True, text=True).stdout.strip()
def d(c): return sh(c)  # script runs under `sg docker`
def sha(p): return hashlib.sha256(open(p,'rb').read()).hexdigest()
from collections import Counter
info = json.loads(d("docker info --format '{{json .}}'"))
C = {"machine_id": "C", "created_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec='seconds'),
 "cassandra_release_version": d("docker exec sl_scales_tsdb_rf3_n1 nodetool version").split(':')[-1].strip(),
 "docker": {"cgroup_driver": info["CgroupDriver"], "cgroup_version": info["CgroupVersion"],
   "client_version": d("docker version --format {{.Client.Version}}"), "docker_root_dir": info["DockerRootDir"],
   "installation": "apt (docker-ce)", "kernel": info["KernelVersion"], "mem_total": info["MemTotal"], "ncpu": info["NCPU"],
   "server_version": info["ServerVersion"], "storage_driver": info["Driver"]},
 "host": {"cgroup_fs": sh("stat -fc %T /sys/fs/cgroup"), "cpu_driver": sh("cat /sys/devices/system/cpu/cpu0/cpufreq/scaling_driver"),
   "cpu_governor": dict(Counter(sh("cat /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor").split())),
   "cpu_model": sh("lscpu | sed -n 's/^Model name: *//p'"), "docker_root_mount": sh("findmnt -no SOURCE,FSTYPE,OPTIONS -T /var/lib/docker"),
   "epp": dict(Counter(sh("cat /sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference").split())),
   "logical_cpus": os.cpu_count(),
   "nvme": [{"dev": "nvme0", "firmware_rev": sh("cat /sys/class/nvme/nvme0/firmware_rev"), "model": sh("cat /sys/class/nvme/nvme0/model")}],
   "os": {"PRETTY_NAME": sh(". /etc/os-release; echo $PRETTY_NAME"), "VERSION_ID": sh(". /etc/os-release; echo $VERSION_ID")},
   "sysctl": {k: sh(f"sysctl -n {k}") for k in A["host"]["sysctl"]},
   "thp": {"defrag": sh("cat /sys/kernel/mm/transparent_hugepage/defrag"), "enabled": sh("cat /sys/kernel/mm/transparent_hugepage/enabled")},
   "uname_a": sh("uname -a"), "lscpu_e_topology_identical_to_A": sh(f"diff <(lscpu -e | awk '{{print $1,$2,$3,$4,$5,$7,$8}}') <(awk '{{print $1,$2,$3,$4,$5,$7,$8}}' {CAP}/host/lscpu_e.txt) >/dev/null && echo yes || echo no") },
 "image": {"ref": A["image"]["ref"], "archive_sha256": sha(f"{CAP}/image/{A['image']['archive']}"),
   "image_id": d("docker image inspect -f {{.Id}} " + A["image"]["ref"]),
   "repo_digest": A["image"]["repo_digest"], "how": "docker load from capsule; RepoDigest re-attached by `docker pull` BY DIGEST (immutable), resolved to the same image_id"},
 "network": {}, "nodes": {}, "node_java": d("docker exec sl_scales_tsdb_rf3_n1 java -version 2>&1").splitlines()[0],
 "python": {"cassandra_driver": sh(f"{REPO}/.venv/bin/python -c 'import cassandra;print(cassandra.__version__)'"),
   "pip_freeze_sha256": hashlib.sha256(sh(f"{REPO}/.venv/bin/pip freeze").encode()+b"\n").hexdigest(),
   "requirements_lock_sha256": sha(f"{REPO}/requirements-lock.txt"), "version": sh(f"{REPO}/.venv/bin/python --version")},
 "host_java": sh("java -version 2>&1 | head -1"),
 "repo_branch": sh(f"git -C {REPO} rev-parse --abbrev-ref HEAD"), "repo_head": sh(f"git -C {REPO} rev-parse HEAD"),
}
net = json.loads(d("docker network inspect sl_scales_tsdb_rf3_net"))[0]
C["network"] = {"driver": net["Driver"], "gateway": net["IPAM"]["Config"][0]["Gateway"], "name": net["Name"], "subnet": net["IPAM"]["Config"][0]["Subnet"]}
for n in A["nodes"]:
    i = json.loads(d(f"docker inspect {n}"))[0]; hc = i["HostConfig"]
    cid = i["Id"]; f = sh(f"find /sys/fs/cgroup -path '*{cid}*' -name memory.swap.max | head -1")
    cfg = {}
    for fn in A["nodes"][n]["config_sha256"]:
        cfg[fn] = hashlib.sha256(subprocess.run(f"docker exec {n} cat /etc/cassandra/{fn}", shell=True, capture_output=True).stdout).hexdigest()
    C["nodes"][n] = {"config_sha256": cfg, "cpuset": hc["CpusetCpus"],
      "env": sorted(e for e in i["Config"]["Env"] if e.split("=")[0] in {x.split("=")[0] for x in A["nodes"][n]["env"]}),
      "image": i["Config"]["Image"], "image_id": i["Image"], "ip": i["NetworkSettings"]["Networks"]["sl_scales_tsdb_rf3_net"]["IPAddress"],
      "labels": i["Config"]["Labels"] and {k:v for k,v in i["Config"]["Labels"].items() if k=="campaign"}, "memory": hc["Memory"], "memory_swap": hc["MemorySwap"],
      "restart_policy": hc["RestartPolicy"]["Name"], "volume": [m["Name"] for m in i["Mounts"] if m["Type"]=="volume"],
      "cgroup_memory_swap_max": sh(f"cat {f}"), "cgroup_memory_swap_current": sh(f"cat {os.path.dirname(f)}/memory.swap.current")}
json.dump(C, open(f"{OUT}/ENV_FINGERPRINT_C.json", "w"), indent=1, sort_keys=True)

# ---- parity
rows = []; crit_fail = []
def cmp(item, a, c, critical, note=""):
    ok = a == c; rows.append((item, a, c, "OK" if ok else ("DIFERENTE" + (" (CRÍTICO)" if critical else "")), "sim" if critical else "não", note))
    if critical and not ok: crit_fail.append(item)
cmp("Image ID (digest)", A["image"]["image_id"], C["image"]["image_id"], True)
cmp("Arquivo da imagem (sha256)", A["image"]["archive_sha256"], C["image"]["archive_sha256"], True)
cmp("Cassandra", A["cassandra_release_version"], C["cassandra_release_version"], True)
cmp("Modelo da CPU", A["host"]["cpu_model"], C["host"]["cpu_model"], True)
cmp("Topologia lscpu -e (CPU/core/socket/node/cache/max/min MHz)", "idêntica", "idêntica" if C["host"]["lscpu_e_topology_identical_to_A"]=="yes" else "diferente", True)
for n in A["nodes"]:
    a, c = A["nodes"][n], C["nodes"][n]
    cmp(f"{n} cpuset", a["cpuset"], c["cpuset"], True)
    cmp(f"{n} memory", a["memory"], c["memory"], True)
    cmp(f"{n} memory_swap", a["memory_swap"], c["memory_swap"], True)
    cmp(f"{n} cgroup memory.swap.max", "0", c["cgroup_memory_swap_max"], True)
    cmp(f"{n} env (heap, snitch, DC, rack, seeds)", a["env"], c["env"], False)
    cmp(f"{n} IP", a["ip"], c["ip"], False)
    cmp(f"{n} configs (10 arquivos, sha256)", a["config_sha256"], c["config_sha256"], False, "diff byte a byte")
cmp("Rede (subnet/gateway)", (A["network"]["subnet"], A["network"]["gateway"]), (C["network"]["subnet"], C["network"]["gateway"]), False)
cmp("Java dos nós", A["node_java"], C["node_java"], False)
for k in A["host"]["sysctl"]: cmp(f"sysctl {k}", A["host"]["sysctl"][k], C["host"]["sysctl"][k], False)
cmp("THP enabled", A["host"]["thp"]["enabled"], C["host"]["thp"]["enabled"], False)
cmp("THP defrag", A["host"]["thp"]["defrag"], C["host"]["thp"]["defrag"], False)
cmp("Governador", A["host"]["cpu_governor"], C["host"]["cpu_governor"], False)
cmp("EPP", A["host"]["epp"], C["host"]["epp"], False, "C ajustado de performance para balance_performance (revertido no fim)")
cmp("SSD", A["host"]["nvme"], C["host"]["nvme"], False)
cmp("Montagem do root Docker", A["host"]["docker_root_mount"], C["host"]["docker_root_mount"], False)
cmp("Kernel", A["host"]["uname_a"].split()[2], C["host"]["uname_a"].split()[2], False)
cmp("Sistema", A["host"]["os"]["PRETTY_NAME"], C["host"]["os"]["PRETTY_NAME"], False)
cmp("Docker server", A["docker"]["server_version"], C["docker"]["server_version"], False, "mesma série 29.x; A snap, C apt")
cmp("Docker storage/cgroup", (A["docker"]["storage_driver"], A["docker"]["cgroup_driver"], A["docker"]["cgroup_version"]), (C["docker"]["storage_driver"], C["docker"]["cgroup_driver"], C["docker"]["cgroup_version"]), False)
cmp("Memória total do host", A["docker"]["mem_total"], C["docker"]["mem_total"], False)
cmp("Python", A["python"]["version"], C["python"]["version"], False)
cmp("cassandra-driver", A["python"]["cassandra_driver"], C["python"]["cassandra_driver"], False)
cmp("pip freeze (sha256)", A["python"]["pip_freeze_sha256"], C["python"]["pip_freeze_sha256"], False)
cmp("requirements-lock (sha256)", A["python"]["requirements_lock_sha256"], C["python"]["requirements_lock_sha256"], False)
cmp("Java do host", A["generators"]["host_java"], C["host_java"], False, "gerador TSBS roda em golang:1.22.5 (contêiner); Java do host não é usado")
cmp("Repositório HEAD", A["repo_head"], C["repo_head"], True)
fmt = lambda v: str(v).replace("|", "\\|")[:90]
L = ["# ENV_PARITY_REPORT — máquina C vs máquina A", "", f"Gerado em {C['created_utc']} por `env/make_fingerprint_C.py`; fontes: `ENV_FINGERPRINT_A.json` (cápsula) e `ENV_FINGERPRINT_C.json`.", "",
     f"**Resultado:** {'nenhuma diferença crítica (P1 não acionada)' if not crit_fail else 'DIFERENÇA CRÍTICA → P1: ' + ', '.join(crit_fail)}.", "",
     "| Item | A | C | Situação | Crítico (P1) | Nota |", "|---|---|---|---|---|---|"]
L += [f"| {r[0]} | {fmt(r[1])} | {fmt(r[2])} | {r[3]} | {r[4]} | {r[5]} |" for r in rows]
L += ["", "Notas:", "- Os nós de C também contêm arquivos de exemplo de /etc/cassandra que A não capturou (README.txt, *.sample, triggers/ etc.); vêm da mesma imagem (mesmo Image ID).",
      "- Os campos `cassandra.yaml` diferem entre nós apenas em listen/broadcast address (IP de cada nó), exatamente como em A; a comparação é nó a nó com o nó homônimo de A.",
      "- Cliente de benchmark nas CPUs 8–11 e monitor nas CPUs 22–23 (taskset), como em A."]
open(f"{OUT}/ENV_PARITY_REPORT.md", "w").write("\n".join(L) + "\n")
print("CRITICAL_FAIL", crit_fail); print(sum(r[3]=="OK" for r in rows), "OK of", len(rows))
for r in rows:
    if r[3] != "OK": print(r)
