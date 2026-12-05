/**
 * GENERATED FILE - DO NOT EDIT.
 * Source: contracts/predictions.openapi.yaml (via openapi-typescript).
 * Regenerate with `npm run gen:api`; `npm run gen:api -- --check` detects drift.
 */

export interface paths {
    "/v1/predictions": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        post: operations["predictConsumption"];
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
        PredictionRequest: {
            vehicle: {
                /** @enum {string} */
                powertrain: "petrol" | "diesel" | "lpg" | "electric" | "hybrid" | "plug_in_hybrid";
                consumption: {
                    /** @description openapi.yaml DecimalString */
                    value: string;
                    /** @description A ConsumptionUnit of openapi.yaml */
                    unit: string;
                };
                /**
                 * @description none = not an official rating (user's own figure); no prediction is made.
                 * @enum {string}
                 */
                rating_cycle: "epa_label" | "wltp" | "none";
            };
            route: {
                /** @description DecimalString, 0 < d <= 20000 */
                distance_km: string;
                duration_seconds: number;
                /** @description DecimalString, <= 100000; only with descent_m */
                ascent_m?: string;
                /** @description DecimalString, <= 100000; only with ascent_m */
                descent_m?: string;
            };
            conditions?: {
                /** @description -50 to 60. Optional, user provided. */
                outside_temperature_c?: string;
            };
            /** @description Including the driver. */
            occupant_count?: number;
        };
        PredictionResponse: {
            /** @enum {string} */
            status: "predicted" | "unavailable";
            /** Format: date-time */
            generated_at: string;
            /**
             * @description Present only when unavailable. The properties from model onwards appear only when predicted.
             * @enum {string}
             */
            reason?: "unsupported_powertrain" | "needs_official_rating" | "model_not_available" | "outside_model_range";
            /**
             * @description With reason outside_model_range: the trips the model was tested on. A trip outside
             *     them gets no figure. The reason is also used when the result itself would be unusable.
             */
            supported_range?: {
                distance_max_km: string;
                speed_min_kmh: string;
                speed_max_kmh: string;
            };
            model?: components["schemas"]["Model"];
            /** @description l_per_100km */
            consumption?: components["schemas"]["Quantity"];
            /** @description unit l */
            energy?: components["schemas"]["Quantity"];
            /** @description Rating in l_per_100km */
            rated_consumption?: components["schemas"]["Quantity"];
            /** @description distance / modelled duration */
            average_speed_kmh?: string;
            /** @description Omitted when the model has no measured interval for this trip. */
            range?: {
                low: components["schemas"]["Quantity"];
                high: components["schemas"]["Quantity"];
                coverage_percent: number;
                /** @constant */
                kind: "trip_variation";
            };
            /** @description Only effects actually applied, in order. Effects multiply, so percentages need not sum. */
            factors?: {
                /** @enum {string} */
                code: "route_speed" | "temperature";
                /** @description Signed, 1 decimal, e.g. -8.4 or 3.0 */
                effect_percent: string;
            }[];
            inputs?: {
                /** @enum {string} */
                name: "rated_consumption" | "distance" | "duration" | "elevation" | "temperature" | "traffic" | "vehicle_mass" | "occupants";
                /** @enum {string} */
                origin: "supplied" | "assumed" | "unavailable" | "not_used";
            }[];
            limitations?: ("experimental_model" | "single_region_training_data" | "no_live_traffic" | "temperature_outside_training_range" | "temperature_not_provided" | "vehicle_specific_bias_not_covered")[];
        };
        Quantity: {
            value: string;
            unit: string;
        };
        Model: {
            id: string;
            version: string;
            /** @enum {string} */
            kind: "physics_informed_regression" | "machine_learning";
            /** @enum {string} */
            maturity: "experimental" | "validated";
            dataset_name: string;
            dataset_url: string;
            dataset_licence: string;
            /** @description Held-out vehicles, vehicle level removed. Mean absolute percentage error. */
            evaluation?: {
                /** @description Error of ignoring the route (each car's own usual figure). No rating is tested. */
                route_blind_mape_percent: string;
                model_mape_percent: string;
                held_out_trips: number;
                held_out_vehicles: number;
            };
        };
    };
    responses: never;
    parameters: never;
    requestBodies: never;
    headers: never;
    pathItems: never;
}
export type $defs = Record<string, never>;
export interface operations {
    predictConsumption: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["PredictionRequest"];
            };
        };
        responses: {
            /**
             * @description status=predicted, or status=unavailable with a reason (not an error: the client keeps
             *     the rating-based estimate).
             */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["PredictionResponse"];
                };
            };
            /** @description 422 validation_failed and the generic problems of openapi.yaml. */
            default: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/problem+json": Record<string, never>;
                };
            };
        };
    };
}
