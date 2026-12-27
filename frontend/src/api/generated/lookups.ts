/**
 * GENERATED FILE - DO NOT EDIT.
 * Source: contracts/lookups.openapi.yaml (via openapi-typescript).
 * Regenerate with `npm run gen:api`; `npm run gen:api -- --check` detects drift.
 */

export interface paths {
    "/v1/places/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["searchPlaces"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/routes": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["findRoutes"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/vehicles": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * @description Progressive selection from a committed snapshot. With no query: markets. With market: makes.
         *     With market+make: models. With market+make+model: variants. A parameter without its parents
         *     is 422.
         */
        get: operations["browseVehicles"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/vehicles/search": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["searchVehicles"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/energy-prices": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get: operations["getEnergyPrices"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
}
export type webhooks = Record<string, never>;
export interface components {
    schemas: {
        Coordinate: {
            /** @description -90 to 90 */
            lat: string;
            /** @description -180 to 180 */
            lon: string;
        };
        Place: {
            label: string;
            /** @description Region and country for disambiguation */
            context?: string;
            country_code?: string;
            location: components["schemas"]["Coordinate"];
        };
        Route: {
            id: string;
            /** @enum {string} */
            variant: "recommended" | "alternative" | "avoid_motorways_tolls";
            distance: {
                /** @description At most 3 decimals; fits openapi.yaml DecimalString */
                value: string;
                /** @constant */
                unit: "km";
            };
            /** @description Modelled */
            duration_seconds: number;
            /** @description [longitude, latitude] pairs, simplified, for drawing only */
            geometry: number[][];
            /** @description Omitted when unavailable. Informational; it does not change any calculation. */
            road_breakdown?: {
                /** @enum {string} */
                category: "motorway" | "major" | "local" | "other";
                distance_km: string;
                share_percent: string;
            }[];
            /** @description Omitted when unavailable. Modelled edge speeds, not traffic. Display only. */
            speed_profile?: {
                /** @enum {string} */
                speed_band: "under_30" | "30_to_60" | "60_to_90" | "over_90";
                distance_km: string;
                share_percent: string;
            }[];
            elevation?: {
                ascent_m: string;
                descent_m: string;
            };
            /** @description Omitted when unknown. No toll price is available. */
            has_toll?: boolean;
            has_ferry?: boolean;
        };
        Provenance: {
            provider_id: string;
            /** Format: date-time */
            retrieved_at: string;
        };
        Attribution: {
            text: string;
            url: string;
        };
        Market: {
            /** @description e.g. us */
            id: string;
            dataset_name: string;
            dataset_url: string;
            /** Format: date */
            retrieved_on: string;
        };
        Variant: {
            id: string;
            /** @description Engine */
            label: string;
            model_year?: number;
            /** @enum {string} */
            powertrain: "petrol" | "diesel" | "lpg" | "electric" | "hybrid" | "plug_in_hybrid";
            /**
             * @description Omitted when the evaluator cannot represent the vehicle's energy.
             * @enum {string}
             */
            energy_type?: "gasoline" | "diesel" | "lpg" | "electricity";
            /** @description Combined rating. Omitted when the dataset has none usable. */
            consumption?: {
                value: string;
                /** @description A ConsumptionUnit of openapi.yaml */
                unit: string;
                /** @constant */
                basis: "official_rating";
                /**
                 * @description Test procedure; copy it to `vehicle.official_rating.cycle` of openapi.yaml.
                 * @enum {string}
                 */
                cycle?: "wltp" | "epa_label";
                /** @description WLTP consumption per speed phase, in `unit`. Omitted when not published. */
                phases?: {
                    low: string;
                    medium: string;
                    high: string;
                    extra_high: string;
                };
            };
            provenance: components["schemas"]["Provenance"];
        };
        PriceReference: {
            amount: string;
            currency: string;
            /** @enum {string} */
            per_unit: "l" | "gal_us" | "gal_imp" | "kwh";
            /** Format: date */
            observed_on: string;
            /** @enum {string} */
            kind: "national_average" | "regulated";
            grade?: string;
            source_name: string;
            source_url: string;
            provider_id: string;
            /** Format: date-time */
            retrieved_at: string;
        };
    };
    responses: {
        /**
         * @description 422 validation_failed (with errors, as openapi.yaml); 404 no_route; 502 provider_unavailable;
         *     504 provider_timeout; 429 rate_limited; plus the generic codes of openapi.yaml.
         */
        Problem: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": {
                    type: string;
                    title: string;
                    status: number;
                    detail?: string;
                    /** @enum {string} */
                    code: "malformed_request" | "payload_too_large" | "unsupported_media_type" | "validation_failed" | "rate_limited" | "not_found" | "method_not_allowed" | "internal_error" | "no_route" | "provider_unavailable" | "provider_timeout";
                    errors?: {
                        pointer: string;
                        code: string;
                    }[];
                };
            };
        };
    };
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    searchPlaces: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    query: string;
                    /**
                     * @default default
                     * @enum {string}
                     */
                    language?: "default" | "en" | "fr" | "de";
                    /**
                     * @description Optional location bias (since 0.2.0), normally the other end of the journey
                     *     once it is chosen. Results near it rank higher; results elsewhere are still
                     *     returned. Never the device's location. Not logged.
                     */
                    near?: components["schemas"]["Coordinate"];
                };
            };
        };
        responses: {
            /** @description Up to 6 places, best first. Empty when nothing matches. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        places: components["schemas"]["Place"][];
                        attribution: components["schemas"]["Attribution"];
                    };
                };
            };
            default: components["responses"]["Problem"];
        };
    };
    findRoutes: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": {
                    origin: components["schemas"]["Coordinate"];
                    destination: components["schemas"]["Coordinate"];
                };
            };
        };
        responses: {
            /**
             * @description One to three routes. The first is the default. An extra route avoiding motorways and
             *     tolls is included when it differs; providers often return no other alternative.
             */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        routes: components["schemas"]["Route"][];
                        provenance: components["schemas"]["Provenance"];
                        attribution: components["schemas"]["Attribution"];
                    };
                };
            };
            default: components["responses"]["Problem"];
        };
    };
    browseVehicles: {
        parameters: {
            query?: {
                market?: string;
                make?: string;
                model?: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Exactly one of markets, makes, models or variants is present. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        markets?: components["schemas"]["Market"][];
                        makes?: string[];
                        models?: string[];
                        variants?: components["schemas"]["Variant"][];
                    };
                };
            };
            default: components["responses"]["Problem"];
        };
    };
    searchVehicles: {
        parameters: {
            query: {
                market: string;
                q: string;
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Up to 20 make/model matches. Empty when nothing matches. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        matches: {
                            make: string;
                            model: string;
                        }[];
                    };
                };
            };
            default: components["responses"]["Problem"];
        };
    };
    getEnergyPrices: {
        parameters: {
            query: {
                country: string;
                energy_type: "gasoline" | "diesel" | "lpg" | "electricity";
            };
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Dated reference prices for the country. Empty when not covered. */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        prices: components["schemas"]["PriceReference"][];
                    };
                };
            };
            default: components["responses"]["Problem"];
        };
    };
}
