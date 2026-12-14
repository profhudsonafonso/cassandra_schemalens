#!/bin/bash
# Atividade externa antes de uma janela de medição (máquina compartilhada D). Saída JSON numa linha; exit 1 se houver atividade.
# Exclui processos dos nossos contêineres sl_scales_tsdb_rf3_* (o UID 999 do Cassandra aparece no host como "dnsmasq").
ids=$(sg docker -c 'docker ps -q --no-trunc --filter label=campaign=sl_scales_tsdb_rf3' | tr '\n' '|' | sed 's/|$//')
sg docker -c 'docker stats --no-stream --format "{{.Name}} {{.CPUPerc}}"' > /tmp/.fa_$$ 2>/dev/null
cont=$(grep -v sl_scales_tsdb_rf3 /tmp/.fa_$$ | awk '{gsub("%","",$2); if ($2+0 > 1.0) printf "%s(%s%%) ", $1, $2}'); rm -f /tmp/.fa_$$
procs=""
while read -r pid user pcpu comm; do
  [ "$user" = hudson ] || [ "$user" = root ] && continue
  awk -v c="$pcpu" 'BEGIN{exit !(c+0>5.0)}' || continue
  [ -n "$ids" ] && grep -Eq "$ids" /proc/$pid/cgroup 2>/dev/null && continue
  procs="$procs$user:$comm($pcpu%) "
done < <(ps -eo pid,user:20,pcpu,comm --no-headers)
users=$(who | awk '$1!="hudson"{print $1}' | sort -u | tr '\n' ' ')
load=$(cut -d' ' -f1 /proc/loadavg)
active=0; [ -n "$cont$procs" ] && active=1
printf '{"utc":"%s","active":%s,"foreign_containers_cpu_gt1pct":"%s","foreign_procs_cpu_gt5pct":"%s","foreign_sessions":"%s","load1":%s}\n' "$(date -u +%FT%TZ)" $active "$cont" "$procs" "$users" "$load"
exit $active
