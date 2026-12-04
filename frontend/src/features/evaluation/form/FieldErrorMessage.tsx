import { FormattedMessage } from 'react-intl';
import type { FieldError } from '../../../api/types';
import { FIELD_ERROR_MESSAGES } from '../presentation/messageIds';
import { useFormat } from '../presentation/useFormat';

/**
 * The message for one field error. Server `params` are optional strings with no fixed keys in the
 * contract; `min`/`max` are used when present (formatted exactly, never parsed).
 */
export function FieldErrorMessage({
  error,
  choice = false,
}: {
  error: FieldError;
  choice?: boolean;
}) {
  const fmt = useFormat();
  if (error.code === 'required' && choice) {
    return <FormattedMessage id="fieldError.required.choice" />;
  }
  if (error.code === 'value_out_of_range' && error.params !== undefined) {
    const { min, max } = error.params;
    if (min !== undefined && max !== undefined) {
      return (
        <FormattedMessage
          id="fieldError.value_out_of_range.between"
          values={{ min: fmt.decimal(min), max: fmt.decimal(max) }}
        />
      );
    }
    if (min !== undefined) {
      return (
        <FormattedMessage
          id="fieldError.value_out_of_range.min"
          values={{ min: fmt.decimal(min) }}
        />
      );
    }
    if (max !== undefined) {
      return (
        <FormattedMessage
          id="fieldError.value_out_of_range.max"
          values={{ max: fmt.decimal(max) }}
        />
      );
    }
  }
  return <FormattedMessage id={FIELD_ERROR_MESSAGES[error.code]} />;
}
