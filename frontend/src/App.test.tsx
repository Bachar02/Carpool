import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from './App';
import { fakeApi } from './test/fixtures';
import { renderWithIntl } from './test/render';

describe('App shell', () => {
  it('renders banner, main and contentinfo landmarks with one level-1 heading', async () => {
    const api = fakeApi({});
    renderWithIntl(<App createApi={() => Promise.resolve(api)} />);
    await screen.findByRole('heading', { name: 'Your trip' });
    expect(screen.getByRole('banner')).toHaveTextContent('Carpool Price Evaluator');
    expect(screen.getByRole('main')).toBeInTheDocument();
    expect(screen.getByRole('contentinfo')).toHaveTextContent('Estimates, not measurements.');
    expect(screen.getByRole('contentinfo')).toHaveTextContent('is a working name');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });
});
