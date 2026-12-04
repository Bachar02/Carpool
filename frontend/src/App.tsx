import type { EvaluationApi } from './api/types';
import { EvaluationPage } from './features/evaluation/EvaluationPage';

export interface AppProps {
  /** Injected in tests; defaults to the implementation selected by VITE_API_MODE. */
  createApi?: () => Promise<EvaluationApi>;
}

/** Application root: the evaluation experience (UI preview, early M3). */
export function App({ createApi }: AppProps) {
  return createApi === undefined ? <EvaluationPage /> : <EvaluationPage createApi={createApi} />;
}
