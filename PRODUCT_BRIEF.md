# Carpool Price Transparency --- Product Description

**Working title:** TBD\
**Document type:** Initial product brief\
**Product direction:** Start as an independent carpool price evaluator;
evolve into a global carpooling platform.

------------------------------------------------------------------------

## 1. Product vision

Build a worldwide, mobile-friendly application that helps people
understand whether a carpooling offer is reasonably priced.

A user should be able to enter or paste the details of a proposed trip,
describe the vehicle, and see an understandable estimate of the trip's
costs and a suggested passenger contribution. The application should
explain the factors behind the estimate rather than simply declaring a
price to be fair or unfair.

The initial product is an **independent price-evaluation tool**. It does
not need to operate a carpool marketplace, manage bookings, or connect
to a vehicle in order to provide value.

Over time, the product may evolve into a complete carpooling platform
where drivers publish trips and receive transparent, data-informed price
suggestions.

The product is intended for a **global audience**, not a single country.
It should be designed from the beginning to support different countries,
currencies, units, fuel types, vehicle markets, languages, and local
cost conditions.

## 2. The problem

Carpooling prices can be difficult for passengers to evaluate. A quoted
price may depend on many factors, including:

-   Trip distance and route.
-   Vehicle make, model, year, engine, and fuel type.
-   Real-world fuel consumption.
-   Number of occupants and amount of luggage.
-   Road type, elevation, traffic, weather, and driving conditions.
-   Local fuel prices.
-   Tolls and other trip-specific expenses.
-   Whether the driver is sharing costs or charging a broader
    contribution.

Passengers often have no simple way to estimate the underlying trip cost
or understand how much of the quoted price represents their share.

The application should make these costs more transparent while
acknowledging that an estimate cannot know every driver's personal
expenses or circumstances.

## 3. Target users

### Primary users

-   Passengers considering an advertised carpool trip.
-   People comparing multiple carpool offers.
-   Drivers who want a transparent reference for sharing trip costs.

### Global audience

The application should not assume that users are in Canada, the United
States, or any other specific country.

It should be designed to accommodate:

-   International addresses and route formats.
-   Local currencies and currency formatting.
-   Metric and imperial units.
-   Different fuel types, including gasoline, diesel, hybrid, and
    electric vehicles where supported.
-   Country-specific vehicle models and specifications.
-   Different fuel prices, toll systems, and road conditions.
-   Localization and additional languages over time.

For the first release, prioritize a robust international foundation over
attempting to support every country and vehicle equally on day one.
Clearly communicate where data coverage is limited.

## 4. Product strategy

### Phase 1 --- Independent price evaluator (MVP)

A user enters the details of a carpool offer. The application estimates
trip costs, calculates an indicative cost-sharing contribution, and
compares that estimate with the advertised price.

This phase should deliver useful results even without machine learning
or a connection to the car.

### Phase 2 --- Better predictions and data coverage

Improve estimates using real-world trip observations, richer vehicle
data, route characteristics, and predictive models. Introduce optional
integrations such as OBD-II where technically and commercially
appropriate.

### Phase 3 --- Complete carpooling platform

Allow drivers to publish trips, set or receive suggested prices, and
allow passengers to discover and compare rides. Keep price transparency
as a core differentiator.

**Important:** Build Phase 1 as a focused product. Do not implement
marketplace functionality, booking workflows, messaging, or complex
driver management in the MVP.

## 5. MVP: core user journey

1.  The user opens the application and chooses to evaluate a carpool
    offer.
2.  The user enters the departure and destination, or supplies the trip
    distance if route lookup is unavailable.
3.  The application obtains a route distance and, where available, route
    characteristics.
4.  The user selects or enters the vehicle.
5.  The user supplies the advertised price, currency, and number of
    passengers sharing the trip.
6.  The application asks for any other inputs needed to improve the
    estimate, without overwhelming the user.
7.  The application calculates an estimated trip cost and a suggested
    cost-sharing contribution.
8.  The result explains the assumptions, uncertainty, and main factors
    influencing the estimate.

The flow should be quick, understandable, and usable by someone with no
automotive or technical knowledge.

## 6. Inputs and data

### Trip information

-   Origin and destination.
-   Route distance.
-   Estimated route duration, when available.
-   Route type or road mix, where available.
-   Elevation profile, where available.
-   Tolls, where available.
-   Optional route selection if multiple routes are offered.

