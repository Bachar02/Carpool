import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import { createEvaluationApi, createLookupApi } from '../../api';
import type { LookupApi } from '../../api/lookups';
import type {
  ApiOrigin,
  EvaluateOutcome,
  EvaluationApi,
  EvaluationResult,
  ReferenceData,
  ReferenceOutcome,
} from '../../api/types';
import { AppShell } from '../../ui/AppShell';
import { prefersReducedMotion, scrollIntoViewIfSupported } from '../../ui/dom';
import { buildRequest } from './form/buildRequest';
import { EvaluationForm } from './form/EvaluationForm';
import {
  NO_ERRORS,
  fieldDomId,
  mapFieldErrors,
  type FieldKey,
  type MappedErrors,
} from './form/fields';
import { createInitialFormState, type FormState } from './form/formState';
import { clearReferencePrice, type ProviderSource } from './form/formState';
import { HowItWorks } from './HowItWorks';
import type { TripContext } from './results/JourneySection';
import { ResultsView } from './results/ResultsPanel';
import { JourneySearch, NO_PLACE, type Journey } from '../journey/JourneySearch';
import { RouteStep } from '../journey/RouteStep';
import { planPrediction, type PredictionPlan } from '../prediction/plan';
import { RouteAdjustedPanel } from '../prediction/RouteAdjustedPanel';
import { useRouteAdjusted, type RouteAdjustedState } from '../prediction/useRouteAdjusted';
import { useLookup } from '../lookup/useLookup';
import { NO_VEHICLE, type VehicleSelection } from '../vehicle/VehiclePicker';
import { ReferenceError, ReferenceSkeleton, ResultsSkeleton, SubmissionAlert } from './states';

type ReferenceState =
  | { status: 'loading' }
  | { status: 'failed'; outcome: Exclude<ReferenceOutcome, { kind: 'ok' }> }
  | { status: 'ready'; data: ReferenceData };

/** Outcomes shown as an alert next to the submit button (everything except ok and 422). */
export type SubmissionFailure = Exclude<
  EvaluateOutcome,
  { kind: 'ok' } | { kind: 'validation_failed' }
>;

interface ShownResult {
  result: EvaluationResult;
  origin: ApiOrigin;
  /** Serialized inputs at submit time; any difference marks the result as outdated. */
  snapshot: string;
  context: TripContext;
  /** What to ask the prediction service about this submission. */
  prediction: PredictionPlan;
}

/** A new object per request, so that repeated requests for the same target still run. */
type FocusRequest = { target: 'summary' | 'results' | 'distance' } | null;

export interface EvaluationPageProps {
  /** Injected in tests; defaults to the implementation selected by VITE_API_MODE. */
  createApi?: () => Promise<EvaluationApi>;
  createLookups?: () => Promise<LookupApi>;
}

function snapshotOf(form: FormState, context: TripContext): string {
  return JSON.stringify([form, context]);
}

