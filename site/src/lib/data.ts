import kpiJson from '../data/kpis.json' with { type: 'json' };
import openLinesJson from '../data/open_lines.json' with { type: 'json' };
import rolesJson from '../data/roles.json' with { type: 'json' };
import storyJson from '../data/story.json' with { type: 'json' };
import traceJson from '../data/trace.json' with { type: 'json' };
import valuesJson from '../data/values.json' with { type: 'json' };

// Every number on the site comes from these files. They are written by python/w2b/site_data.py.

export interface Kpi {
  name: string;
  folder: string;
  owner: string;
  format: string;
  better: string;
  definition: string;
  rule: string | null;
  source: string;
  dax: string;
  confidential: boolean | null;
}
export interface Values {
  month: Record<string, number>;
  site: Record<string, Record<string, number>>;
}
export type TraceStep = [stage: string, object: string, rows: number | null, total: number];

export const story = storyJson;
export const kpis = kpiJson as unknown as Kpi[];
export const values = valuesJson as unknown as Record<string, Values>;
export const trace = traceJson as unknown as Record<string, Record<string, TraceStep[]>>;
export const openLines = openLinesJson;
export const roles = rolesJson;

export const SITES: Record<string, string> = { HAZ: 'Hazm Gas Plant', RIM: 'Rimal Field', HQO: 'Head Office' };

/** One value of a measure. A missing value is a mistake in the export, so it stops the build. */
export function at(name: string, month: string, site?: string): number {
  const found = site ? values[name]?.site[site]?.[month] : values[name]?.month[month];
  if (found === undefined) throw new Error(`No value for ${name} in ${month}${site ? ` at ${site}` : ''}`);
  return found;
}

export const REPO = 'https://github.com/barata90/wellhead-to-boardroom';
/** A folder is written with a slash at the end. tests/test_site.py checks that every path exists. */
export const inRepo = (path: string) => `${REPO}/${path.endsWith('/') ? 'tree' : 'blob'}/main/${path.replace(/\/$/, '').split('/').map(encodeURIComponent).join('/')}`;
export const LINKEDIN = 'https://www.linkedin.com/in/barata-a-81b051b6/';
export const GITHUB = 'https://github.com/barata90';
