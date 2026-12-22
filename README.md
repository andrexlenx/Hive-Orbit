# Hive-Orbit

Project for the teaching "Artifical And Swarm Intelligence"

Simulazione multi-agente nello spazio: navi autonome estraggono risorse dagli asteroidi e costruiscono uno sciame di Dyson, senza un coordinatore centrale.

Per ora ci sono orbite, gravità e la mappa nel browser. Le navi si muovono solo per inerzia: guida, attracchi e agenti arrivano nei passi successivi.

## Avvio

Servono Python 3.12 o successivo e Node 22.18 o successivo.

```sh
python -m venv .venv
source .venv/bin/activate        # su Windows: .venv\Scripts\activate
pip install -e ".[server,dev]"
npm --prefix web ci
npm --prefix web run build
python -m server
```

Poi apri http://localhost:8000. Con `--scenario planetario` si parte dal sistema con pianeti e lune.

Per lavorare sull'interfaccia, tieni acceso `python -m server` e lancia `npm --prefix web run dev`.

## Struttura

| Cartella | Contenuto |
| --- | --- |
| `fisica/` | engine: corpi celesti, orbite, gravità, navi. Dipende solo da numpy |
| `scenari/` | i mondi, in JSON |
| `server/` | FastAPI e WebSocket |
| `web/` | mappa in PixiJS e pannelli in React |
| `test/` | test dell'engine e del server |

## Aggiungere un pianeta o una luna

Basta una voce in `corpi` nel file dello scenario:

```json
{
  "nome": "Luna", "tipo": "luna", "raggio": 1.1, "mu": 0.0001,
  "genitore": "Terra",
  "orbita": { "a": 14, "e": 0.03, "omega": 0, "m0": 2.0 }
}
```

- `mu` è la massa moltiplicata per G. Con `mu` maggiore di 0 il corpo attira le navi.
- `orbita` è relativa al `genitore`: semiasse maggiore, eccentricità, angolo del periasse, posizione iniziale. Angoli in radianti; `"verso": -1` per un'orbita oraria.
- Le distanze sono in unità da 1.000 unità-nave di Orbit: un Hauler è lungo 1,22. Un sistema più grande rende le navi più piccole in proporzione, senza toccare il codice.

I corpi seguono orbite analitiche e non si disturbano tra loro. Le navi sentono la gravità di tutti.

## Test

```sh
pytest
npm --prefix web test
```

Se cambi uno scenario o le orbite, rigenera il riferimento del client con `python -m test.genera_orbite_web`.
