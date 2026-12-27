import { useId } from 'react';
import { FormattedMessage } from 'react-intl';
import { useLocaleSwitch } from '../i18n/LocaleRoot';
import { LOCALE_NAMES, SUPPORTED_LOCALES, getTextDirection } from '../i18n/locales';

/** A native select: keyboard and screen-reader behaviour come from the browser. */
export function LanguageSwitcher() {
  const id = useId();
  const { locale, setLocale } = useLocaleSwitch();
  return (
    <div className="language">
      <label className="language__label" htmlFor={id}>
        <FormattedMessage id="language.label" />
      </label>
      <select
        id={id}
        className="language__select"
        value={locale}
        onChange={(event) => {
          setLocale(event.target.value);
        }}
      >
        {SUPPORTED_LOCALES.map((tag) => (
          <option key={tag} value={tag} lang={tag} dir={getTextDirection(tag)}>
            {LOCALE_NAMES[tag] ?? tag}
          </option>
        ))}
      </select>
    </div>
  );
}
