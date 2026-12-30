import json
import urllib.error
import urllib.parse
import urllib.request
from fastapi import FastAPI, HTTPException

app = FastAPI(title="API Météo", version="1.0.0")


def telecharger_json(url: str) -> dict:
    """Envoie une requête HTTP vers Internet et convertit la réponse JSON en dictionnaire Python."""
    req = urllib.request.Request(url, headers={"User-Agent": "FastAPI-Meteo-Demo/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=8) as reponse:
            return json.loads(reponse.read().decode("utf-8"))
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as erreur:
        raise HTTPException(status_code=502, detail=f"Erreur lors de l'appel à Open-Meteo : {erreur}")


@app.get("/meteo/{ville}")
def get_meteo(ville: str, seuil_froid: float = 5.0):
    # 1. Traduire le nom de la ville en coordonnées GPS (latitude / longitude)
    params_geo = urllib.parse.urlencode(
        {"name": ville, "count": 1, "language": "fr", "format": "json"}
    )
    geo_data = telecharger_json(f"https://geocoding-api.open-meteo.com/v1/search?{params_geo}")

    resultats = geo_data.get("results")
    if not resultats:
        raise HTTPException(status_code=404, detail=f"Ville introuvable : {ville}")

    lieu = resultats[0]
    lat = lieu["latitude"]
    lon = lieu["longitude"]

    # 2. Demander la météo actuelle pour ces coordonnées GPS
    params_meteo = urllib.parse.urlencode(
        {
            "latitude": lat,
            "longitude": lon,
            "current": "temperature_2m,relative_humidity_2m,wind_speed_10m",
            "timezone": "auto",
        },
        safe=",",
    )
    meteo_data = telecharger_json(f"https://api.open-meteo.com/v1/forecast?{params_meteo}")

    actuel = meteo_data.get("current")
    if not actuel:
        raise HTTPException(status_code=502, detail="Réponse météo invalide.")

    temperature = actuel["temperature_2m"]

    # 3. Renvoyer uniquement les données utiles au format JSON
    return {
        "ville": lieu["name"],
        "pays": lieu.get("country"),
        "coordonnees": {"latitude": lat, "longitude": lon},
        "heure_mesure": actuel["time"],
        "temperature_c": temperature,
        "humidite_pct": actuel["relative_humidity_2m"],
        "vent_kmh": actuel["wind_speed_10m"],
        "seuil_froid_c": seuil_froid,
        "alerte_froid": (temperature is not None) and (temperature < seuil_froid),
    }
