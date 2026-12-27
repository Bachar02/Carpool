// The start screen's example must stay a real result of the current methodology.
import { expect, it } from 'vitest';
import { fixture, resultOf } from '../../test/fixtures';
import { EXAMPLE } from './example';

it('equals contract fixture E32', () => {
  const { request } = fixture('E32');
  const { calculation, estimate, comparison, inputs_used: inputs } = resultOf('E32');
  const { low, point, high, currency } = estimate.suggested_contribution;
  expect(EXAMPLE).toEqual({
    distanceKm: request.trip.distance.value,
    rated: request.vehicle.consumption.value,
    used: calculation.consumption_canonical.value,
    energyQuantity: calculation.energy_quantity.value,
    currency,
    unitPrice: request.energy_price.amount,
    energyCost: estimate.energy_cost.point,
    occupants: inputs.occupancy.occupant_count,
    contribution: { low, point, high },
    advertised: comparison.advertised_price?.amount,
    scale: comparison.scale,
  });
  expect(request.vehicle.energy_type).toBe('gasoline');
  expect(request.occupancy.cost_sharing_method).toBe('equal_including_driver');
  expect(comparison.position).toBe('within_range');
});
