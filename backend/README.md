# carpool-eval backend

FastAPI service implementing `contracts/openapi.yaml` and methodology v1 (`docs/domain/calculation-spec.md`).
Setup and commands: see the repository [README](../README.md).

## Lookups and prediction (pre-release)

- Lookups (`contracts/lookups.openapi.yaml`): place search, routes (with `road_breakdown` and `speed_profile` when the router provides them), vehicle selection and `GET /v1/vehicles/search`, reference energy prices.
- `POST /v1/predictions` (`contracts/predictions.openapi.yaml`, experimental): route-adjusted consumption from `data/models/route-model-v1.json`, at present for petrol vehicles only and only for trips inside the tested range (about 20 km, 13 to 88 km/h average). Without a valid model it answers `unavailable` and logs a warning at startup. Rules: [prediction specification](../docs/domain/prediction-spec.md).

Settings are listed in [.env.example](.env.example).
