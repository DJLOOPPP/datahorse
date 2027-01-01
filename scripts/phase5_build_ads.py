"""Phase 5 orchestrator: run Spark DWS/ADS build on hadoop03 and pull results.

Usage (PowerShell):
    $env:OLIST_IDENTITY = '<cluster ssh key path>'
    python scripts/phase5_build_ads.py

Steps:
1. Upload scripts/phase5/spark_dws_ads.py + a wrapper to hadoop03 (147).
2. Run spark-submit as the hadoop user (local[2], jackson jars required).
3. Download ADS CSV exports, checks.json, marts_counts.json and hive DDL to
   reports/phase5 and sql/phase5/02_marts_hive.sql; save the Spark log.
"""
from pathlib import Path
import io
import json
import os
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "phase5"
SQL = ROOT / "sql" / "phase5"
OUT.mkdir(exist_ok=True, parents=True)
SQL.mkdir(exist_ok=True, parents=True)

ADS = [
    "ads_overview_month", "ads_category_month", "ads_user_month",
    "ads_seller_month", "ads_fulfillment_month", "ads_payment_month",
    "ads_reconciliation_order", "ads_reconciliation_summary",
]

WRAPPER = """#!/bin/bash
set -e
source /etc/profile
export SPARK_HOME=/bigdata/server/spark
export PYSPARK_PYTHON=python3
export SPARK_DIST_CLASSPATH="$(hadoop classpath)"
rm -rf /tmp/olist_marts_csv
mkdir -p /tmp/olist_marts_csv
cd /tmp
spark-submit --master local[2] \
  --driver-class-path /bigdata/server/hive/lib/jackson-core-asl-1.9.13.jar:/bigdata/server/hive/lib/jackson-mapper-asl-1.9.13.jar \
  --jars /bigdata/server/hive/lib/jackson-core-asl-1.9.13.jar,/bigdata/server/hive/lib/jackson-mapper-asl-1.9.13.jar \
  --conf spark.ui.enabled=false --conf spark.driver.memory=1g --conf spark.sql.shuffle.partitions=4 \
  /tmp/spark_dws_ads.py
for d in /tmp/olist_marts_csv/ads_*; do
  [ -d "$d" ] || continue
  cat "$d"/part-*.csv > "${d}.csv"
  rm -rf "$d"
done
echo WRAPPER_OK
"""


def ssh_args(node):
    identity = os.environ.get("OLIST_IDENTITY")
    if not identity:
        raise SystemExit("OLIST_IDENTITY is not set (cluster SSH private key)")
    return [
        "ssh", "-i", identity, "-o", "IdentitiesOnly=yes", "-o", "BatchMode=yes",
        "-o", "StrictHostKeyChecking=yes", "-o", "ConnectTimeout=8",
        "-o", "ServerAliveInterval=15", "-o", "HostKeyAlgorithms=+ssh-rsa",
        "-o", "PubkeyAcceptedAlgorithms=+ssh-rsa", f"root@192.168.46.{node}",
    ]


def run_remote(node, command, data=None, timeout=2400, merge=False):
    args = ssh_args(node) + [command]
    p = subprocess.run(
        args, input=data, stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT if merge else subprocess.PIPE, timeout=timeout,
    )
    return p


def run():
    script_path = Path(__file__).with_name("phase5") / "spark_dws_ads.py"
    script_bytes = script_path.read_bytes()
    buf = io.BytesIO()
    with tarfile.open(mode="w:gz", fileobj=buf) as tar:
        for name, payload in (("spark_dws_ads.py", script_bytes), ("run_spark_marts.sh", WRAPPER.encode())):
            info = tarfile.TarInfo(name)
            info.size = len(payload)
            tar.addfile(info, io.BytesIO(payload))
    command = (
        "set -e; tar -xzf - -C /tmp; chmod 644 /tmp/spark_dws_ads.py; "
        "chmod 755 /tmp/run_spark_marts.sh; su - hadoop -c 'bash /tmp/run_spark_marts.sh'"
    )
    p = run_remote(147, command, data=buf.getvalue(), merge=True)
    log = p.stdout.decode("utf8", "replace")
    (OUT / "spark_marts.log").write_text(log, encoding="utf8")
    print("\n".join(log.splitlines()[-12:]), flush=True)
    if p.returncode or "WRAPPER_OK" not in log or "ALL_CHECKS_PASS" not in log:
        raise RuntimeError(f"Spark marts run failed (exit {p.returncode}); see reports/phase5/spark_marts.log")

    p = run_remote(147, "cd /tmp/olist_marts_csv && tar czf - .", timeout=600)
    if p.returncode:
        raise RuntimeError(p.stderr.decode("utf8", "replace"))
    wanted = {f"{name}.csv" for name in ADS} | {"checks.json", "marts_counts.json", "hive_ddl.sql"}
    got = set()
    with tarfile.open(fileobj=io.BytesIO(p.stdout), mode="r:gz") as tar:
        for member in tar.getmembers():
            name = Path(member.name).name
            if not member.isfile() or name not in wanted:
                continue
            payload = tar.extractfile(member).read()
            if name == "hive_ddl.sql":
                (SQL / "02_marts_hive.sql").write_bytes(payload)
            else:
                (OUT / name).write_bytes(payload)
            got.add(name)
    missing = wanted - got
    if missing:
        raise RuntimeError(f"Missing from remote export: {sorted(missing)}")
    print(f"Downloaded {len(ADS)} ADS CSVs + checks + counts + hive DDL", flush=True)
    checks = json.loads((OUT / "checks.json").read_text(encoding="utf8"))
    print(json.dumps(checks, indent=2), flush=True)


if __name__ == "__main__":
    run()
