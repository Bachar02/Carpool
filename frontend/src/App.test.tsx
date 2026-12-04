import { screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import { App } from './App';
import { fakeApi } from './test/fixtures';
import { fakeLookups } from './test/lookups';
import { renderWithIntl } from './test/render';

describe('App shell', () => {
  it('is a landing with the journey search, one level-1 heading and the privacy wording', async () => {
    const api = fakeApi({});
    renderWithIntl(
      <App
        createApi={() => Promise.resolve(api)}
        createLookups={() => Promise.resolve(fakeLookups())}
      />,
    );
    expect(await screen.findByRole('heading', { name: 'How it works' })).toBeInTheDocument();
    expect(screen.getByRole('banner')).toHaveTextContent('Carpool Price Evaluator');
    expect(screen.getByRole('combobox', { name: 'From' })).toBeInTheDocument();
    expect(screen.getByRole('combobox', { name: 'To' })).toBeInTheDocument();
    expect(screen.getByRole('main')).toHaveTextContent('third-party place search and routing');
    expect(screen.getByRole('main')).toHaveTextContent('We don’t store your places.');
    expect(screen.getByRole('contentinfo')).toHaveTextContent('Estimates, not measurements.');
    expect(screen.getByRole('contentinfo')).toHaveTextContent('sees your IP address');
    expect(screen.getByRole('contentinfo')).not.toHaveTextContent('Nothing you enter is stored');
    expect(screen.getByRole('contentinfo')).toHaveTextContent('is a working name');
    expect(screen.getAllByRole('heading', { level: 1 })).toHaveLength(1);
  });
});
