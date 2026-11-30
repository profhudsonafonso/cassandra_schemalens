package cn.edu.tsinghua.iot.benchmark.tools;

import cn.edu.tsinghua.iot.benchmark.client.operation.Operation;
import cn.edu.tsinghua.iot.benchmark.schema.MetaDataSchema;
import cn.edu.tsinghua.iot.benchmark.workload.GenerateQueryWorkLoad;
import cn.edu.tsinghua.iot.benchmark.workload.query.impl.Query;
import com.alibaba.fastjson.JSON;
import com.alibaba.fastjson.JSONObject;
import com.alibaba.fastjson.serializer.SerializerFeature;
import java.nio.charset.StandardCharsets;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;

/**
 * SCALES_BENCHMARKS Step 2 — round-robin variant of SchemaLensQueryCapture (campaign B bridge).
 *
 * The original bridge iterates "for op: for i < SAMPLES_PER_CLASS". GenerateQueryWorkLoad keeps SHARED
 * Random streams (queryDeviceRandom / querySensorRandom seeded with QUERY_SEED + clientId), so asking the
 * original bridge for N > 1 samples would shift the stream and change the frozen instances.
 * This variant iterates "for round: for op", i.e. round 0 performs EXACTLY the same sequence of generator calls
 * as the frozen capture (SAMPLES_PER_CLASS = 1) and must reproduce it byte-for-byte; rounds 1.. add new
 * parameter objects for the SAME 12 operations. Same generator, same configuration, same serialization.
 * INGESTION, VERIFICATION_QUERY and DEVICE_QUERY stay excluded (not part of the frozen SchemaLens workload).
 * No database is contacted.
 */
public final class SchemaLensQueryCaptureRounds {
  private SchemaLensQueryCaptureRounds() {}

  private static Query make(GenerateQueryWorkLoad generator, Operation op) throws Exception {
    switch (op) {
      case PRECISE_QUERY: return generator.getPreciseQuery();
      case RANGE_QUERY: return generator.getRangeQuery();
      case VALUE_RANGE_QUERY: return generator.getValueRangeQuery();
      case AGG_RANGE_QUERY: return generator.getAggRangeQuery();
      case AGG_VALUE_QUERY: return generator.getAggValueQuery();
      case AGG_RANGE_VALUE_QUERY: return generator.getAggRangeValueQuery();
      case GROUP_BY_QUERY: return generator.getGroupByQuery();
      case LATEST_POINT_QUERY: return generator.getLatestPointQuery();
      case RANGE_QUERY_ORDER_BY_TIME_DESC: return generator.getRangeQuery();
      case VALUE_RANGE_QUERY_ORDER_BY_TIME_DESC: return generator.getValueRangeQuery();
      case GROUP_BY_QUERY_ORDER_BY_TIME_DESC: return generator.getGroupByQuery();
      case SET_OP_QUERY: return generator.getSetOpQuery();
      default: throw new IllegalArgumentException("Uncapturable query operation: " + op);
    }
  }

  public static void main(String[] args) throws Exception {
    if (args.length != 2) throw new IllegalArgumentException("Usage: SchemaLensQueryCaptureRounds OUTPUT.jsonl ROUNDS");
    final int rounds = Integer.parseInt(args[1]);
    if (rounds < 1 || rounds > 10000) throw new IllegalArgumentException("Invalid round count");
    MetaDataSchema.getInstance();
    GenerateQueryWorkLoad generator = new GenerateQueryWorkLoad(0);
    List<String> events = new ArrayList<>();
    for (int round = 0; round < rounds; round++) {
      for (Operation op : Operation.values()) {
        if (op == Operation.INGESTION || op == Operation.VERIFICATION_QUERY || op == Operation.DEVICE_QUERY) continue;
        Query query = make(generator, op);
        JSONObject event = new JSONObject(true);
        event.put("origin", "iot_benchmark_generate_query_workload");
        event.put("operation", op.name());
        event.put("sample_index", round);
        event.put("client_id", 0);
        JSONObject fullQuery = JSON.parseObject(
            JSON.toJSONString(query, SerializerFeature.DisableCircularReferenceDetect));
        event.put("query", fullQuery);
        events.add(JSON.toJSONString(event));
      }
    }
    Path target = Path.of(args[0]);
    if (target.getParent() != null) Files.createDirectories(target.getParent());
    Files.write(target, events, StandardCharsets.UTF_8);
    System.out.println("Exported " + events.size() + " native query objects (" + rounds + " rounds) to " + target);
  }
}
