// Decodes the gob stream written by the official tsbs_generate_queries (pinned commit) into JSON lines.
package main

import (
	"encoding/gob"
	"encoding/json"
	"fmt"
	"io"
	"os"

	"github.com/timescale/tsbs/pkg/query"
)

func main() {
	kind, path := os.Args[1], os.Args[2]
	f, err := os.Open(path)
	if err != nil {
		panic(err)
	}
	dec := gob.NewDecoder(f)
	for {
		var out map[string]interface{}
		if kind == "timescaledb" {
			q := &query.TimescaleDB{}
			if err := dec.Decode(q); err == io.EOF {
				return
			} else if err != nil {
				panic(err)
			}
			out = map[string]interface{}{"label": string(q.HumanLabel), "description": string(q.HumanDescription),
				"table": string(q.Hypertable), "sql": string(q.SqlQuery)}
		} else {
			q := &query.Cassandra{}
			if err := dec.Decode(q); err == io.EOF {
				return
			} else if err != nil {
				panic(err)
			}
			out = map[string]interface{}{"label": string(q.HumanLabel), "description": string(q.HumanDescription),
				"measurement": string(q.MeasurementName), "field": string(q.FieldName), "aggregation": string(q.AggregationType),
				"time_start": q.TimeStart.UTC().Format("2006-01-02T15:04:05.999999999Z"), "time_end": q.TimeEnd.UTC().Format("2006-01-02T15:04:05.999999999Z"),
				"group_by_ns": int64(q.GroupByDuration), "for_every_n": string(q.ForEveryN), "where": string(q.WhereClause),
				"order_by": string(q.OrderBy), "tag_sets": q.TagSets}
		}
		b, _ := json.Marshal(out)
		fmt.Println(string(b))
	}
}
