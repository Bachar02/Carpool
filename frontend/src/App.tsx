import { FormattedMessage } from 'react-intl';

/** M1 application shell: no forms and no calculations (the evaluation UI arrives in M3). */
export function App() {
  return (
    <main className="app-shell">
      <h1>
        <FormattedMessage id="app.title" />
      </h1>
      <p className="app-shell__description">
        <FormattedMessage id="app.description" />
      </p>
      <p className="app-shell__status" role="status">
        <FormattedMessage id="app.status" />
      </p>
      <p className="app-shell__note">
        <FormattedMessage id="app.workingName" />
      </p>
    </main>
  );
}
