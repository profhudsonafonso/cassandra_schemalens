#!/usr/bin/env bash
# B2 chain: TPCx S0 and S1 under TPCX-DL-1.0 (pre-freeze calibration runs). Stops at the first failure.
set -e
cd /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/harness/tpcx_dl
for sc in S0 S1; do
  taskset -c 8-11 /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/../../../.venv/bin/python -B run_tpcx_dl.py --scale $sc --mode correctness --out /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/runs/${sc}_correctness > /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/logs/${sc}_correctness.log 2>&1
  taskset -c 8-11 /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/../../../.venv/bin/python -B run_tpcx_dl.py --scale $sc --mode campaign --reps 5 --out /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/runs/${sc}_campaign > /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/logs/${sc}_campaign.log 2>&1
done
echo CHAIN_B2_DONE > /home/hudson_sudo/Documents/schemalens/schemalens_cassandra/cassandra_schemalens/scales_benchmarks/tsdb/step10_tpcx_S2_hostB/logs/chain_B2.done
