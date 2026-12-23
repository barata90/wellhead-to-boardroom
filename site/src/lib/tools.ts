import { z } from 'zod';
import { SITES, kpis, openLines, story, trace, values } from './data.ts';

/** The questions this server can answer. Each tool reads the same files as the site, and none of them can write. */

const months = Object.keys(values['Lifting cost']!.month).sort();
const first = months[0]!;
const latest = months.at(-1)!;
const open = kpis.filter((k) => !k.confidential);
const Month = z.string().regex(/^\d{4}-(0[1-9]|1[0-2])$/, 'Use the form YYYY-MM').describe(`A month between ${first} and ${latest}, for example 2026-03`);

export class NotFound extends Error {}

function metric(name: string) {
  const wanted = name.trim().toLowerCase();
  const found = kpis.find((k) => k.name.toLowerCase() === wanted);
  if (found?.confidential) throw new NotFound(`${found.name} is visible to the HR business partner role only. This server runs without that role.`);
  if (found) return found;
  const near = open.filter((k) => wanted.split(/\s+/).some((w) => w.length > 3 && k.name.toLowerCase().includes(w))).map((k) => k.name);
  throw new NotFound(`There is no metric called "${name}". ${near.length ? `Did you mean ${near.slice(0, 4).join(', ')}?` : 'Call list_metrics to see them all.'}`);
}

const round = (v: number, digits = 4) => Number(v.toFixed(digits));

export const tools = {
  list_metrics: {
    title: 'List the metrics',
    description: 'Every KPI with its definition, owner, unit and DAX. Call this first when you are not sure what a number means.',
    input: z.object({ folder: z.string().optional().describe('Finance, Operations, Maintenance, Supply chain, HSE, People or Data quality') }),
    run: ({ folder }: { folder?: string }) => ({
      period: { first, latest },
      sites: SITES,
      metrics: open
        .filter((k) => !folder || k.folder.toLowerCase() === folder.trim().toLowerCase())
        .map((k) => ({ name: k.name, folder: k.folder, owner: k.owner, unit: k.format, definition: k.definition, rule: k.rule, dax: k.dax })),
    }),
  },
  query_metric: {
    title: 'Get a metric by month',
    description: `The value of one KPI per month, for the company or for one site. Data runs from ${first} to ${latest}.`,
    input: z.object({
      name: z.string().describe('The exact name of a metric, for example Lifting cost per boe'),
      from: Month.optional(),
      to: Month.optional(),
      site: z.enum(['HAZ', 'RIM', 'HQO']).optional().describe('HAZ is the gas plant, RIM the oil field, HQO the head office. Leave it out for the whole company.'),
    }),
    run: ({ name, from = latest, to = from, site }: { name: string; from?: string; to?: string; site?: 'HAZ' | 'RIM' | 'HQO' }) => {
      const k = metric(name);
      const series = site ? values[k.name]?.site[site] : values[k.name]?.month;
      const points = Object.entries(series ?? {})
        .filter(([m]) => m >= from && m <= to)
        .sort(([a], [b]) => (a < b ? -1 : 1));
      if (!points.length) throw new NotFound(`${k.name} has no value ${site ? `for ${SITES[site]} ` : ''}between ${from} and ${to}. Data runs from ${first} to ${latest}.`);
      return { metric: k.name, unit: k.format, site: site ? SITES[site] : 'All sites', definition: k.definition, owner: k.owner, values: points.map(([month, value]) => ({ month, value })) };
    },
  },
  trace_number: {
    title: 'Trace a number back to its source',
    description: 'Rows and totals of one number at every stage between the source system and the report, to see where it changed and why.',
    input: z.object({ metric: z.enum(['Lifting cost', 'Flared gas', 'Hours worked']), month: Month }),
    run: ({ metric: name, month }: { metric: string; month: string }) => {
      const steps = trace[name]?.[month];
      if (!steps) throw new NotFound(`There is no trace of ${name} for ${month}. Data runs from ${first} to ${latest}.`);
      return { metric: name, month, stages: steps.map(([stage, object, rows, total]) => ({ stage, object, rows, total: round(total, 3) })) };
    },
  },
  explain_change: {
    title: 'Explain a change in unit cost',
    description: 'Splits the change in lifting cost per boe against the month before into the part caused by spending and the part caused by volume.',
    input: z.object({ month: Month }),
    run: ({ month }: { month: string }) => {
      const at = (name: string) => values[name]?.month[month];
      const change = at('Unit cost change');
      if (change === undefined) throw new NotFound(`No comparison is possible for ${month}. Data runs from ${first} to ${latest}, and the first month has nothing before it.`);
      const [spending, volume] = [at('Unit cost change from spending')!, at('Unit cost change from volume')!];
      const [main, share] = Math.abs(spending) >= Math.abs(volume) ? ['spending', spending] : ['volume', volume];
      return {
        month,
        lifting_cost_per_boe: at('Lifting cost per boe'),
        change: round(change),
        from_spending: round(spending),
        from_volume: round(volume),
        reading: `Lifting cost per boe ${change >= 0 ? 'rose' : 'fell'} by $${Math.abs(change).toFixed(2)}. The larger part, ${share >= 0 ? '+' : '-'}$${Math.abs(share).toFixed(2)}, comes from ${main}.`,
      };
    },
  },
  late_orders_at_risk: {
    title: 'List critical orders that may arrive too late',
    description: 'Open purchase orders for critical spares, with the chance that each arrives by the day it is needed. The lowest chance comes first.',
    input: z.object({
      below: z.number().min(0).max(1).default(0.5).describe('Only orders whose chance is lower than this. 0.5 means more likely late than not.'),
      limit: z.number().int().min(1).max(50).default(10),
    }),
    run: ({ below = 0.5, limit = 10 }: { below?: number; limit?: number }) => {
      const hits = openLines.filter((l) => l.chance < below);
      return { as_of: story.pipeline.as_of, open_critical_lines: openLines.length, below_threshold: hits.length, orders: hits.slice(0, limit) };
    },
  },
  data_quality_status: {
    title: 'Check whether the data can be trusted',
    description: 'The result of the last quality gate, rule by rule, and the comparison with the control totals that SAP computes.',
    input: z.object({ only_problems: z.boolean().default(false).describe('Leave out the rules that passed') }),
    run: ({ only_problems = false }: { only_problems?: boolean }) => ({
      as_of: story.pipeline.as_of,
      published: story.rules.every((r) => r.severity !== 'block' || r.status === 'Pass'),
      rules: story.rules.filter((r) => !only_problems || r.status !== 'Pass').map((r) => ({ id: r.rule_id, rule: r.rule, severity: r.severity, owner: r.owner, status: r.status, failed_rows: r.failed_rows, checked_rows: r.checked_rows })),
      sap_control_totals: { compared: story.pipeline.sap_comparisons, differences: story.pipeline.sap_differences },
    }),
  },
} as const;

export type ToolName = keyof typeof tools;

/** Validates the arguments and runs the tool. A question without an answer comes back as text, not as a crash. */
export function call(name: ToolName, args: unknown): { ok: true; data: unknown } | { ok: false; message: string } {
  const tool = tools[name];
  const parsed = tool.input.safeParse(args ?? {});
  if (!parsed.success) return { ok: false, message: parsed.error.issues.map((i) => `${i.path.join('.') || 'input'}: ${i.message}`).join('; ') };
  try {
    return { ok: true, data: (tool.run as (a: unknown) => unknown)(parsed.data) };
  } catch (error) {
    if (error instanceof NotFound) return { ok: false, message: error.message };
    throw error;
  }
}
