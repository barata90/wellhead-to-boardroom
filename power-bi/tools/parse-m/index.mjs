// Parses every Power Query script in the repository with Microsoft's own parser: the dataflow, and the partitions,
// refresh policy and parameters of the semantic model. A typing error in M otherwise shows up only at the next refresh.
import { readFileSync, readdirSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import PQP from '@microsoft/powerquery-parser';

const root = join(dirname(fileURLToPath(import.meta.url)), '..', '..', '..');
const model = join(root, 'power-bi', 'Sambuk Upstream.SemanticModel', 'definition');
const scripts = [['df_reference_files', readFileSync(join(root, 'microsoft-fabric', 'workspace', 'df_reference_files.Dataflow', 'mashup.pq'), 'utf8')]];

const depth = (line) => line.match(/^\t*/)[0].length;
for (const file of readdirSync(join(model, 'tables'))) {
  const lines = readFileSync(join(model, 'tables', file), 'utf8').split('\n');
  lines.forEach((line, i) => {
    if (!/^\t+(source|sourceExpression) =\s*$/.test(line)) return;
    let end = i + 1;
    while (end < lines.length && (lines[end].trim() === '' || depth(lines[end]) > depth(line))) end++;
    scripts.push([`${file}, line ${i + 1}`, lines.slice(i + 1, end).join('\n')]);
  });
}
for (const [, name, value] of readFileSync(join(model, 'expressions.tmdl'), 'utf8').matchAll(/^expression (\S+) = (.+)$/gm)) scripts.push([name, value]);

let failed = 0;
for (const [name, text] of scripts) {
  const task = await PQP.TaskUtils.tryLexParse(PQP.DefaultSettings, text.trim());
  if (PQP.TaskUtils.isParseStageOk(task)) continue;
  failed++;
  console.error(`${name}: ${task.error?.message ?? task.error}`);
}
console.log(`${scripts.length} Power Query scripts, ${failed} with an error`);
process.exit(failed ? 1 : 0);
