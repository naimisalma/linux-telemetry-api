# Linux System Telemetry & Alert REST API

Service REST léger exposant les métriques temps réel du noyau Linux (lues directement depuis `/proc`) en JSON validé, déployé en démon `systemd` avec reprise automatique sur panne et vérifié par un script Bash.

## Endpoints

| Méthode | Chemin | Rôle | Codes HTTP |
| :--- | :--- | :--- | :--- |
| `GET` | `/health` | Vérification de disponibilité du service | `200` |
| `GET` | `/api/v1/system` | Uptime, charge moyenne (`loadavg`) et RAM | `200` |
| `GET` | `/api/v1/metrics/{metric_name}` | Métrique unique (`uptime`, `load`, `memory`) | `200`, `404` |
| `POST` | `/api/v1/config/threshold` | Mise à jour du seuil d'alerte mémoire (0 < x ≤ 100) | `200`, `422` |
| `GET` | `/api/v1/alerts` | Comparaison entre RAM utilisée et seuil (`NORMAL` / `ALERT`) | `200` |

Documentation interactive OpenAPI/Swagger : `http://127.0.0.1:8000/docs`.

## Architecture

1. **Collecte noyau (`main.py`)** : lecture directe des fichiers virtuels `/proc/uptime`, `/proc/loadavg` et `/proc/meminfo` (`MemTotal`, `MemAvailable`) depuis l'espace utilisateur.
2. **Validation API** : schéma Pydantic (`ThresholdUpdate`) rejetant les seuils hors plage avec un code HTTP `422`.
3. **Exploitation Linux (`systemd`)** : démon `telemetry-api.service` configuré avec `Restart=always`, `RestartSec=3` et journalisation via `journalctl`.
4. **Tests automatisés (`health_check.sh`)** : vérification en ligne de commande via `curl` et `jq` des réponses nominales (`200`) et d'erreur (`404`, `422`).

## Installation et lancement

```bash
sudo apt update && sudo apt install -y python3-venv curl jq
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --host 127.0.0.1 --port 8000
```

## Déploiement en service `systemd`

Remplacez `<USER>` dans `telemetry-api.service.example`, copiez-le vers `/etc/systemd/system/telemetry-api.service`, puis activez-le :

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now telemetry-api
sudo systemctl status telemetry-api --no-pager
```

## Validation et reprise sur panne

Script de test :

```bash
chmod +x health_check.sh
./health_check.sh
```

Extrait réel de `journalctl -u telemetry-api` montrant la gestion des erreurs HTTP (`404`, `422`) puis le redémarrage automatique après un `kill -9` du PID `1627` (relancé sous le PID `1688` exactement 3 s plus tard) :

```text
Dec 30 19:36:15 DESKTOP-NI5TE38 uvicorn[1627]: INFO:     127.0.0.1:44820 - "GET /api/v1/metrics/invalid HTTP/1.1" 404 Not Found
Dec 30 19:36:15 DESKTOP-NI5TE38 uvicorn[1627]: INFO:     127.0.0.1:44822 - "POST /api/v1/config/threshold HTTP/1.1" 422 Unprocessable Content
Dec 30 19:37:34 DESKTOP-NI5TE38 systemd[1]: telemetry-api.service: Main process exited, code=killed, status=9/KILL
Dec 30 19:37:34 DESKTOP-NI5TE38 systemd[1]: telemetry-api.service: Failed with result 'signal'.
Dec 30 19:37:37 DESKTOP-NI5TE38 systemd[1]: telemetry-api.service: Scheduled restart job, restart counter is at 1.
Dec 30 19:37:37 DESKTOP-NI5TE38 systemd[1]: Started telemetry-api.service - API REST de télémétrie système Linux.
Dec 30 19:37:37 DESKTOP-NI5TE38 uvicorn[1688]: INFO:     Started server process [1688]
Dec 30 19:37:37 DESKTOP-NI5TE38 uvicorn[1688]: INFO:     Application startup complete.
```

## Limite connue et pistes d'amélioration

- Le seuil `max_memory_percent` est conservé en mémoire vive et revient à `80.0 %` après un redémarrage : persister cette configuration dans un fichier JSON ou une base SQLite.
- Ajouter une capture d'écran de `/docs` (section `default` dépliée) pour illustrer la documentation interactive.

## Extension client HTTP (`meteo.py`)

Service secondaire qui consomme une API REST externe (Open-Meteo, sans clé API) : géocodage d'une ville puis récupération de la météo en temps réel avec seuil d'alerte froid et gestion d'erreurs (`404`, `502`).

```

Exemple d'appel : `GET http://127.0.0.1:8001/meteo/Lyon?seuil_froid=15`
