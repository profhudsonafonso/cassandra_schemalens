CREATE KEYSPACE v1tsbs_e12b3a_h_c323ce593137 WITH replication = {'class': 'NetworkTopologyStrategy', 'dc1': '3'}  AND durable_writes = true;

CREATE TABLE v1tsbs_e12b3a_h_c323ce593137.ts0_cpu_metric_raw (
    hostname text,
    metric_name text,
    timestamp_ns bigint,
    value double,
    PRIMARY KEY ((hostname, metric_name), timestamp_ns)
) WITH CLUSTERING ORDER BY (timestamp_ns DESC)
    AND additional_write_policy = '99p'
    AND bloom_filter_fp_chance = 0.01
    AND caching = {'keys': 'ALL', 'rows_per_partition': 'NONE'}
    AND cdc = false
    AND comment = ''
    AND compaction = {'class': 'org.apache.cassandra.db.compaction.SizeTieredCompactionStrategy', 'max_threshold': '32', 'min_threshold': '4'}
    AND compression = {'chunk_length_in_kb': '16', 'class': 'org.apache.cassandra.io.compress.LZ4Compressor'}
    AND memtable = 'default'
    AND crc_check_chance = 1.0
    AND default_time_to_live = 0
    AND extensions = {}
    AND gc_grace_seconds = 864000
    AND max_index_interval = 2048
    AND memtable_flush_period_in_ms = 0
    AND min_index_interval = 128
    AND read_repair = 'BLOCKING'
    AND speculative_retry = '99p';

CREATE TABLE v1tsbs_e12b3a_h_c323ce593137.ts2_cpu_wide_1d (
    hostname text,
    bucket_day date,
    timestamp_ns bigint,
    usage_guest double,
    usage_guest_nice double,
    usage_idle double,
    usage_iowait double,
    usage_irq double,
    usage_nice double,
    usage_softirq double,
    usage_steal double,
    usage_system double,
    usage_user double,
    PRIMARY KEY ((hostname, bucket_day), timestamp_ns)
) WITH CLUSTERING ORDER BY (timestamp_ns ASC)
    AND additional_write_policy = '99p'
    AND bloom_filter_fp_chance = 0.01
    AND caching = {'keys': 'ALL', 'rows_per_partition': 'NONE'}
    AND cdc = false
    AND comment = ''
    AND compaction = {'class': 'org.apache.cassandra.db.compaction.SizeTieredCompactionStrategy', 'max_threshold': '32', 'min_threshold': '4'}
    AND compression = {'chunk_length_in_kb': '16', 'class': 'org.apache.cassandra.io.compress.LZ4Compressor'}
    AND memtable = 'default'
    AND crc_check_chance = 1.0
    AND default_time_to_live = 0
    AND extensions = {}
    AND gc_grace_seconds = 864000
    AND max_index_interval = 2048
    AND memtable_flush_period_in_ms = 0
    AND min_index_interval = 128
    AND read_repair = 'BLOCKING'
    AND speculative_retry = '99p';

CREATE TABLE v1tsbs_e12b3a_h_c323ce593137.ts5_cpu_max_by_host_hour (
    hostname text,
    metric_name text,
    bucket_day date,
    hour_ns bigint,
    max_value double,
    PRIMARY KEY ((hostname, metric_name, bucket_day), hour_ns)
) WITH CLUSTERING ORDER BY (hour_ns ASC)
    AND additional_write_policy = '99p'
    AND bloom_filter_fp_chance = 0.01
    AND caching = {'keys': 'ALL', 'rows_per_partition': 'NONE'}
    AND cdc = false
    AND comment = ''
    AND compaction = {'class': 'org.apache.cassandra.db.compaction.SizeTieredCompactionStrategy', 'max_threshold': '32', 'min_threshold': '4'}
    AND compression = {'chunk_length_in_kb': '16', 'class': 'org.apache.cassandra.io.compress.LZ4Compressor'}
    AND memtable = 'default'
    AND crc_check_chance = 1.0
    AND default_time_to_live = 0
    AND extensions = {}
    AND gc_grace_seconds = 864000
    AND max_index_interval = 2048
    AND memtable_flush_period_in_ms = 0
    AND min_index_interval = 128
    AND read_repair = 'BLOCKING'
    AND speculative_retry = '99p';

CREATE TABLE v1tsbs_e12b3a_h_c323ce593137.ts5_cpu_sum_count_by_host_hour (
    hostname text,
    metric_name text,
    bucket_day date,
    hour_ns bigint,
    sample_count bigint,
    value_sum double,
    PRIMARY KEY ((hostname, metric_name, bucket_day), hour_ns)
) WITH CLUSTERING ORDER BY (hour_ns ASC)
    AND additional_write_policy = '99p'
    AND bloom_filter_fp_chance = 0.01
    AND caching = {'keys': 'ALL', 'rows_per_partition': 'NONE'}
    AND cdc = false
    AND comment = ''
    AND compaction = {'class': 'org.apache.cassandra.db.compaction.SizeTieredCompactionStrategy', 'max_threshold': '32', 'min_threshold': '4'}
    AND compression = {'chunk_length_in_kb': '16', 'class': 'org.apache.cassandra.io.compress.LZ4Compressor'}
    AND memtable = 'default'
    AND crc_check_chance = 1.0
    AND default_time_to_live = 0
    AND extensions = {}
    AND gc_grace_seconds = 864000
    AND max_index_interval = 2048
    AND memtable_flush_period_in_ms = 0
    AND min_index_interval = 128
    AND read_repair = 'BLOCKING'
    AND speculative_retry = '99p';
