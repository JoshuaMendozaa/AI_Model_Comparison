from influxdb_client import InfluxDBClient, Point
from influxdb_client.client.write_api import SYNCHRONOUS
import os
from datetime import datetime

INFLUXDB_URL = os.getenv("INFLUXDB_URL", "http://influxdb:8086")
INFLUXDB_TOKEN = os.getenv("INFLUXDB_TOKEN") or ""
INFLUXDB_ORG = os.getenv("INFLUXDB_ORG") or ""
INFLUXDB_BUCKET = os.getenv("INFLUXDB_BUCKET") or ""

def serialize_record(records: list[dict]) -> list[dict]:
    serialized = []
    for record in records:
        serialized_record = {}
        for key, value in record.items():
            if isinstance(value, datetime):
                serialized_record[key] = value.isoformat()
            else:
                serialized_record[key] = value
        serialized.append(serialized_record)
    return serialized


client = InfluxDBClient(
    url=INFLUXDB_URL,
    token=INFLUXDB_TOKEN,
    org=INFLUXDB_ORG   
)

write_api = client.write_api(write_options=SYNCHRONOUS)
query_api = client.query_api()

LOWER_IS_BETTER = {"provider_latency_ms"}  

def write_benchmark(model_name: str, metric: str, value: float, category: str, judge: str):
    "Write a single benchmark data point to InfluxDB"
    point = (
        Point("benchmark")  
        .tag("model_name", model_name)  
        .tag("metric", metric)  
        .tag("judge",judge)
        .tag("category", category)
        .field("value", float(value))  
    )
    write_api.write(bucket=INFLUXDB_BUCKET, org=INFLUXDB_ORG, record=point)

def query_benchmarks(model_name: str, metric: str, hours: int = 1):
    "Query recent benchmark scores for a model"
    query = f'''    
        from(bucket: "{INFLUXDB_BUCKET}")
            |> range(start: -{hours}h)
            |> filter(fn: (r) => r._measurement == "benchmark")
            |> filter(fn: (r) => r.model_name == "{model_name}")
            |> filter(fn: (r) => r.metric == "{metric}")
            |> sort(columns: ["_time"], desc: true)
    '''
    tables = query_api.query(query)
    results = []
    for table in tables:
        for record in table.records:
            results.append({
                "time": record.get_time(),
                "model_name": record["model_name"],
                "metric": record["metric"],
                "value": record.get_value()
            })
    return results

LEADERBOARD_WINDOW_DAYS = 30
MIN_BATTLES = 3   # fewer than this and the average is too thin to trust

def query_leaderboard(category: str, judge: str, metric: str = "accuracy") -> list[dict]:
    """Average of every battle per model, plus how many battles that average is based on."""
    query = f'''
        data = from(bucket: "{INFLUXDB_BUCKET}")
            |> range(start: -{LEADERBOARD_WINDOW_DAYS}d)
            |> filter(fn: (r) => r._measurement == "benchmark")
            |> filter(fn: (r) => r.category == "{category}")
            |> filter(fn: (r) => r.judge == "{judge}")
            |> filter(fn: (r) => r.metric == "{metric}")
            |> filter(fn: (r) => r._field == "value")
            |> group(columns: ["model_name"])

        data |> mean()  |> yield(name: "average")
        data |> count() |> yield(name: "battles")
    '''
    averages, counts = {}, {}
    for table in query_api.query(query):
        for record in table.records:
            if record["result"] == "average":
                averages[record["model_name"]] = record.get_value()
            else:
                counts[record["model_name"]] = record.get_value()
    return build_leaderboard(averages, counts, metric)

def build_leaderboard(averages: dict, counts: dict, metric: str) -> list[dict]:
    rows = [
        {
            "model_name": model,
            "metric": metric,
            "average": round(average, 1),
            "battles": counts.get(model, 0),
            "provisional": counts.get(model, 0) < MIN_BATTLES,
        }
        for model, average in averages.items()
    ]
    return rank(rows, metric)

def rank(rows: list[dict], metric: str) -> list[dict]:
    """Established models first, provisional ones after. Within each, best first."""
    lower_is_better = metric in LOWER_IS_BETTER
    return sorted(rows, key=lambda r: (r["provisional"], r["average"] if lower_is_better else -r["average"]))

