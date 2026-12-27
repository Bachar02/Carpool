/**
 * The worked example on the start screen: contract fixture E32, a synthetic trip calculated by
 * hand (calculation-spec §15). example.test.ts keeps these values equal to the fixture.
 */
export const EXAMPLE = {
  distanceKm: '400',
  rated: '5.0',
  used: '6.02',
  energyQuantity: '24.08',
  currency: 'EUR',
  unitPrice: '2.00',
  energyCost: '48',
  occupants: 4,
  contribution: { low: '10', point: '12', high: '14' },
  advertised: '12.00',
  scale: {
    low_percent: '57.1',
    point_percent: '68.6',
    high_percent: '80.0',
    advertised_percent: '68.6',
  },
} as const;
