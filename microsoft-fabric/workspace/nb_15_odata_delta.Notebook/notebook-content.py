# Fabric notebook source

# METADATA ********************

# META {
# META   "kernel_info": {
# META     "name": "synapse_pyspark"
# META   },
# META   "dependencies": {
# META     "lakehouse": {
# META       "default_lakehouse": "2071b560-791e-5614-81f9-bd65d32bba03",
# META       "default_lakehouse_name": "W2B_Lakehouse",
# META       "default_lakehouse_workspace_id": "00000000-0000-0000-0000-000000000000"
# META     },
# META     "environment": {
# META       "environmentId": "0d14b6ed-9e4a-5503-8040-54af960987b1",
# META       "workspaceId": "00000000-0000-0000-0000-000000000000"
# META     }
# META   }
# META }

# MARKDOWN ********************

# # Small tables over OData, only what changed
# Replication flows carry the large objects. For a handful of small ones (exchange rates, plants) the
# OData V4 service `ZSD_W2B_EXTRACT` is enough and needs no extra licence.
#
# The client follows `@odata.nextLink` page by page, stores the `@odata.deltaLink` it is given at the end,
# and starts from that link next time. It waits when SAP answers 429 or 503, and it starts again from a full
# read if the delta link has expired (410).

# CELL ********************

# MAGIC %run nb_00_shared

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

import json
import time

import requests


class ODataSource:
    def __init__(self, base_url: str, user: str, password: str, state_file: str, session=None, sleep=time.sleep):
        self.base = base_url.rstrip("/")
        self.http = session or requests.Session()
        self.http.auth = (user, password)
        self.http.headers.update({"Accept": "application/json", "Prefer": "odata.track-changes,odata.maxpagesize=5000"})
        self.state_file, self.sleep = state_file, sleep

    def _get(self, url: str, attempts: int = 6) -> requests.Response:
        for attempt in range(attempts):
            answer = self.http.get(url, timeout=60)
            if answer.status_code not in (429, 502, 503, 504):
                return answer
            self.sleep(float(answer.headers.get("Retry-After", min(2 ** attempt, 60))))
        answer.raise_for_status()
        return answer

    def _state(self) -> dict:
        if not os.path.exists(self.state_file):
            return {}
        with open(self.state_file) as f:
            return json.load(f)

    def changes(self, entity: str) -> tuple[list[dict], bool]:
        """Rows changed since the last call and whether this was a full read. State moves only on success."""
        state = self._state()
        url, full = state.get(entity), False
        if url is None:
            url, full = f"{self.base}/{entity}", True
        rows = []
        while url:
            answer = self._get(url)
            if answer.status_code == 410 and not full:   # delta link expired: read everything once
                url, full, rows = f"{self.base}/{entity}", True, []
                continue
            answer.raise_for_status()
            body = answer.json()
            for row in body["value"]:
                removed = row.pop("@removed", None)
                rows.append(row | {"__operation_type": "D" if removed else ("L" if full else "U")})
            url = body.get("@odata.nextLink")
            if "@odata.deltaLink" in body:
                state[entity] = body["@odata.deltaLink"]
        os.makedirs(os.path.dirname(self.state_file) or ".", exist_ok=True)
        with open(self.state_file, "w") as f:
            json.dump(state, f)
        return rows, full

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }

# CELL ********************

if os.environ.get("W2B_ODATA_URL"):
    source = ODataSource(os.environ["W2B_ODATA_URL"], user=get_secret("s4-odata-user"), password=get_secret("s4-odata-password"),
                         state_file=os.environ.get("W2B_ODATA_STATE", "/lakehouse/default/Files/state/odata.json"))
    for entity in ("Plant", "CostCenter"):
        rows, full = source.changes(entity)
        print(f"{entity}: {len(rows)} rows, {'full read' if full else 'delta'}")
        if rows:
            batch = spark.createDataFrame(rows).withColumn("_ingested_at", F.current_timestamp()).withColumn("_run_id", F.lit(RUN_ID))
            batch.write.format("delta").mode("overwrite" if full else "append").option("mergeSchema", "true").saveAsTable(f"bronze.odata_{entity.lower()}")

# METADATA ********************

# META {
# META   "language": "python",
# META   "language_group": "synapse_pyspark"
# META }
