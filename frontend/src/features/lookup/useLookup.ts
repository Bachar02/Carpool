import { useCallback, useEffect, useEffectEvent, useState } from 'react';
import type { LookupFailureReason, LookupOutcome } from '../../api/lookups';

export type LookupState<T> =
  | { status: 'idle' }
  | { status: 'loading' }
  | { status: 'ok'; data: T }
  | { status: 'failed'; reason: LookupFailureReason };

/**
 * One lookup per `key` (null: nothing to look up), optionally debounced. Changing the key aborts
 * the pending request, and a late answer for an old key is never shown.
 */
export function useLookup<T>(
  key: string | null,
  run: (signal: AbortSignal) => Promise<LookupOutcome<T>>,
  delayMs = 0,
): LookupState<T> & { retry: () => void } {
  const [attempt, setAttempt] = useState<object>({});
  const [settled, setSettled] = useState<{
    key: string;
    attempt: object;
    state: LookupState<T>;
  } | null>(null);
  const execute = useEffectEvent(run);

  useEffect(() => {
    if (key === null) return;
    const controller = new AbortController();
    const start = () => {
      void execute(controller.signal)
        .catch((): LookupOutcome<T> => ({ kind: 'failed', reason: 'unavailable' }))
        .then((outcome) => {
          if (controller.signal.aborted || outcome.kind === 'aborted') return;
          const state: LookupState<T> =
            outcome.kind === 'ok'
              ? { status: 'ok', data: outcome.data }
              : { status: 'failed', reason: outcome.reason };
          setSettled({ key, attempt, state });
        });
    };
    const timer = setTimeout(start, delayMs);
    return () => {
      clearTimeout(timer);
      controller.abort();
    };
  }, [key, attempt, delayMs]);

  const retry = useCallback(() => {
    setAttempt({});
  }, []);

  if (key === null) return { status: 'idle', retry };
  if (settled?.key !== key || settled.attempt !== attempt) return { status: 'loading', retry };
  return { ...settled.state, retry };
}
