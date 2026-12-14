"""Integration (live 3-node RF3 cluster): D6 restored state == direct load state; D7 drop; paginated audit; D5 seed load.

For every variant used in TPCX-DL-1.1 (8 deployments; 1.0 tested one-table TS0, TS0+TS3, TS1+TS3, baseline) at S0:
  1. seed load into keyspace A with the D5 batched outbox (frozen writes) -> flush -> frozen verify() -> snapshot (hash);
  2. direct seed load into keyspace B (frozen persist_all + frozen DurableOutbox: the ORIGINAL protocol) -> flush;
  3. fresh keyspace C created with the frozen DDL and restored from A's snapshot (nodetool import --copy-data);
  4. C's SSTable content hash == A's snapshot hash on every node; paginated full-content audit of B and C (row count +
     multiset digest vs the frozen generator) identical; outbox content of A == outbox of B (events + acks);
  5. D7: DROP of A, B, C (+ their automatic dropped-* snapshots); no data directory left.
"""
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import env_setup as ES  # noqa: E402

OUT = ES.STEPDIR / 'tests_out' / time.strftime('d6_%Y%m%dT%H%M%S')


def outbox_rows(p):
    db = sqlite3.connect(p)
    r = (sorted(db.execute('SELECT event_id,payload FROM events')), sorted(db.execute('SELECT event_id,table_name FROM applied')))
    db.close(); return r


def test_d6_restore_identity_all_kinds():
    OUT.mkdir(parents=True)
    KE, C4, E, CP, M = ES.setup(OUT / 'adapter_logs')
    import dl_core as D, seedstate as SS
    from methodology.tpcx_iot.stage9.experiment import CassandraClient, DurableOutbox, events, persist_all, verify
    comp, reads, writes, ddl = M.designs()
    W = dict(CP.WORKLOAD); W['stations'] = ES.STATIONS['S0']
    nodes = KE.NAMES; tag = 'it' + time.strftime('%H%M%S')
    report = {}
    for label in ('h_6745757bf865', 'h_aba788b8e7b7', 'h_977291c72920', 'h_6276d5b68197', 'h_b4bea9150d2e', 'h_a9983e2318a9', 'h_3f1449e05468', 'b_tpcx_logical_raw'):
        h = comp[label]; short = label.replace('b_tpcx_logical_raw', 'base').replace('h_', 'h')
        ksA, ksB, ksC = (f'tpcxdl_{tag}_{x}_{short}' for x in ('a', 'b', 'c'))
        seed = events(stations=W['stations'], sensors=W['sensors'], steps=W['seed_steps'], tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
        client = CassandraClient(['127.0.0.1'], 9042)
        try:
            M.create_keyspace(client, ksA, h, ddl)
            obA = D.BatchedOutbox(OUT / f'{short}_A.sqlite'); D.persist_all_batched(client, h, seed, writes, obA); obA.close()
            if label != 'b_tpcx_logical_raw':
                verify(client, h, reads, seed, W['sensors'], W['stations'], strict_count=True)
            M.create_keyspace(client, ksB, h, ddl)
            obB = DurableOutbox(OUT / f'{short}_B.sqlite'); persist_all(client, h, seed, writes, obB); obB.close()
            E.flush(None, [ksA, ksB])
            assert E.flush_gate(None, [ksA])['passed'] and E.flush_gate(None, [ksB])['passed']
            snap = SS.snapshot(nodes, ksA, 'seed')
            M.create_keyspace(client, ksC, h, ddl)
            rest = SS.restore(nodes, ksA, 'seed', ksC, h['tables'])
            assert all(rest[n]['sha256'] == snap[n]['sha256'] and rest[n]['files'] == snap[n]['files'] > 0 for n in nodes), (snap, rest)
            assert E.flush_gate(None, [ksC])['passed']
            audits = {}
            for ks in (ksB, ksC):
                client.session.set_keyspace(ks)
                audits[ks] = D.audit_paginated(client, h, stations=W['stations'], sensors=W['sensors'], total_steps=W['seed_steps'],
                                               tick_ms=W['tick_ms'], pad_bytes=W['pad_bytes'])
            assert {t: x['multiset_digest'] for t, x in audits[ksB]['tables'].items()} == {t: x['multiset_digest'] for t, x in audits[ksC]['tables'].items()}
            assert outbox_rows(OUT / f'{short}_A.sqlite') == outbox_rows(OUT / f'{short}_B.sqlite')
            drops = {ks: SS.drop_run_keyspace(client.session, nodes, ks, own_tags=('seed',)) for ks in (ksA, ksB, ksC)}
            assert all(v['remaining_files'] == 0 for d in drops.values() for v in d.values()), drops
            report[label] = {'snapshot': snap, 'restored': rest, 'audit_direct': audits[ksB], 'audit_restored': audits[ksC], 'drops': drops}
        finally:
            client.close()
    (OUT / 'D6_IDENTITY_REPORT.json').write_text(json.dumps(report, indent=1, default=str))


if __name__ == '__main__':
    test_d6_restore_identity_all_kinds(); print('PASS')