### Vehicle information

-   Make and model.
-   Model year.
-   Vehicle category.
-   Engine or motor specification, when relevant.
-   Fuel or energy type.
-   Official or reference fuel/energy consumption, when available.

If the user cannot identify the exact vehicle or specification, offer a
sensible fallback such as selecting a vehicle category or entering a
known consumption figure.

### Occupancy and trip conditions

-   Number of passengers, including whether the driver is counted in the
    total occupants.
-   Optional luggage/load information.
-   Optional air-conditioning or driving-condition inputs only if they
    materially improve the estimate.

Avoid asking for personal details that are not necessary.

### Local economic information

-   Local fuel or energy price.
-   Currency.
-   Tolls and other trip-specific costs, where available.

The application should make the source and freshness of externally
retrieved prices visible where practical. If local fuel-price data is
unavailable, allow manual entry and clearly label any fallback
assumptions.

## 7. Cost-estimation approach

The MVP should begin with a transparent calculation engine, not an ML
model.

A simple baseline for a combustion vehicle is:

`Estimated fuel used (litres) = Distance (km) × Consumption (L/100 km) ÷ 100`

`Estimated fuel cost = Estimated fuel used × Local fuel price per litre`

For imperial units, electric vehicles, and other measurement systems,
use equivalent unit-aware calculations. Do not mix units silently.

The application may then estimate other trip costs when reliable data is
available, such as tolls. It should distinguish:

1.  **Estimated fuel/energy cost** --- the estimated energy required for
    the trip.
2.  **Estimated trip expenses** --- energy plus supported trip-specific
    expenses such as tolls.
3.  **Estimated vehicle operating cost** --- an optional broader
    estimate that may include maintenance, tyres, and depreciation, but
    only when assumptions are transparent.
4.  **Suggested cost-sharing contribution** --- an indicative amount for
    a passenger based on the selected sharing method and number of
    occupants.
5.  **Advertised price** --- the price entered by the user.
6.  **Difference** --- the advertised price compared with the selected
    estimate or contribution.

Do not present fuel cost as the total cost of owning or operating a
vehicle. Do not imply that every trip must be split equally. Explain
whether the driver is included in the sharing calculation and let the
user understand or change the sharing assumption.

All estimates must be described as estimates, not exact measurements or
guarantees.

## 8. Price transparency and result presentation

The result screen should prioritize clarity.

Show:

-   Advertised carpool price.
-   Estimated total fuel/energy cost.
-   Estimated trip expenses, if available.
-   Estimated cost per occupant or passenger under the selected sharing
    method.
-   An indicative suggested contribution or range.
-   The difference between the advertised price and the estimate.
-   A short explanation of the most influential factors.
-   Data sources, assumptions, and an indication of confidence or
    uncertainty.

Use neutral language. Do not label a driver as dishonest, exploitative,
or unfair based only on a model output.

For example, prefer:

-   "This offer is above the estimated fuel-sharing contribution."
-   "The estimate does not include vehicle depreciation or all
    maintenance costs."
-   "The result has limited confidence because the exact vehicle
    specification was unavailable."

Avoid absolute claims such as "This driver is overcharging."

## 9. Machine learning: future capability, not an MVP dependency

A future predictive model may estimate actual fuel or energy consumption
from features such as:

-   Vehicle make, model, year, engine, weight, and fuel type.
-   Route distance and road mix.
-   Elevation changes.
-   Occupancy and load.
-   Traffic, weather, temperature, and driving conditions.
-   Historical real-world trip observations.

Potential regression models include Random Forest and gradient-boosted
trees such as XGBoost. They should be evaluated against the transparent
mathematical baseline using appropriate held-out trip data.

The project must not assume that a more complex model is automatically
more accurate. Data quality, coverage, validation, and uncertainty are
essential.

### Real-world data collection

Possible future data sources include:

-   Official vehicle fuel-economy datasets.
-   Public vehicle specification datasets.
-   Routing and mapping services.
-   Weather and traffic services.
-   Voluntary trip reports from users.
-   Optional OBD-II readings from compatible vehicles.

OBD-II is **not required** for the MVP. Vehicle compatibility and
available signals vary. The application should never promise that every
vehicle exposes precise fuel consumption through an OBD-II adapter.

