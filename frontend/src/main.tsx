import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { App } from './App';
import { LocaleRoot } from './i18n/LocaleRoot';
import { initialLocale, rememberLocale } from './i18n/preference';
import './fonts';
import './styles.css';

function storage(): Storage | null {
  try {
    return window.localStorage;
  } catch {
    return null;
  }
}

const locale = initialLocale(window.location.search, storage(), navigator.languages);

const remember = (chosen: string) => {
  rememberLocale(chosen, storage(), window.location, (url) => {
    window.history.replaceState(window.history.state, '', url);
  });
};

const container = document.getElementById('root');
if (container === null) {
  throw new Error('Missing #root element in index.html');
}

createRoot(container).render(
  <StrictMode>
    <LocaleRoot initial={locale} onChange={remember}>
      <App />
    </LocaleRoot>
  </StrictMode>,
);
