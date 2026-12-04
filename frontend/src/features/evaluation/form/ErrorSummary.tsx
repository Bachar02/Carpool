import type { Ref } from 'react';
import { FormattedMessage } from 'react-intl';
import { FieldErrorMessage } from './FieldErrorMessage';
import { fieldDomId, type FieldKey, type MappedErrors } from './fields';
import { EXPENSE_ROW_NUMBERS } from './formState';
import { scrollIntoViewIfSupported } from '../../../ui/dom';

const CHOICE_FIELDS: ReadonlySet<FieldKey> = new Set([
  'energyType',
  'consumptionBasis',
  'priceCurrency',
  'occupantCount',
  'costSharingMethod',
]);

const EXPENSE_FIELD = /^expense\.(0|[1-9][0-9]*)\.(kind|amount)$/;

/** Row number shown to the user for an expense index string, looked up (never computed). */
function rowNumber(index: string): string | undefined {
  const position = EXPENSE_ROW_NUMBERS.findIndex(
    (_number, candidate) => String(candidate) === index,
  );
  return position === -1 ? undefined : EXPENSE_ROW_NUMBERS[position];
}

export function FieldName({ fieldKey }: { fieldKey: FieldKey | undefined }) {
  if (fieldKey === undefined) return <FormattedMessage id="errors.summary.unmappedField" />;
  const expense = EXPENSE_FIELD.exec(fieldKey);
  if (expense !== null) {
    const number = rowNumber(expense[1] ?? '');
    const isKind = expense[2] === 'kind';
    if (number === undefined) {
      return (
        <FormattedMessage
          id={isKind ? 'field.expenseKindUnnumbered' : 'field.expenseAmountUnnumbered'}
        />
      );
    }
    return (
      <FormattedMessage
        id={isKind ? 'field.expenseKind' : 'field.expenseAmount'}
        values={{ number }}
      />
    );
  }
  return <FormattedMessage id={`field.${fieldKey}`} />;
}

function focusField(key: FieldKey) {
  const element = document.getElementById(fieldDomId(key));
  if (element === null) return;
  element.focus();
  scrollIntoViewIfSupported(element, { block: 'center' });
}

/**
 * Lists every error at the top of the form (WCAG 3.3.1). Each mapped error links to its field;
 * errors on request locations without a form field are listed with a generic label.
 */
export function ErrorSummary({ errors, ref }: { errors: MappedErrors; ref?: Ref<HTMLDivElement> }) {
  if (errors.ordered.length === 0) return null;
  return (
    <div className="error-summary" ref={ref} tabIndex={-1} aria-labelledby="error-summary-title">
      <h2 className="error-summary__title" id="error-summary-title">
        <FormattedMessage id="errors.summary.title" values={{ count: errors.ordered.length }} />
      </h2>
      <p className="error-summary__intro">
        <FormattedMessage id="errors.summary.intro" />
      </p>
      <ul className="error-summary__list">
        {errors.ordered.map(({ key, error }) => {
          const message = (
            <FormattedMessage
              id="errors.summary.item"
              values={{
                field: <FieldName fieldKey={key} />,
                message: (
                  <FieldErrorMessage
                    error={error}
                    choice={key !== undefined && CHOICE_FIELDS.has(key)}
                  />
                ),
              }}
            />
          );
          return (
            <li key={`${error.pointer}|${error.code}`}>
              {key === undefined ? (
                message
              ) : (
                <a
                  href={`#${fieldDomId(key)}`}
                  onClick={(event) => {
                    event.preventDefault();
                    focusField(key);
                  }}
                >
                  {message}
                </a>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
