from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(title="Linux System Telemetry API", version="1.0.0")

# Configuration en mémoire (seuil d'alerte mémoire par défaut en %)
config = {"max_memory_percent": 80.0}


class ThresholdUpdate(BaseModel):
    # Pydantic rejette les valeurs <= 0 ou > 100 (code HTTP 422)
    max_memory_percent: float = Field(..., gt=0, le=100)


def read_uptime() -> float:
    # /proc/uptime contient : "<duree_totale_sec> <duree_inactivite_sec>"
    with open("/proc/uptime", "r") as f:
        return round(float(f.read().split()[0]), 2)


def read_loadavg() -> dict:
    # /proc/loadavg contient : "<1m> <5m> <15m> <actifs/total> <dernier_pid>"
    with open("/proc/loadavg", "r") as f:
        parts = f.read().split()
        return {
            "1m": float(parts[0]),
            "5m": float(parts[1]),
            "15m": float(parts[2]),
        }


def read_meminfo() -> dict:
    # Extraction uniquement des deux valeurs en kB nécessaires depuis /proc/meminfo
    values_kb = {}
    with open("/proc/meminfo", "r") as f:
        for line in f:
            key, rest = line.split(":", 1)
            if key in ("MemTotal", "MemAvailable"):
                values_kb[key] = int(rest.strip().split()[0])

    total_mb = round(values_kb["MemTotal"] / 1024, 1)
    avail_mb = round(values_kb["MemAvailable"] / 1024, 1)
    used_mb = round(total_mb - avail_mb, 1)
    used_pct = round((used_mb / total_mb) * 100, 1)

    return {
        "total_mb": total_mb,
        "available_mb": avail_mb,
        "used_mb": used_mb,
        "used_percent": used_pct,
    }


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/v1/system")
def get_system_metrics():
    return {
        "uptime_seconds": read_uptime(),
        "load_average": read_loadavg(),
        "memory": read_meminfo(),
    }


@app.get("/api/v1/metrics/{metric_name}")
def get_single_metric(metric_name: str):
    metrics = {
        "uptime": read_uptime,
        "load": read_loadavg,
        "memory": read_meminfo,
    }
    if metric_name not in metrics:
        raise HTTPException(status_code=404, detail=f"Métrique inconnue : {metric_name}")
    return {metric_name: metrics[metric_name]()}


@app.post("/api/v1/config/threshold")
def update_threshold(payload: ThresholdUpdate):
    config["max_memory_percent"] = payload.max_memory_percent
    return {"max_memory_percent": config["max_memory_percent"]}


@app.get("/api/v1/alerts")
def check_alerts():
    mem = read_meminfo()
    threshold = config["max_memory_percent"]
    status = "ALERT" if mem["used_percent"] >= threshold else "NORMAL"
    return {
        "status": status,
        "memory_used_percent": mem["used_percent"],
        "threshold_percent": threshold,
    }
