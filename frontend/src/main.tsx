import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { IntlRoot } from './i18n/IntlRoot';
import { getMessages, getTextDirection, resolveLocale } from './i18n/locales';
import './styles.css';

const locale = resolveLocale(navigator.languages);
const root = document.documentElement;
root.lang = locale;
root.dir = getTextDirection(locale);
document.title = getMessages(locale)['app.title'] ?? document.title;

const container = document.getElementById('root');
if (container === null) {
  throw new Error('Missing #root element in index.html');
}

createRoot(container).render(
  <StrictMode>
    <IntlRoot locale={locale}>
      <App />
    </IntlRoot>
  </StrictMode>,
);
