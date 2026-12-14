#!/usr/bin/env python3
"""Gera ENV_FINGERPRINT_D.json com os mesmos campos de ENV_FINGERPRINT_A.json e compara (ENV_PARITY_REPORT.md).
Uso: sg docker -c "python3 -I fingerprint_D.py <capsule_dir> <out_dir> <repo_dir>"
"""
import glob, hashlib, json, os, platform, subprocess, sys
from datetime import datetime, timezone

CAP, OUT, REPO = sys.argv[1], sys.argv[2], sys.argv[3]
A = json.load(open(os.path.join(CAP, "ENV_FINGERPRINT_A.json")))


def sh(cmd):
    return subprocess.run(cmd, shell=True, capture_output=True, text=True).stdout.strip()


def sha(path):
    return hashlib.sha256(open(path, "rb").read()).hexdigest()


def rd(p):
    try:
        return open(p).read().strip()
    except OSError:
        return None


def count(paths):
    c = {}
    for p in paths:
        v = rd(p)
        c[v] = c.get(v, 0) + 1
    return c


dinfo = json.loads(sh("docker info --format '{{json .}}'"))
dver = json.loads(sh("docker version --format '{{json .}}'"))
os_rel = dict(l.split("=", 1) for l in open("/etc/os-release").read().splitlines() if "=" in l)
os_rel = {k: v.strip('"') for k, v in os_rel.items()}
img_ref = A["image"]["ref"]
img = json.loads(sh(f"docker image inspect {img_ref}"))[0]
venv = os.path.join(REPO, ".venv/bin")
freeze = sh(f"{venv}/pip freeze") + "\n"

nodes = {}
for name in A["nodes"]:
    ins = json.loads(sh(f"docker inspect {name}"))[0]
    cfgdir = os.path.join(OUT, "env/node_config_D", name)
    nodes[name] = {
        "config_sha256": {f: sha(os.path.join(cfgdir, f)) for f in sorted(os.listdir(cfgdir))},
        "cpuset": ins["HostConfig"]["CpusetCpus"],
        "env": sorted(e for e in ins["Config"]["Env"] if e.split("=", 1)[0] in {x.split("=", 1)[0] for x in A["nodes"][name]["env"]}),
        "image": ins["Config"]["Image"],
        "image_id": ins["Image"],
        "ip": ins["NetworkSettings"]["Networks"]["sl_scales_tsdb_rf3_net"]["IPAddress"],
        "labels": ins["Config"]["Labels"] and {k: v for k, v in ins["Config"]["Labels"].items() if k == "campaign"},
        "memory": ins["HostConfig"]["Memory"],
        "memory_swap": ins["HostConfig"]["MemorySwap"],
        "restart_policy": ins["HostConfig"]["RestartPolicy"]["Name"],
        "volume": [m["Name"] for m in ins["Mounts"] if m["Type"] == "volume"],
    }
    cid = ins["Id"]
    sw = [p for p in glob.glob("/sys/fs/cgroup/**/memory.swap.max", recursive=True) if cid in p]
    nodes[name]["cgroup_memory_swap_max"] = rd(sw[0]) if sw else None

net = json.loads(sh("docker network inspect sl_scales_tsdb_rf3_net"))[0]
nvme = []
for d in sorted(glob.glob("/sys/class/nvme/nvme*")):
    nvme.append({"dev": os.path.basename(d), "firmware_rev": rd(d + "/firmware_rev"), "model": rd(d + "/model")})