Where real-world measurements are collected, obtain clear user consent,
minimize personal data, and document how measurements are validated.

## 10. Global product requirements

The application should be built with international use in mind:

-   Store and calculate monetary values with explicit currency codes.
-   Support local currency display and avoid implying that different
    currencies are directly comparable without conversion.
-   Support metric and imperial distance/consumption units.
-   Use locale-aware number, date, and currency formatting.
-   Handle international addresses and place names.
-   Make country-specific data coverage explicit.
-   Allow manual input when a data provider does not cover a region.
-   Design the data model so that more countries, languages, currencies,
    vehicle types, and providers can be added without rewriting the
    product.
-   Treat fuel prices, tolls, and route information as time- and
    location-dependent data.

Do not hardcode Canadian assumptions into the core calculations or
database design.

## 11. Trust, privacy, and responsible use

-   Explain how estimates are calculated in plain language.
-   Show important assumptions and data limitations.
-   Do not claim exact fuel consumption without actual measurement.
-   Do not make accusations or definitive fairness judgments about
    drivers.
-   Request only the information needed to calculate the estimate.
-   Obtain consent before collecting or using trip telemetry or vehicle
    diagnostic data.
-   Avoid storing precise trip histories unless needed and clearly
    explained.
-   Provide a way to correct inaccurate vehicle, route, or price inputs.
-   Keep external data-provider terms, licensing, and usage limits in
    mind.

## 12. Monetization

Advertising may be considered later as a potential revenue stream.

It is **not an MVP requirement** and should not influence the initial
architecture or distract from validating the product's usefulness,
trustworthiness, and estimation quality.

Avoid intrusive advertising in the core evaluation flow. Revisit
monetization only after the product provides clear user value and has
meaningful usage.

## 13. Suggested technical direction

The implementation technology is open for evaluation. Prefer a
maintainable, modular architecture and avoid premature complexity.

A reasonable starting direction could include:

-   A cross-platform mobile or responsive web client.
-   A backend API for calculations and external data integration.
-   A modular calculation engine separated from UI code.
-   A database for supported vehicle specifications and user
    preferences, where needed.
-   Replaceable adapters for mapping, routing, weather, fuel-price, and
    vehicle-data providers.
-   Automated tests for unit conversions, cost calculations, edge cases,
    and country/currency handling.

Do not tightly couple the product to one maps provider, one country, or
one vehicle database. External services may have costs, coverage gaps,
licensing constraints, and rate limits; account for these when selecting
providers.

The initial estimator should still work with manual inputs if an
external provider is unavailable.

## 14. MVP scope and non-goals

### In scope

-   Independent carpool offer evaluation.
-   Origin/destination or manually entered distance.
-   Vehicle selection or manual vehicle-consumption input.
-   Advertised price and currency.
-   Passenger/occupant count and transparent sharing assumptions.
-   Fuel/energy cost estimation.
-   Indicative cost-sharing result.
-   Clear assumptions and limitations.
-   International-ready units, currencies, and data structures.
-   A polished, accessible, easy-to-understand interface.

### Explicitly out of scope for the MVP

-   A full carpool marketplace.
-   Driver and passenger accounts unless essential to a validated MVP
    need.
-   Ride booking, payments, chat, reviews, and identity verification.
-   Mandatory OBD-II or hardware integration.
-   Claims of exact real-world consumption.
-   A complex ML model without a suitable real-world dataset.
-   Advertising and monetization implementation.

## 15. Initial success criteria

The MVP should be considered useful if a new user can:

1.  Enter a trip and vehicle without assistance.
2.  Receive a fuel/energy cost estimate with understandable
    calculations.
3.  See how the number of occupants affects the suggested contribution.
4.  Compare an advertised price with an explicitly defined estimate.
5.  Understand the assumptions and limitations behind the result.
6.  Complete the evaluation even when some external data is unavailable,
    using clearly labeled manual inputs.

Before expanding into a marketplace, validate that users find the
estimate understandable, useful, and sufficiently trustworthy.

------------------------------------------------------------------------

## Product principle

**Make the estimate transparent before trying to make it
sophisticated.**

Start with a reliable, explainable global cost evaluator. Collect
evidence, improve the estimates, and only then expand into a full
carpooling platform.
