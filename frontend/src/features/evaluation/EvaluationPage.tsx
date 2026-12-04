import { useCallback, useEffect, useRef, useState, type ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import { createEvaluationApi } from '../../api';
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
import { NO_ERRORS, mapFieldErrors, type FieldKey, type MappedErrors } from './form/fields';
import { createInitialFormState, type FormState } from './form/formState';
import { EmptyState, ResultsView } from './results/ResultsPanel';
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
  /** Serialized form at submit time; any difference marks the result as outdated. */
  snapshot: string;
}

/** A new object per request, so that repeated requests for the same target still run. */
type FocusRequest = { target: 'summary' | 'results' } | null;

export interface EvaluationPageProps {
  /** Injected in tests; defaults to the implementation selected by VITE_API_MODE. */
  createApi?: () => Promise<EvaluationApi>;
}

function snapshotOf(form: FormState): string {
  return JSON.stringify(form);
}

export function EvaluationPage({ createApi = createEvaluationApi }: EvaluationPageProps) {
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
  const summaryRef = useRef<HTMLDivElement>(null);
  const resultsHeadingRef = useRef<HTMLHeadingElement>(null);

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

  // Move focus after the DOM has updated (error summary or results heading).
  useEffect(() => {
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

  const submit = useCallback(async () => {
    const api = apiRef.current;
    if (form === null || api === null || submitting) return;
    setFailure(null);
    const built = buildRequest(form);
    if (!built.ok) {
      setErrors(mapFieldErrors(built.errors));
      setFocusRequest({ target: 'summary' });
      return;
    }
    setErrors(NO_ERRORS);
    setSubmitting(true);
    const snapshot = snapshotOf(form);
    const outcome = await api.evaluate(built.request);
    setSubmitting(false);
    switch (outcome.kind) {
      case 'ok':
        setShown({ result: outcome.result, origin: outcome.origin, snapshot });
        setFocusRequest({ target: 'results' });
        break;
      case 'validation_failed':
        setErrors(mapFieldErrors(outcome.problem.errors));
        setFocusRequest({ target: 'summary' });
        break;
      default:
        setFailure(outcome);
    }
  }, [form, submitting]);

  const versions =
    reference.status === 'ready'
      ? {
          methodology: reference.data.methodology_version,
          contract: reference.data.contract_version,
        }
      : undefined;

  let content: ReactNode;
  if (reference.status === 'loading' || (reference.status === 'ready' && form === null)) {
    content = <ReferenceSkeleton />;
  } else if (reference.status === 'failed') {
    content = (
      <ReferenceError
        outcome={reference.outcome}
        onRetry={() => {
          setReference({ status: 'loading' });
          setReferenceAttempt({});
        }}
      />
    );
  } else if (form !== null) {
    const outdated = shown !== null && shown.snapshot !== snapshotOf(form);
    content = (
      <div className="workspace">
        <div className="workspace__form card card--form">
          <h2 className="form-heading">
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
          className="workspace__results"
          aria-labelledby="results-region-label"
          aria-busy={submitting}
        >
          <span className="visually-hidden" id="results-region-label">
            <FormattedMessage id="results.region" />
          </span>
          <div className="results-panel card">
            {/* Always mounted: screen readers announce changes inside an existing live region. */}
            <p className="results__progress" role="status">
              {submitting ? (
                <>
                  <span className="spinner" aria-hidden="true" />
                  <FormattedMessage id="results.updating" />
                </>
              ) : null}
            </p>
            {shown === null ? (
              submitting ? (
                <ResultsSkeleton />
              ) : (
                <EmptyState />
              )
            ) : (
              <ResultsView
                result={shown.result}
                origin={shown.origin}
                outdated={outdated}
                headingRef={resultsHeadingRef}
              />
            )}
          </div>
        </section>
      </div>
    );
  }

  return <AppShell versions={versions}>{content}</AppShell>;
}