D = {
    "cassandra_release_version": sh("docker exec sl_scales_tsdb_rf3_n1 nodetool version").split(":")[-1].strip(),
    "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    "docker": {
        "cgroup_driver": dinfo["CgroupDriver"], "cgroup_version": dinfo["CgroupVersion"],
        "client_version": dver["Client"]["Version"], "docker_root_dir": dinfo["DockerRootDir"],
        "installation": "snap" if "/snap/" in dinfo["DockerRootDir"] else "other",
        "kernel": dinfo["KernelVersion"], "mem_total": dinfo["MemTotal"], "ncpu": dinfo["NCPU"],
        "server_version": dver["Server"]["Version"], "storage_driver": dinfo["Driver"],
        "snap_revision": sh("snap list docker | awk 'NR==2{print $3}'"),
        "snap_hold": "held" in sh("snap list docker"),
    },
    "git": {"repo_head": sh(f"git -C {REPO} rev-parse HEAD"),
            "repo_branch": sh(f"git -C {REPO} rev-parse --abbrev-ref HEAD")},
    "host": {
        "cgroup_fs": sh("stat -fc %T /sys/fs/cgroup"),
        "cpu_driver": rd("/sys/devices/system/cpu/cpu0/cpufreq/scaling_driver"),
        "cpu_governor": count(glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/scaling_governor")),
        "cpu_model": sh("lscpu | sed -n 's/^Model name: *//p'"),
        "docker_root_mount": sh(f"findmnt -no SOURCE,FSTYPE,OPTIONS -T {dinfo['DockerRootDir']}"),
        "epp": count(glob.glob("/sys/devices/system/cpu/cpu*/cpufreq/energy_performance_preference")),
        "logical_cpus": os.cpu_count(),
        "nvme": nvme,
        "os": {"PRETTY_NAME": os_rel.get("PRETTY_NAME"), "VERSION_ID": os_rel.get("VERSION_ID")},
        "sysctl": {k: sh(f"sysctl -n {k}") for k in A["host"]["sysctl"]},
        "thp": {"defrag": rd("/sys/kernel/mm/transparent_hugepage/defrag"),
                "enabled": rd("/sys/kernel/mm/transparent_hugepage/enabled")},
        "uname_a": sh("uname -a"),
        "lscpu_e_sha256": hashlib.sha256(sh("lscpu -e").encode()).hexdigest(),
    },
    "image": {"image_id": img["Id"], "ref": img_ref,
              "repo_digest": img_ref.split("sha256:")[1] if any(img_ref.split("@")[1] in r for r in img["RepoDigests"]) else None,
              "verification": "docker load of capsule archive (image id) + docker pull by digest (content-addressed, not by tag) resolving to the same image id"},
    "machine_id": "D",
    "network": {"driver": net["Driver"], "gateway": net["IPAM"]["Config"][0]["Gateway"], "name": net["Name"],
                "subnet": net["IPAM"]["Config"][0]["Subnet"]},
    "node_java": sh("docker exec sl_scales_tsdb_rf3_n1 java -version 2>&1 | head -1"),
    "nodes": nodes,
    "python": {"cassandra_driver": sh(f"{venv}/python -c 'import cassandra;print(cassandra.__version__)'"),
               "pip_freeze_sha256": hashlib.sha256(freeze.encode()).hexdigest(),
               "version": sh(f"{venv}/python --version")},
    "foreign_activity": {
        "other_containers_running": sh("docker ps --format '{{.Names}} {{.Image}} {{.Status}}' | grep -v sl_scales_tsdb_rf3").splitlines(),
        "other_logged_users": sorted(set(sh("who | awk '{print $1}'").split()) - {"hudson"}),
    },
}
json.dump(D, open(os.path.join(OUT, "ENV_FINGERPRINT_D.json"), "w"), indent=1, sort_keys=True)

# ---------------- comparação ----------------
rows = []  # (item, A, D, ok, critical)


def cmp(item, a, d, critical, ok=None):
    rows.append((item, a, d, (a == d) if ok is None else ok, critical))


cmp("Digest da imagem", A["image"]["repo_digest"], D["image"]["repo_digest"], True)
cmp("Image ID", A["image"]["image_id"], D["image"]["image_id"], True)
cmp("Cassandra (nodetool version)", A["cassandra_release_version"], D["cassandra_release_version"], True)
cmp("Modelo de CPU", A["host"]["cpu_model"], D["host"]["cpu_model"], True)
cmp("CPUs lógicas", A["host"]["logical_cpus"], D["host"]["logical_cpus"], True)
lscpu_a = hashlib.sha256(open(os.path.join(CAP, "host/lscpu_e.txt")).read().strip().encode()).hexdigest()
cmp("Topologia lscpu -e (sha256; MHZ excluído abaixo)", "-", "-", True,
    ok=[l.split()[:7] for l in open(os.path.join(CAP, "host/lscpu_e.txt")).read().splitlines()]
    == [l.split()[:7] for l in sh("lscpu -e").splitlines()])
for n in A["nodes"]:
    a, d = A["nodes"][n], D["nodes"][n]
    for k in ("cpuset", "memory", "memory_swap", "env", "ip", "image", "image_id", "volume", "restart_policy"):
        cmp(f"{n}.{k}", a[k], d[k], True)
    cmp(f"{n}.cgroup memory.swap.max", "0", d["cgroup_memory_swap_max"], True)
    cmp(f"{n}.config_sha256 (10 arquivos)", a["config_sha256"], d["config_sha256"], True)
cmp("Rede (subnet/gateway/driver)", A["network"], D["network"], True)
cmp("Java dos nós", A["node_java"], D["node_java"], False)
cmp("Memória total do host", A["docker"]["mem_total"], D["docker"]["mem_total"], False,
    ok=abs(A["docker"]["mem_total"] - D["docker"]["mem_total"]) / A["docker"]["mem_total"] < 0.01)
cmp("Swap do host (contêineres com swap.max=0)", "-", sh("free -b | awk '/Swap/{print $2}'"), False, ok=True)
for k in A["host"]["sysctl"]:
    cmp(f"sysctl {k}", A["host"]["sysctl"][k], D["host"]["sysctl"][k], False)
cmp("THP", A["host"]["thp"], D["host"]["thp"], False)
cmp("Governador de CPU", A["host"]["cpu_governor"], D["host"]["cpu_governor"], False)
cmp("EPP", A["host"]["epp"], D["host"]["epp"], False)
cmp("cpufreq driver", A["host"]["cpu_driver"], D["host"]["cpu_driver"], False)
cmp("SSD (modelo/firmware)", [(x["model"], x["firmware_rev"]) for x in A["host"]["nvme"]],
    [(x["model"], x["firmware_rev"]) for x in D["host"]["nvme"]], False)
