import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { App } from './App';
import { IntlRoot } from './i18n/IntlRoot';

describe('App shell', () => {
  it('renders a main landmark with a level-1 heading', () => {
    render(
      <IntlRoot locale="en">
        <App />
      </IntlRoot>,
    );
    const main = screen.getByRole('main');
    expect(main).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { level: 1, name: 'Carpool Price Evaluator' }),
    ).toBeInTheDocument();
    expect(screen.getByRole('status')).toHaveTextContent(/not available yet/);
  });

  it('contains no form controls and writes nothing to web storage in M1', () => {
    const setItem = vi.spyOn(Storage.prototype, 'setItem');
    const { container } = render(
      <IntlRoot locale="en">
        <App />
      </IntlRoot>,
    );
    expect(container.querySelectorAll('form, input, select, textarea, button')).toHaveLength(0);
    expect(setItem).not.toHaveBeenCalled();
    expect(window.localStorage).toHaveLength(0);
  });
});
