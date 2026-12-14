#!/bin/bash
for n in 1 2 3; do N=sl_scales_tsdb_rf3_n$n; D=env/node_config_D_post/$N; mkdir -p $D
 for f in $(ls /home/hudson/schemalens/capsule/schemalens_env_capsule/node_config/$N/etc_cassandra); do docker exec $N cat /etc/cassandra/$f > $D/$f; done
 extra=$(comm -13 <(ls /home/hudson/schemalens/capsule/schemalens_env_capsule/node_config/$N/etc_cassandra | sort) <(docker exec $N ls /etc/cassandra | sort) | tr '\n' ' ')
 diff -r /home/hudson/schemalens/capsule/schemalens_env_capsule/node_config/$N/etc_cassandra $D && echo "$N CONFIG_DIFF_EMPTY (files in node not in capsule: ${extra:-none})"
done