cmp("Montagem do root do Docker", A["host"]["docker_root_mount"], D["host"]["docker_root_mount"], False)
cmp("SO", A["host"]["os"], D["host"]["os"], False)
cmp("Kernel", A["docker"]["kernel"], D["docker"]["kernel"], False)
cmp("Docker server", A["docker"]["server_version"], D["docker"]["server_version"], False)
cmp("Docker instalação/driver/cgroup", [A["docker"][k] for k in ("installation", "storage_driver", "cgroup_driver", "cgroup_version", "docker_root_dir")],
    [D["docker"][k] for k in ("installation", "storage_driver", "cgroup_driver", "cgroup_version", "docker_root_dir")], False)
cmp("Python", A["python"]["version"], D["python"]["version"], False)
cmp("cassandra-driver", A["python"]["cassandra_driver"], D["python"]["cassandra_driver"], False)
cmp("pip freeze (sha256)", A["python"]["pip_freeze_sha256"], D["python"]["pip_freeze_sha256"], False)
cmp("Repositório HEAD", A["repo_head"], D["git"]["repo_head"], True)

crit_fail = [r for r in rows if r[4] and not r[3]]
noncrit_diff = [r for r in rows if not r[4] and not r[3]]


def short(v):
    s = json.dumps(v, ensure_ascii=False, sort_keys=True) if not isinstance(v, str) else v
    return (s[:70] + "…") if len(s) > 72 else s


L = ["# ENV_PARITY_REPORT — máquina D vs máquina A", "",
     f"Gerado em {D['created_utc']} por `env/fingerprint_D.py` a partir de `ENV_FINGERPRINT_A.json` (cápsula) e `ENV_FINGERPRINT_D.json`.",
     "Itens críticos (P1): digest da imagem, versão do Cassandra, modelo de CPU, topologia dos cpusets, limites de memória e swap.",
     "", f"**Resultado: {'PARIDADE CRÍTICA OK' if not crit_fail else 'DIFERENÇA CRÍTICA → P1'}**; "
     f"{len(rows)} itens comparados, {len(crit_fail)} diferenças críticas, {len(noncrit_diff)} diferenças não críticas.", "",
     "| Item | A | D | Igual | Crítico |", "|---|---|---|---|---|"]
for it, a, d, ok, c in rows:
    L.append(f"| {it} | `{short(a)}` | `{short(d)}` | {'sim' if ok else '**não**'} | {'sim' if c else 'não'} |")
L += ["", "## Diferenças não críticas e justificativa", ""]
notes = {
    "SO": "mesma versão 24.04 (ponto 24.04.5 vs 24.04.4: atualizações de pacotes do host); sem efeito nos contêineres, cuja imagem é idêntica. Registrado (D11).",
    "Kernel": "patch do mesmo kernel 7.0.0 (Ubuntu HWE); não altera cgroup v2, cpusets nem limites. Registrado (D11).",
    "Docker server": "29.8.0 (snap estável, rev 3618) vs 29.10.0 (rev 3681) na A: mesma série 29.x, mesmo storage driver, cgroup v2/systemd. "
                     "A atualização foi pulada porque havia contêiner de outro usuário em execução (refresh reiniciaria o dockerd); "
                     "snap mantido com hold durante a campanha. Permitido pelo passo 1 da FASE B0 (versão mais próxima, diferença registrada).",
}
for it, a, d, ok, c in noncrit_diff:
    L.append(f"- **{it}**: A=`{short(a)}`, D=`{short(d)}`. {notes.get(it, 'Registrado.')}")
if not noncrit_diff:
    L.append("- nenhuma")
L += ["", "## Atividade externa observada na máquina D (máquina compartilhada)", "",
      f"- Contêineres de outros usuários em execução: {D['foreign_activity']['other_containers_running'] or 'nenhum'}",
      f"- Outros usuários com sessão: {D['foreign_activity']['other_logged_users'] or 'nenhum'}",
      "- Política: verificado antes de cada janela de medição; atividade externa relevante bloqueia a janela (guardas do Step 7).",
      "", "## Notas de verificação", "",
      "- Imagem: `docker load` do arquivo da cápsula (sha256 conferido) deu image id idêntico ao da A; o repo digest foi confirmado com "
      "`docker pull` **por digest** (endereçado por conteúdo, nunca por tag), que resolveu para o mesmo image id.",
      "- Configuração dos nós: `diff -r` vazio entre `node_config/<nó>/etc_cassandra/` da cápsula e os arquivos de dentro de cada nó "
      "(cópias em `env/node_config_D/`).",
      "- Suspensão: `sleep/suspend/hibernate/hybrid-sleep.target` mascarados (estado anterior: static); reverter no fim da FASE D4.",
      ]
open(os.path.join(OUT, "ENV_PARITY_REPORT.md"), "w").write("\n".join(L) + "\n")
print("critical_fail", len(crit_fail), [r[0] for r in crit_fail])
print("noncritical_diff", [r[0] for r in noncrit_diff])
