# Fill-to-fill validation log (owner's template)

**Purpose:** real consumption measured on your own trips, to check the estimates later (official
rating band, route-adjusted figure). This is a manual method. There is no app feature for it, and
nothing is sent anywhere.

**Privacy:** keep your filled-in log **outside this repository** (for example
`C:\Users\<you>\Documents\carpool-validation-log.csv`). Real logs must never be committed. Routes
are described by town names only, never by addresses or coordinates.

## How to measure one trip (fill-to-fill)

1. Fill the tank until the pump clicks off the first time. Do not top up. Reset the trip counter
   or note the odometer.
2. Drive the trip. Avoid refuelling on the way. If you must, record every fill and use the total.
3. At the end, fill again at a pump, preferably the same one, until the first click.
4. The litres of that second fill are the fuel used. Distance is the odometer difference.
5. Consumption (L/100 km) = litres ÷ km × 100. The pump's litres are the measurement; the car's
   display is not.

Pump click-off varies by about 1 to 2 L, so one short trip is imprecise. Prefer trips of 150 km or
more, or one fill-to-fill interval covering several trips of the same kind.

## Columns (CSV, one row per measurement)

```csv
date,car,fuel,route,distance_km,litres,odometer_start,odometer_end,share_motorway,ac_on,passengers,notes
2026-12-20,Peugeot 208 1.2 PureTech 2021,gasoline,Tunis - Sousse,142.0,9.85,48210,48352,most,no,3,example row - delete
```

| Column | Meaning |
|---|---|
| `date` | Date of the second fill, YYYY-MM-DD |
| `car` | Make, model, engine and year, as precisely as you know it |
| `fuel` | `gasoline`, `diesel` or `lpg` |
| `route` | Start and end towns only |
| `distance_km` | Odometer difference, km (one decimal) |
| `litres` | Litres of the second fill (from the pump receipt) |
| `odometer_start`, `odometer_end` | Readings, km |
| `share_motorway` | `most`, `some` or `none` |
| `ac_on` | `yes` or `no` |
| `passengers` | People in the car, driver included |
| `notes` | Traffic, heavy load, roof box, anything unusual |

## Using the log

When about 20 trips exist, compare each measured consumption with the official rating the app
shows for that car. The questions are what share falls inside the -10/+20 % band, and whether
long motorway trips differ from short urban ones (ADR-0011 amendment 2). A summary, without the
raw log, can be added to `docs/ml/` by Agent 4 and checked by Agent 5.
