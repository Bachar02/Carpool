/**
 * GENERATED FILE - DO NOT EDIT.
 * Source: contracts/openapi.yaml (via openapi-typescript).
 * Regenerate with `npm run gen:api`; `npm run gen:api -- --check` detects drift.
 */

export interface paths {
    "/v1/evaluations": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        get?: never;
        put?: never;
        /**
         * Evaluate a carpool offer
         * @description Deterministic for a given request and evaluation timestamp. Nothing is stored.
         *     Canonical examples: contracts/fixtures/evaluations/*.json
         */
        post: operations["evaluateOffer"];
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/v1/reference": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /**
         * Supported enumerations, units, currencies, bounds and methodology constants
         * @description Lets the client build forms and hints without duplicating domain tables or converting units.
         *     Static per deployment; clients may cache it for a session. Bounds expressed in input units are
         *     rounded INWARD to 2 dp (min up, max down), so any value inside the displayed bounds is accepted;
         *     the server validates against exact canonical bounds.
         */
        get: operations["getReferenceData"];
        put?: never;
        post?: never;
        delete?: never;
        options?: never;
        head?: never;
        patch?: never;
        trace?: never;
    };
    "/health": {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        /** Liveness check (unversioned, no dependencies checked) */
        get: operations["getHealth"];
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
        /**
         * @description Non-negative decimal, plain notation, up to 12 integer and 6 fraction digits. Full-string match.
         * @example 350
         * @example 6.5
         * @example 1.899
         */
        DecimalString: string;
        /** @description Output-only signed decimal. Never negative zero. */
        SignedDecimalString: string;
        /** @description Non-negative integer as a string. */
        IntegerString: string;
        /**
         * @description ISO 4217 alphabetic code from the supported table (GET /v1/reference).
         * @example EUR
         * @example USD
         * @example JPY
         */
        CurrencyCode: string;
        Money: {
            amount: components["schemas"]["DecimalString"];
            currency: components["schemas"]["CurrencyCode"];
        };
        SignedMoney: {
            amount: components["schemas"]["SignedDecimalString"];
            currency: components["schemas"]["CurrencyCode"];
        };
        /** @enum {string} */
        DistanceUnit: "km" | "mi";
        /** @enum {string} */
        ConsumptionUnit: "l_per_100km" | "km_per_l" | "mpg_us" | "mpg_imp" | "kwh_per_100km" | "wh_per_km" | "km_per_kwh" | "mi_per_kwh";
        /** @enum {string} */
        CanonicalConsumptionUnit: "l_per_100km" | "kwh_per_100km";
        /**
         * @description Unit in which energy is priced and measured.
         * @enum {string}
         */
        EnergyUnit: "l" | "gal_us" | "gal_imp" | "kwh";
        /** @enum {string} */
        CanonicalEnergyUnit: "l" | "kwh";
        /** @enum {string} */
        EnergyType: "gasoline" | "diesel" | "lpg" | "electricity";
        /**
         * @description Where the consumption figure comes from. `category_typical` is reserved for M2.
         * @enum {string}
         */
        ConsumptionBasis: "measured" | "official_rating" | "estimate";
        /** @enum {string} */
        CostSharingMethod: "equal_including_driver" | "equal_passengers_only";
        /** @enum {string} */
        ExpenseKind: "toll" | "parking" | "ferry" | "other";
        /**
         * @description Provenance of an input. In v1 the server trusts this claim (results are not stored or shared; risk R-06).
         *     `provider_id` and `retrieved_at` are required when kind = provider and forbidden otherwise.
         */
        Source: {
            /** @enum {string} */
            kind: "user_entered" | "provider";
            provider_id?: string;
            /** Format: date-time */
            retrieved_at?: string;
        };
        /** @description Distance must be greater than 0 and at most 20 000 km after conversion (calculation-spec §5.6 L1). */
        DistanceInput: {
            value: components["schemas"]["DecimalString"];
            unit: components["schemas"]["DistanceUnit"];
            source: components["schemas"]["Source"];
        };
        ConsumptionInput: {
            value: components["schemas"]["DecimalString"];
            unit: components["schemas"]["ConsumptionUnit"];
            source: components["schemas"]["Source"];
        };
        /** @description amount ≤ 10 000 000 (server-validated, calculation-spec §5.1). */
        EnergyPriceInput: {
            amount: components["schemas"]["DecimalString"];
            currency: components["schemas"]["CurrencyCode"];
            per_unit: components["schemas"]["EnergyUnit"];
            /**
             * Format: date
             * @description Date the price was observed, if known (calculation-spec §11.1).
             */
            observed_on?: string;
            source: components["schemas"]["Source"];
        };
        /** @description amount ≤ 1 000 000 000; significant decimals ≤ currency minor units. Never fuel/charging. */
        ExpenseInput: {
            kind: components["schemas"]["ExpenseKind"];
            amount: components["schemas"]["DecimalString"];
            currency: components["schemas"]["CurrencyCode"];
            source: components["schemas"]["Source"];
        };
        OccupancyInput: {
            /**
             * @description Total people in the vehicle INCLUDING the driver (2-8). Passengers = occupant_count - 1.
             *     Must be a JSON integer token (3.0 is rejected).
             */
            occupant_count: number;
            cost_sharing_method: components["schemas"]["CostSharingMethod"];
        };
        /** @description Price per passenger; amount ≤ 1 000 000 000; significant decimals ≤ currency minor units. */
        AdvertisedPriceInput: {
            amount: components["schemas"]["DecimalString"];
            currency: components["schemas"]["CurrencyCode"];
        };
        /**
         * @description Modelled road speed in km/h; each band includes its lower bound.
         * @enum {string}
         */
        SpeedBand: "under_30" | "30_to_60" | "60_to_90" | "over_90";
        /**
         * @description The route's distance per speed band, each band at most once. The total must be within 5 % of the
         *     trip distance. Used only together with `official_rating.phases` (calculation-spec §5.8).
         */
        SpeedProfile: {
            speed_band: components["schemas"]["SpeedBand"];
            distance_km: components["schemas"]["DecimalString"];
        }[];
        /**
         * @description The test procedure behind an official rating. Accepted only with consumption_basis
         *     `official_rating`. With `wltp`, the published average gap to real use is added.
         */
        OfficialRating: {
            /** @enum {string} */
            cycle: "wltp" | "epa_label";
            /** @description WLTP consumption per speed phase, in the unit of `consumption` (`wltp` only). */
            phases?: {
                low: components["schemas"]["DecimalString"];
                medium: components["schemas"]["DecimalString"];
                high: components["schemas"]["DecimalString"];
                extra_high: components["schemas"]["DecimalString"];
            };
        };
        EvaluationRequest: {
            trip: {
                distance: components["schemas"]["DistanceInput"];
                speed_profile?: components["schemas"]["SpeedProfile"];
                /**
                 * @description Whether the route uses a toll road, when the route provider says so. If true and no `toll`
                 *     expense is sent, the result warns that the total is incomplete and confidence is low.
                 */
                has_toll?: boolean;
            };
            vehicle: {
                energy_type: components["schemas"]["EnergyType"];
                consumption: components["schemas"]["ConsumptionInput"];
                consumption_basis: components["schemas"]["ConsumptionBasis"];
                official_rating?: components["schemas"]["OfficialRating"];
            };
            energy_price: components["schemas"]["EnergyPriceInput"];
            /** @default [] */
            additional_expenses?: components["schemas"]["ExpenseInput"][];
            occupancy: components["schemas"]["OccupancyInput"];
            advertised_price?: components["schemas"]["AdvertisedPriceInput"];
        };
        EvaluationResult: {
            /** @example 1.1.0 */
            contract_version: string;
            /** @example 1.1.0 */
            methodology_version: string;
            /**
             * Format: date-time
             * @description RFC 3339 UTC, whole seconds, 'Z' suffix (calculation-spec §11.1).
             */
            evaluated_at: string;
            /** @description Currency of all estimate values (the energy-price currency). */
            currency: components["schemas"]["CurrencyCode"];
            inputs_used: components["schemas"]["InputsUsed"];
            calculation: components["schemas"]["CalculationDetail"];
            estimate: components["schemas"]["PresentedEstimate"];
            comparison: components["schemas"]["Comparison"];
            confidence: components["schemas"]["Confidence"];
            /** @description Ordered as calculation-spec §11.2. */
            assumptions: components["schemas"]["AssumptionNote"][];
            limitations: components["schemas"]["LimitationNote"][];
            warnings: components["schemas"]["WarningNote"][];
        };
        /** @description Echo of the inputs as accepted (strings exactly as sent), plus the derived divisor. */
        InputsUsed: {
            distance: components["schemas"]["DistanceInput"];
            consumption: components["schemas"]["ConsumptionInput"];
            consumption_basis: components["schemas"]["ConsumptionBasis"];
            energy_type: components["schemas"]["EnergyType"];
            energy_price: components["schemas"]["EnergyPriceInput"];
            additional_expenses: components["schemas"]["ExpenseInput"][];
            occupancy: {
                occupant_count: number;
                cost_sharing_method: components["schemas"]["CostSharingMethod"];
                cost_sharing_divisor: number;
            };
            advertised_price?: components["schemas"]["AdvertisedPriceInput"];
            official_rating?: components["schemas"]["OfficialRating"];
            speed_profile?: components["schemas"]["SpeedProfile"];
            has_toll?: boolean;
        };
        /**
         * @description Detail values for transparency (calculation-spec §9.1): money at currency minor units, quantities at
         *     2 dp, canonical price at 6 dp, each rounded half away from zero from exact values. Parts may not sum exactly.
         */
        CalculationDetail: {
            distance: {
                value: components["schemas"]["DecimalString"];
                /** @constant */
                unit: "km";
            };
            /** @description The consumption used, after any correction of the official rating. */
            consumption_canonical: {
                value: components["schemas"]["DecimalString"];
                unit: components["schemas"]["CanonicalConsumptionUnit"];
            };
            energy_quantity: {
                value: components["schemas"]["DecimalString"];
                unit: components["schemas"]["CanonicalEnergyUnit"];
            };
            energy_quantity_in_price_unit: {
                value: components["schemas"]["DecimalString"];
                unit: components["schemas"]["EnergyUnit"];
            };
            energy_price_canonical: {
                amount: components["schemas"]["DecimalString"];
                currency: components["schemas"]["CurrencyCode"];
                per_unit: components["schemas"]["CanonicalEnergyUnit"];
            };
            energy_cost: components["schemas"]["Money"];
            additional_expenses_total: components["schemas"]["Money"];
            trip_expenses: components["schemas"]["Money"];
            suggested_contribution_per_passenger: components["schemas"]["Money"];
            /**
             * @description In calculation-spec §6 order. Nine steps are always present; `route_rating` and
             *     `real_world_adjustment` appear after `consumption_to_canonical` only when applied.
             */
            steps: (components["schemas"]["StepDistanceToKm"] | components["schemas"]["StepConsumptionToCanonical"] | components["schemas"]["StepRouteRating"] | components["schemas"]["StepRealWorldAdjustment"] | components["schemas"]["StepEnergyQuantity"] | components["schemas"]["StepEnergyPriceToCanonical"] | components["schemas"]["StepEnergyCost"] | components["schemas"]["StepAdditionalExpensesTotal"] | components["schemas"]["StepTripExpenses"] | components["schemas"]["StepContributionPerPassenger"] | components["schemas"]["StepConsumptionBand"])[];
        };
        StepDistanceToKm: {
            /** @constant */
            formula_id: "distance_to_km";
            params: {
                input_value: components["schemas"]["DecimalString"];
                input_unit: components["schemas"]["DistanceUnit"];
                distance_km: components["schemas"]["DecimalString"];
            };
        };
        StepConsumptionToCanonical: {
            /** @constant */
            formula_id: "consumption_to_canonical";
            params: {
                input_value: components["schemas"]["DecimalString"];
                input_unit: components["schemas"]["ConsumptionUnit"];
                canonical_value: components["schemas"]["DecimalString"];
                canonical_unit: components["schemas"]["CanonicalConsumptionUnit"];
            };
        };
        StepRouteRating: {
            /** @constant */
            formula_id: "route_rating";
            params: {
                rated_value: components["schemas"]["DecimalString"];
                route_value: components["schemas"]["DecimalString"];
                unit: components["schemas"]["CanonicalConsumptionUnit"];
                low_share_percent: components["schemas"]["DecimalString"];
                medium_share_percent: components["schemas"]["DecimalString"];
                high_share_percent: components["schemas"]["DecimalString"];
                extra_high_share_percent: components["schemas"]["DecimalString"];
            };
        };
        StepRealWorldAdjustment: {
            /** @constant */
            formula_id: "real_world_adjustment";
            params: {
                /** @enum {string} */
                cycle: "wltp" | "epa_label";
                input_value: components["schemas"]["DecimalString"];
                gap_percent: components["schemas"]["DecimalString"];
                adjusted_value: components["schemas"]["DecimalString"];
                unit: components["schemas"]["CanonicalConsumptionUnit"];
            };
        };
        StepEnergyQuantity: {
            /** @constant */
            formula_id: "energy_quantity";
            params: {
                distance_km: components["schemas"]["DecimalString"];
                consumption: components["schemas"]["DecimalString"];
                consumption_unit: components["schemas"]["CanonicalConsumptionUnit"];
                energy_quantity: components["schemas"]["DecimalString"];
                energy_unit: components["schemas"]["CanonicalEnergyUnit"];
            };
        };
        StepEnergyPriceToCanonical: {
            /** @constant */
            formula_id: "energy_price_to_canonical";
            params: {
                input_amount: components["schemas"]["DecimalString"];
                input_per_unit: components["schemas"]["EnergyUnit"];
                canonical_amount: components["schemas"]["DecimalString"];
                canonical_per_unit: components["schemas"]["CanonicalEnergyUnit"];
                currency: components["schemas"]["CurrencyCode"];
            };
        };
        StepEnergyCost: {
            /** @constant */
            formula_id: "energy_cost";
            params: {
                energy_quantity: components["schemas"]["DecimalString"];
                energy_unit: components["schemas"]["CanonicalEnergyUnit"];
                unit_price: components["schemas"]["DecimalString"];
                energy_cost: components["schemas"]["DecimalString"];
                currency: components["schemas"]["CurrencyCode"];
            };
        };
        StepAdditionalExpensesTotal: {
            /** @constant */
            formula_id: "additional_expenses_total";
            params: {
                item_count: components["schemas"]["IntegerString"];
                total: components["schemas"]["DecimalString"];
                currency: components["schemas"]["CurrencyCode"];
            };
        };
        StepTripExpenses: {
            /** @constant */
            formula_id: "trip_expenses";
            params: {
                energy_cost: components["schemas"]["DecimalString"];
                additional_expenses_total: components["schemas"]["DecimalString"];
                trip_expenses: components["schemas"]["DecimalString"];
                currency: components["schemas"]["CurrencyCode"];
            };
        };
        StepContributionPerPassenger: {
            /** @constant */
            formula_id: "contribution_per_passenger";
            params: {
                trip_expenses: components["schemas"]["DecimalString"];
                divisor: components["schemas"]["IntegerString"];
                contribution: components["schemas"]["DecimalString"];
                currency: components["schemas"]["CurrencyCode"];
            };
        };
        StepConsumptionBand: {
            /** @constant */
            formula_id: "consumption_band";
            params: components["schemas"]["BandParams"];
        };
        BandParams: {
            basis: components["schemas"]["ConsumptionBasis"];
            lower_pct: components["schemas"]["IntegerString"];
            upper_pct: components["schemas"]["IntegerString"];
        };
        /**
         * @description Headline range (calculation-spec §9.2). low/point/high/step are written with exactly
         *     max(0, -log10(step)) decimal places. `currency` always equals EvaluationResult.currency.
         */
        PresentedRange: {
            low: components["schemas"]["DecimalString"];
            point: components["schemas"]["DecimalString"];
            high: components["schemas"]["DecimalString"];
            step: components["schemas"]["DecimalString"];
            currency: components["schemas"]["CurrencyCode"];
        };
        PresentedEstimate: {
            energy_cost: components["schemas"]["PresentedRange"];
            trip_expenses: components["schemas"]["PresentedRange"];
            suggested_contribution: components["schemas"]["PresentedRange"];
            range_basis: {
                /** @constant */
                source: "consumption_basis";
                basis: components["schemas"]["ConsumptionBasis"];
                lower_pct: components["schemas"]["IntegerString"];
                upper_pct: components["schemas"]["IntegerString"];
            };
            /**
             * @description Presented contribution for occupant_count 2..8 (INCLUDING the driver), ascending, under the
             *     request's sharing method (calculation-spec §8).
             */
            contribution_by_occupant_count: {
                occupant_count: number;
                cost_sharing_divisor: number;
                suggested_contribution: components["schemas"]["PresentedRange"];
            }[];
        };
        Comparison: {
            /** @enum {string} */
            status: "compared" | "not_comparable" | "not_requested";
            /** @enum {string} */
            reason?: "currency_mismatch";
            advertised_price?: components["schemas"]["AdvertisedPriceInput"];
            /**
             * @description Against the presented contribution range, inclusive bounds.
             * @enum {string}
             */
            position?: "below_range" | "within_range" | "above_range";
            /** @description Detail-only (calculation-spec §10.2). advertised − exact contribution; never the headline. */
            difference_from_point?: components["schemas"]["SignedMoney"];
            /**
             * @description Positions on one axis from 0 to 100 % for drawing the comparison (calculation-spec §10.4).
             *     Left out when the range and the advertised price are all zero.
             */
            scale?: {
                low_percent: components["schemas"]["DecimalString"];
                point_percent: components["schemas"]["DecimalString"];
                high_percent: components["schemas"]["DecimalString"];
                advertised_percent: components["schemas"]["DecimalString"];
            };
        } & ({
            /** @constant */
            status: "compared";
        } | {
            /** @constant */
            status: "not_comparable";
        } | {
            /** @constant */
            status: "not_requested";
        });
        Confidence: {
            /**
             * @description Reliability of inputs; not a statistical probability.
             * @enum {string}
             */
            level: "high" | "medium" | "low";
            /** @description Base factor first, then caps in calculation-spec §11.1 order. */
            factors: ("consumption_measured" | "consumption_official_rating" | "consumption_estimate" | "consumption_outside_typical_range" | "energy_price_stale" | "toll_not_included")[];
        };
        NoteWithoutParams: {
            code: string;
        };
        AssumptionNote: {
            /** @constant */
            code: "cost_sharing_method";
            params: {
                method: components["schemas"]["CostSharingMethod"];
                divisor: components["schemas"]["IntegerString"];
            };
        } | {
            /** @constant */
            code: "consumption_band";
            params: components["schemas"]["BandParams"];
        } | (components["schemas"]["NoteWithoutParams"] & {
            /** @enum {unknown} */
            code?: "advertised_price_per_passenger" | "distance_as_provided" | "energy_price_as_provided" | "energy_price_date_unknown" | "consumption_constant_conditions" | "official_rating_may_understate" | "route_speed_matched" | "rating_already_adjusted" | "ev_charging_losses_may_be_excluded";
        }) | {
            /** @constant */
            code: "real_world_gap_applied";
            params: {
                gap_percent: components["schemas"]["DecimalString"];
            };
        };
        LimitationNote: {
            /** @constant */
            code: "no_currency_conversion";
            params: {
                estimate_currency: components["schemas"]["CurrencyCode"];
                advertised_currency: components["schemas"]["CurrencyCode"];
            };
        } | (components["schemas"]["NoteWithoutParams"] & {
            /** @enum {unknown} */
            code?: "excludes_vehicle_operating_costs" | "no_tolls_included";
        });
        WarningNote: {
            /** @constant */
            code: "consumption_outside_typical_range";
            params: components["schemas"]["TypicalRangeParams"];
        } | {
            /** @constant */
            code: "official_rating_below_typical_range";
            params: components["schemas"]["TypicalRangeParams"];
        } | {
            /** @constant */
            code: "energy_price_stale";
            params: {
                /** Format: date */
                observed_on: string;
                age_days: components["schemas"]["IntegerString"];
            };
        } | (components["schemas"]["NoteWithoutParams"] & {
            /** @enum {unknown} */
            code?: "energy_price_zero" | "toll_on_route_not_included";
        });
        /** @description Typical range in the user's input consumption unit (min < max, exactly 2 dp, rounded inward). */
        TypicalRangeParams: {
            typical_min: components["schemas"]["DecimalString"];
            typical_max: components["schemas"]["DecimalString"];
            unit: components["schemas"]["ConsumptionUnit"];
        };
        ReferenceData: {
            contract_version: string;
            methodology_version: string;
            energy_types: {
                energy_type: components["schemas"]["EnergyType"];
                consumption_units: components["schemas"]["ConsumptionUnit"][];
                price_units: components["schemas"]["EnergyUnit"][];
            }[];
            currencies: {
                code: components["schemas"]["CurrencyCode"];
                minor_units: number;
            }[];
            /** @description Hard and typical bounds in each input unit, rounded inward and written with exactly 2 dp. */
            consumption_units: {
                unit: components["schemas"]["ConsumptionUnit"];
                hard_min: components["schemas"]["DecimalString"];
                hard_max: components["schemas"]["DecimalString"];
                typical_min: components["schemas"]["DecimalString"];
                typical_max: components["schemas"]["DecimalString"];
            }[];
            consumption_bases: {
                basis: components["schemas"]["ConsumptionBasis"];
                lower_pct: components["schemas"]["IntegerString"];
                upper_pct: components["schemas"]["IntegerString"];
                /** @enum {string} */
                base_confidence: "high" | "medium" | "low";
            }[];
            /** @description Distance must be greater than 0 and at most max_distance_km. */
            bounds: {
                max_distance_km: components["schemas"]["DecimalString"];
                /** @description Including the driver */
                occupant_count_min: number;
                /** @description Including the driver */
                occupant_count_max: number;
                max_additional_expenses: number;
                max_energy_price: components["schemas"]["DecimalString"];
                max_expense_amount: components["schemas"]["DecimalString"];
                max_advertised_price: components["schemas"]["DecimalString"];
            };
            stale_price_threshold_days: number;
            /** @description UI pre-selections approved by the product owner. The API itself never applies them. */
            defaults: {
                cost_sharing_method: components["schemas"]["CostSharingMethod"];
            };
        };
        /** @description RFC 9457 problem details with project extensions. */
        Problem: {
            /** @example about:blank */
            type: string;
            title: string;
            status: number;
            /** @description Developer-facing English text. Never echoes submitted values or secrets. */
            detail?: string;
            /** @enum {string} */
            code: "malformed_request" | "payload_too_large" | "unsupported_media_type" | "validation_failed" | "rate_limited" | "not_found" | "method_not_allowed" | "internal_error";
            /** @description Present for validation_failed. Order not significant; at most one error per pointer. */
            errors?: {
                /** @description RFC 6901 JSON Pointer into the request body, e.g. /additional_expenses/0/currency */
                pointer: string;
                /** @enum {string} */
                code: "required" | "unknown_field" | "invalid_type" | "invalid_decimal" | "value_out_of_range" | "too_many_decimal_places" | "too_many_items" | "unknown_currency" | "currency_mismatch" | "unit_incompatible_with_energy_type" | "unsupported_value" | "date_in_future";
                params?: {
                    [key: string]: string;
                };
            }[];
        };
    };
    responses: {
        /** @description Body is not valid JSON or not an object (code `malformed_request`) */
        MalformedRequest: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": components["schemas"]["Problem"];
            };
        };
        /** @description Body exceeds 16 KiB, enforced while reading, including chunked bodies (code `payload_too_large`) */
        PayloadTooLarge: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": components["schemas"]["Problem"];
            };
        };
        /** @description Content-Type is not application/json (code `unsupported_media_type`) */
        UnsupportedMediaType: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": components["schemas"]["Problem"];
            };
        };
        /** @description One or more fields are invalid (code `validation_failed`); see `errors` and calculation-spec §5.4 */
        ValidationFailed: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": components["schemas"]["Problem"];
            };
        };
        /** @description Too many requests (code `rate_limited`) */
        RateLimited: {
            headers: {
                "Retry-After"?: number;
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": components["schemas"]["Problem"];
            };
        };
        /** @description Unexpected server error (code `internal_error`); never includes stack traces or inputs */
        InternalError: {
            headers: {
                [name: string]: unknown;
            };
            content: {
                "application/problem+json": components["schemas"]["Problem"];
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
    evaluateOffer: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody: {
            content: {
                "application/json": components["schemas"]["EvaluationRequest"];
            };
        };
        responses: {
            /** @description Evaluation result */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["EvaluationResult"];
                };
            };
            400: components["responses"]["MalformedRequest"];
            413: components["responses"]["PayloadTooLarge"];
            415: components["responses"]["UnsupportedMediaType"];
            422: components["responses"]["ValidationFailed"];
            429: components["responses"]["RateLimited"];
            500: components["responses"]["InternalError"];
        };
    };
    getReferenceData: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Reference data */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": components["schemas"]["ReferenceData"];
                };
            };
            429: components["responses"]["RateLimited"];
            500: components["responses"]["InternalError"];
        };
    };
    getHealth: {
        parameters: {
            query?: never;
            header?: never;
            path?: never;
            cookie?: never;
        };
        requestBody?: never;
        responses: {
            /** @description Service is running */
            200: {
                headers: {
                    [name: string]: unknown;
                };
                content: {
                    "application/json": {
                        /** @constant */
                        status: "ok";
                    };
                };
            };
        };
    };
}