export function EvaluationPage({
  createApi = createEvaluationApi,
  createLookups = createLookupApi,
}: EvaluationPageProps) {
  const apiRef = useRef<EvaluationApi | null>(null);
  const [reference, setReference] = useState<ReferenceState>({ status: 'loading' });
  const [form, setForm] = useState<FormState | null>(null);
  const [errors, setErrors] = useState<MappedErrors>(NO_ERRORS);
  const [submitting, setSubmitting] = useState(false);
  const [failure, setFailure] = useState<SubmissionFailure | null>(null);
  const [shown, setShown] = useState<ShownResult | null>(null);
  const [focusRequest, setFocusRequest] = useState<FocusRequest>(null);
  /** A new object triggers a reload of the reference data. */
  const [referenceAttempt, setReferenceAttempt] = useState<object>({});
  const [lookups, setLookups] = useState<LookupApi | null>(null);
  const [journey, setJourney] = useState<Journey>({ origin: NO_PLACE, destination: NO_PLACE });
  const [routeId, setRouteId] = useState<string | null>(null);
  /** The user types the distance instead of using a route. */
  const [manual, setManual] = useState(false);
  /** True once there is something to fill in: both places chosen, or manual distance. */
  const [started, setStarted] = useState(false);
  const [vehicle, setVehicle] = useState<VehicleSelection>(NO_VEHICLE);
  const summaryRef = useRef<HTMLDivElement>(null);
  const resultsHeadingRef = useRef<HTMLHeadingElement>(null);
  const routeAdjusted = useRouteAdjusted(lookups, apiRef, shown?.prediction);

  // Load the reference data (and create the API) on start and on every retry.
  useEffect(() => {
    const run = { active: true };
    void (async () => {
      apiRef.current ??= await createApi();
      const outcome = await apiRef.current.getReference();
      if (!run.active) return;
      if (outcome.kind === 'ok') {
        setReference({ status: 'ready', data: outcome.data });
        setForm((current) => current ?? createInitialFormState(outcome.data));
      } else {
        setReference({ status: 'failed', outcome });
      }
    })();
    return () => {
      run.active = false;
    };
  }, [createApi, referenceAttempt]);

  useEffect(() => {
    const run = { active: true };
    void createLookups().then((api) => {
      if (run.active) setLookups(api);
    });
    return () => {
      run.active = false;
    };
  }, [createLookups]);

  const from = journey.origin.place;
  const to = journey.destination.place;
  const routes = useLookup(
    lookups === null || from === null || to === null
      ? null
      : JSON.stringify([from.location, to.location]),
    (signal) =>
      lookups === null || from === null || to === null
        ? Promise.resolve({ kind: 'aborted' } as const)
        : lookups.findRoutes(from.location, to.location, signal),
  );
  const routeList = routes.status === 'ok' ? routes.data.routes : [];
  const route = routeList.find((candidate) => candidate.id === routeId) ?? routeList[0];

  /** The selected route's distance, copied as the exact string, with its provenance. */
  const routeDistance =
    routes.status === 'ok' && route !== undefined
      ? {
          distanceValue: route.distance.value,
          distanceUnit: route.distance.unit,
          distanceSource: { kind: 'provider', ...routes.data.provenance } satisfies ProviderSource,
        }
      : { distanceValue: '', distanceUnit: 'km' as const, distanceSource: undefined };

  /** What is sent: the typed form, with the route's distance unless entered manually. */
  const effective: FormState | null =
    form === null ? null : manual ? form : { ...form, ...routeDistance };
  const usesRoute = effective?.distanceSource !== undefined;
  const context: TripContext = {
    route: usesRoute ? route : undefined,
    origin: usesRoute ? from?.label : undefined,
    destination: usesRoute ? to?.label : undefined,
    vehicle:
      vehicle.variant === null
        ? undefined
        : `${vehicle.make} ${vehicle.model}, ${vehicle.variant.label}`,
    ownFigures: vehicle.variant !== null && form?.consumptionSource === undefined,
    powertrain: vehicle.variant?.powertrain,
    priceReference: form?.priceReference,
  };

  const startManual = () => {
    // Start from the route's figure, if any: still the provider's until edited.
    if (!manual && route !== undefined) {
      setForm((current) => (current === null ? current : { ...current, ...routeDistance }));
    }
    setManual(true);
    setStarted(true);
    // The field appears with this render.
    setFocusRequest({ target: 'distance' });
  };

  const onJourney = (next: Journey) => {
    const changed =
      next.origin.place !== journey.origin.place ||
      next.destination.place !== journey.destination.place;
    setJourney(next);
    if (!changed) return;
    setRouteId(null);
    setForm((current) => {
      if (current === null) return current;
      // A looked-up distance and a country's price do not survive another journey.
      const distance =
        current.distanceSource === undefined
          ? current
          : { ...current, distanceValue: '', distanceSource: undefined };
      return next.origin.place?.country_code === journey.origin.place?.country_code
        ? distance
        : clearReferencePrice(distance);
    });
    if (next.origin.place !== null && next.destination.place !== null) {
      setManual(false);
      setStarted(true);
    }
  };

  // Move focus after the DOM has updated (error summary or results heading).
  useEffect(() => {
    if (focusRequest?.target === 'distance') {
      document.getElementById(fieldDomId('distanceValue'))?.focus();
    }
    if (focusRequest?.target === 'summary' && summaryRef.current !== null) {
      summaryRef.current.focus();
      scrollIntoViewIfSupported(summaryRef.current, { block: 'start' });
    }
    if (focusRequest?.target === 'results' && resultsHeadingRef.current !== null) {
      const heading = resultsHeadingRef.current;
      heading.focus({ preventScroll: true });
      // In both layouts: on wide screens the sticky results panel is pinned to the bottom of the
      // grid when the page is scrolled down to the submit button, which hides its headline under
      // the header. CSS scroll-margin keeps the heading clear of the sticky header.
      scrollIntoViewIfSupported(heading, {
        block: 'start',
        behavior: prefersReducedMotion() ? 'auto' : 'smooth',
      });
    }
  }, [focusRequest]);

  const onEdit = useCallback(
    (update: (current: FormState) => FormState, touched: readonly FieldKey[]) => {
      setForm((current) => (current === null ? current : update(current)));
      if (touched.length > 0) {
        setErrors((current) => {
          if (!touched.some((key) => key in current.byField)) return current;
          const byField: MappedErrors['byField'] = Object.fromEntries(
            Object.entries(current.byField).filter(
              ([key]) => !(touched as readonly string[]).includes(key),
            ),
          );
          return {
            byField,
            unmapped: current.unmapped,
            ordered: current.ordered.filter(
              (entry) => entry.key === undefined || !touched.includes(entry.key),
            ),
          };
        });
      }
    },
    [],
  );

  const submit = async () => {
    const api = apiRef.current;
    if (effective === null || api === null || submitting) return;
    setFailure(null);
    const built = buildRequest(effective);
    if (!built.ok) {
      setErrors(mapFieldErrors(built.errors));
      setFocusRequest({ target: 'summary' });
      return;
    }
    setErrors(NO_ERRORS);
    setSubmitting(true);
    const snapshot = snapshotOf(effective, context);
    const prediction = planPrediction({
      request: built.request,
      route: manual ? undefined : context.route,
      vehicle,
      form: effective,
    });
    const outcome = await api.evaluate(built.request);
    setSubmitting(false);
    switch (outcome.kind) {
      case 'ok':
        setShown({ result: outcome.result, origin: outcome.origin, snapshot, context, prediction });
        setFocusRequest({ target: 'results' });
        break;
      case 'validation_failed':
        setErrors(mapFieldErrors(outcome.problem.errors));
        setFocusRequest({ target: 'summary' });
        break;
      default:
        setFailure(outcome);
    }
  };

  const versions =
    reference.status === 'ready'
      ? {
          methodology: reference.data.methodology_version,
          contract: reference.data.contract_version,
        }
      : undefined;

  let details: ReactNode;
  if (reference.status === 'failed') {
    details = (
      <ReferenceError
        outcome={reference.outcome}
        onRetry={() => {
          setReference({ status: 'loading' });
          setReferenceAttempt({});
        }}
      />
    );
  } else if (!started) {
    details = <HowItWorks />;
  } else if (reference.status === 'loading' || form === null || effective === null) {
    details = <ReferenceSkeleton />;
  } else {
    const outdated = shown !== null && shown.snapshot !== snapshotOf(effective, context);
    details = (
      <>
        <div className="card card--form">
          <h2 className="card__title">
            <FormattedMessage id="form.heading" />
          </h2>
          <EvaluationForm
            reference={reference.data}
            form={form}
            onEdit={onEdit}
            errors={errors}
            errorSummaryRef={summaryRef}
            onSubmit={() => {
              void submit();
            }}
            submitting={submitting}
            hasResult={shown !== null}
            lookups={lookups}
            trip={{
              manual,
              route,
              onManual: startManual,
              onDistanceChange: (patch) => {
                onEdit(
                  (current) => ({ ...current, ...patch, distanceSource: undefined }),
                  ['distanceValue', 'distanceUnit'],
                );
              },
            }}
            country={from?.country_code}
            vehicle={vehicle}
            onVehicle={setVehicle}
            status={
              failure === null ? null : (
                <SubmissionAlert
                  failure={failure}
                  onRetry={() => {
                    void submit();
                  }}
                />
              )
            }
          />
        </div>
        <section
          className="results-region"
          aria-labelledby="results-region-label"
          aria-busy={submitting}
        >
          <span className="visually-hidden" id="results-region-label">
            <FormattedMessage id="results.region" />
          </span>
          <div className={`results-panel${shown === null && !submitting ? '' : ' card'}`}>
            {/* Always mounted: screen readers announce changes inside an existing live region. */}
            <p className="results__progress" role="status">
              {submitting ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  <FormattedMessage id="results.updating" />
                </>
              ) : (
                <PredictionAnnouncement state={routeAdjusted} />
              )}
            </p>
            {shown === null ? (
              submitting ? (
                <ResultsSkeleton />
              ) : null
            ) : (
              <ResultsView
                result={shown.result}
                origin={shown.origin}
                context={shown.context}
                outdated={outdated}
                headingRef={resultsHeadingRef}
                routeAdjusted={<RouteAdjustedPanel plan={shown.prediction} state={routeAdjusted} />}
              />
            )}
          </div>
        </section>
      </>
    );
  }

  return (
    <AppShell
      versions={versions}
      started={started}
      search={
        <JourneySearch
          api={lookups}
          journey={journey}
          onChange={onJourney}
          onManual={startManual}
        />
      }
    >
      <RouteStep
        routes={routes}
        selected={route}
        manual={manual}
        onSelect={(id) => {
          setRouteId(id);
          setManual(false);
        }}
        onManual={startManual}
      />
      {details}
    </AppShell>
  );
}

/**
 * Announces the arrival of the route-adjusted estimate (or that there is none) through the
 * always-mounted results status region; the panel itself appears later than the main result.
 */
function PredictionAnnouncement({ state }: { state: RouteAdjustedState }) {
  if (state.status !== 'ok') return null;
  return (
    <span className="visually-hidden">
      <FormattedMessage
        id={
          state.data.prediction.status === 'predicted'
            ? 'prediction.announce.ready'
            : 'prediction.announce.unavailable'
        }
      />
    </span>
  );
}
