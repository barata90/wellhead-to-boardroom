import assert from 'node:assert/strict';
import { test } from 'node:test';
import { kpis, story, values } from '../src/lib/data.ts';
import { measure, pct, signedUsd2, usd, usd2 } from '../src/lib/format.ts';
import { call } from '../src/lib/tools.ts';

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const data = (name: Parameters<typeof call>[0], args: unknown): any => {
  const result = call(name, args);
  assert.ok(result.ok, result.ok ? '' : result.message);
  return result.data;
};
const refusal = (name: Parameters<typeof call>[0], args: unknown): string => {
  const result = call(name, args);
  assert.equal(result.ok, false);
  return result.ok ? '' : result.message;
};

test('a metric comes with its definition and its owner', () => {
  const reply = data('query_metric', { name: 'lifting cost per boe', from: '2026-02', to: '2026-03' });
  assert.equal(reply.metric, 'Lifting cost per boe');
  assert.deepEqual(reply.values.map((v: { month: string }) => v.month), ['2026-02', '2026-03']);
  assert.ok(reply.definition && reply.owner);
});

test('without a month the latest one is returned', () => {
  const reply = data('query_metric', { name: 'Revenue', site: 'RIM' });
  assert.deepEqual(reply.values.map((v: { month: string }) => v.month), ['2026-11']);
  assert.equal(reply.site, 'Rimal Field');
});

test('pay is never answered and never listed', () => {
  assert.match(refusal('query_metric', { name: 'Average base salary' }), /HR business partner/);
  assert.ok(!JSON.stringify(data('list_metrics', {})).includes('salary'));
});

test('an unknown metric gets a suggestion, an unknown month a period', () => {
  assert.match(refusal('query_metric', { name: 'delivery performance' }), /On-time delivery/);
  assert.match(refusal('query_metric', { name: 'Revenue', from: '2030-01' }), /2025-01 to 2026-11/);
  assert.match(refusal('explain_change', { month: '2025-01' }), /nothing before it/);
  assert.match(refusal('explain_change', { month: 'March' }), /YYYY-MM/);
});

test('the two causes of a change in unit cost always add up', () => {
  for (const month of Object.keys(values['Unit cost change']!.month)) {
    const r = data('explain_change', { month });
    assert.ok(Math.abs(r.from_spending + r.from_volume - r.change) < 0.0002, month);
  }
});

test('late orders come with the lowest chance first', () => {
  const r = data('late_orders_at_risk', { limit: 50 });
  assert.equal(r.below_threshold, story.warning.open_now.more_likely_late);
  const chances = r.orders.map((o: { chance: number }) => o.chance);
  assert.deepEqual(chances, [...chances].sort((a, b) => a - b));
});

test('a trace ends at the number that the metric reports', () => {
  const steps = data('trace_number', { metric: 'Flared gas', month: '2025-11' }).stages;
  assert.ok(steps[0].total > 1000, 'the source still has the wrong unit');
  assert.ok(Math.abs(steps.at(-1).total - values['Flared gas']!.month['2025-11']!) < 0.01);
});

test('the data can be published only when no blocking rule fails', () => {
  assert.equal(data('data_quality_status', {}).published, true);
  assert.equal(data('data_quality_status', { only_problems: true }).rules.length, story.pipeline.warnings);
});

test('every metric has values, and every format is known', () => {
  for (const k of kpis) assert.ok(Object.keys(values[k.name]!.month).length > 0, k.name);
  assert.deepEqual([usd(-1234.6), usd2(4.361), signedUsd2(-0.059), pct(0.2141), measure(15294159.78, 'usd')], ['-$1,235', '$4.36', '-$0.06', '21%', '$15.29 M']);
});
