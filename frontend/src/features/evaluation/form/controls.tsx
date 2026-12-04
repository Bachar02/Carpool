import type { ReactNode } from 'react';
import { FormattedMessage } from 'react-intl';
import type { FieldError } from '../../../api/types';
import { FieldErrorMessage } from './FieldErrorMessage';
import { fieldDomId, fieldErrorDomId, type FieldKey } from './fields';

function describedBy(...ids: (string | undefined | false)[]): string | undefined {
  const present = ids.filter((id): id is string => typeof id === 'string' && id !== '');
  return present.length === 0 ? undefined : present.join(' ');
}

function hintId(key: FieldKey): string {
  return `${fieldDomId(key)}-hint`;
}

export function OptionalTag() {
  return (
    <span className="field__tag">
      <FormattedMessage id="form.optional" />
    </span>
  );
}

export function InlineError({
  fieldKey,
  error,
  choice,
}: {
  fieldKey: FieldKey;
  error: FieldError | undefined;
  choice?: boolean;
}) {
  if (error === undefined) return null;
  return (
    <p className="field__error" id={fieldErrorDomId(fieldKey)}>
      <FieldErrorMessage error={error} choice={choice ?? false} />
    </p>
  );
}

interface TextFieldProps {
  fieldKey: FieldKey;
  label: ReactNode;
  value: string;
  onChange: (value: string) => void;
  error: FieldError | undefined;
  hint?: ReactNode;
  optional?: boolean;
  type?: 'text' | 'date';
  /** Decimal entry: `inputMode="decimal"`, kept as the typed string. */
  decimal?: boolean;
  /** A control shown at the end of the input row (e.g. a unit select). */
  adornment?: ReactNode;
  /** Text shown before the input inside the row (e.g. a currency code). */
  prefix?: ReactNode;
  className?: string;
  /** Errors of the adornment controls, shown under this field. */
  secondaryErrors?: readonly { fieldKey: FieldKey; error: FieldError | undefined }[];
}

export function TextField({
  fieldKey,
  label,
  value,
  onChange,
  error,
  hint,
  optional = false,
  type = 'text',
  decimal = false,
  adornment,
  prefix,
  className,
  secondaryErrors = [],
}: TextFieldProps) {
  const id = fieldDomId(fieldKey);
  return (
    <div className={`field${className === undefined ? '' : ` ${className}`}`}>
      <label className="field__label" htmlFor={id}>
        {label}
        {optional ? <OptionalTag /> : null}
      </label>
      <div className={`field__row${error === undefined ? '' : ' field__row--invalid'}`}>
        <div className="input-shell">
          {prefix === undefined ? null : <span className="input-shell__prefix">{prefix}</span>}
          <input
            id={id}
            className="input"
            type={type}
            value={value}
            onChange={(event) => {
              onChange(event.target.value);
            }}
            inputMode={decimal ? 'decimal' : undefined}
            autoComplete="off"
            spellCheck={false}
            dir={decimal ? 'ltr' : undefined}
            required={!optional}
            aria-invalid={error === undefined ? undefined : true}
            aria-describedby={describedBy(
              error !== undefined && fieldErrorDomId(fieldKey),
              hint !== undefined && hintId(fieldKey),
            )}
          />
        </div>
        {adornment}
      </div>
      <InlineError fieldKey={fieldKey} error={error} />
      {secondaryErrors.map((secondary) => (
        <InlineError
          key={secondary.fieldKey}
          fieldKey={secondary.fieldKey}
          error={secondary.error}
        />
      ))}
      {hint === undefined ? null : (
        <p className="field__hint" id={hintId(fieldKey)}>
          {hint}
        </p>
      )}
    </div>
  );
}

export interface SelectOption {
  value: string;
  label: string;
}

interface SelectFieldProps {
  fieldKey: FieldKey;
  label: ReactNode;
  value: string;
  options: readonly SelectOption[];
  onChange: (value: string) => void;
  error: FieldError | undefined;
  /** Visually hide the label (it stays available to assistive technology). */
  hideLabel?: boolean;
  className?: string;
}

export function SelectField({
  fieldKey,
  label,
  value,
  options,
  onChange,
  error,
  hideLabel = false,
  className,
}: SelectFieldProps) {
  const id = fieldDomId(fieldKey);
  return (
    <div className={`select-field${className === undefined ? '' : ` ${className}`}`}>
      <label className={hideLabel ? 'visually-hidden' : 'field__label'} htmlFor={id}>
        {label}
      </label>
      <select
        id={id}
        className="select"
        value={value}
        onChange={(event) => {
          onChange(event.target.value);
        }}
        aria-invalid={error === undefined ? undefined : true}
        aria-describedby={error === undefined ? undefined : fieldErrorDomId(fieldKey)}
      >
        {options.map((option) => (
          <option key={option.value} value={option.value}>
            {option.label}
          </option>
        ))}
      </select>
    </div>
  );
}

export interface ChoiceOption<T extends string | number> {
  value: T;
  label: ReactNode;
  help?: ReactNode;
  badge?: ReactNode;
}

interface ChoiceGroupProps<T extends string | number> {
  fieldKey: FieldKey;
  name: string;
  legend: ReactNode;
  options: readonly ChoiceOption<T>[];
  value: T | null;
  onChange: (value: T) => void;
  error: FieldError | undefined;
  /** `segmented`: compact buttons in a row. `cards`: stacked options with explanations. */
  variant: 'segmented' | 'cards';
  hint?: ReactNode;
  legendHidden?: boolean;
}

/**
 * A group of radio buttons (native inputs, so arrow keys and screen readers work as expected).
 * The first option carries the field's DOM id so that error-summary links can focus the group.
 */
export function ChoiceGroup<T extends string | number>({
  fieldKey,
  name,
  legend,
  options,
  value,
  onChange,
  error,
  variant,
  hint,
  legendHidden = false,
}: ChoiceGroupProps<T>) {
  const groupHintId = hint === undefined ? undefined : hintId(fieldKey);
  return (
    <fieldset
      className={`choice-group choice-group--${variant}`}
      aria-invalid={error === undefined ? undefined : true}
      aria-describedby={describedBy(error !== undefined && fieldErrorDomId(fieldKey), groupHintId)}
    >
      <legend className={legendHidden ? 'visually-hidden' : 'field__label'}>{legend}</legend>
      <div className="choice-group__options">
        {options.map((option, index) => {
          const optionId =
            index === 0 ? fieldDomId(fieldKey) : `${fieldDomId(fieldKey)}-${String(option.value)}`;
          const helpId = option.help === undefined ? undefined : `${optionId}-help`;
          return (
            <div className="choice" key={String(option.value)}>
              <input
                className="choice__input"
                type="radio"
                id={optionId}
                name={name}
                checked={value === option.value}
                onChange={() => {
                  onChange(option.value);
                }}
                aria-describedby={helpId}
              />
              <label className="choice__label" htmlFor={optionId}>
                <span className="choice__title">
                  {option.label}
                  {option.badge}
                </span>
                {option.help === undefined ? null : (
                  <span className="choice__help" id={helpId}>
                    {option.help}
                  </span>
                )}
              </label>
            </div>
          );
        })}
      </div>
      <InlineError fieldKey={fieldKey} error={error} choice />
      {hint === undefined ? null : (
        <p className="field__hint" id={groupHintId}>
          {hint}
        </p>
      )}
    </fieldset>
  );
}
