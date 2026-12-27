import type { LookupApi } from './api/lookups';
import type { EvaluationApi } from './api/types';
import { EvaluationPage } from './features/evaluation/EvaluationPage';
import { ErrorBoundary } from './ui/ErrorBoundary';

export interface AppProps {
  /** Injected in tests; defaults to the implementation selected by VITE_API_MODE. */
  createApi?: () => Promise<EvaluationApi>;
  createLookups?: () => Promise<LookupApi>;
}

/** Application root: the route-first evaluation experience. */
export function App(props: AppProps) {
  return (
    <ErrorBoundary>
      <EvaluationPage {...props} />
    </ErrorBoundary>
  );
}
