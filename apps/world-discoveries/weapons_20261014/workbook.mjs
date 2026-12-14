import fs from 'node:fs/promises';
import path from 'node:path';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const root = path.resolve(process.argv[2]);
const inspectOnly = process.argv.includes('--inspect');
const finalOnly = process.argv.includes('--verify');
const edits = inspectOnly ? null : JSON.parse(await fs.readFile(path.join(root, 'Workbook_Edits.json'), 'utf8'));
const source = finalOnly ? edits.output : path.join(root, 'Original', 'World_Discoveries_Placement_Google.xlsx');
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(source));
const original = JSON.parse(await fs.readFile(path.join(root, 'workbook_source_cells.json'), 'utf8'));
const names = ['Placement', 'Starter loot', 'Custom items'];
await fs.mkdir(path.join(root, 'Previews', 'Workbook'), { recursive: true });
console.log((await workbook.inspect({
  kind: 'workbook,sheet,table', maxChars: 2500, tableMaxRows: 2, tableMaxCols: 4,
})).ndjson);

async function render(sheetName, range, name) {
  const blob = await workbook.render({ sheetName, range, scale: 1, format: 'png' });
  await fs.writeFile(path.join(root, 'Previews', 'Workbook', name + '.png'),
    new Uint8Array(await blob.arrayBuffer()));
}

if (inspectOnly) {
  const values = [];
  for (let i = 0; i < names.length; i++) {
    const sheet = workbook.worksheets.getItem(names[i]);
    const last = original[i].rows.at(-1).row;
    const column = ['L', 'J', 'H'][i];
    values.push({ name: names[i], values: sheet.getRange(`A1:${column}${last}`).values });
    await render(names[i], i === 0 ? 'A5:H8' : `A${last - 2}:${column}${last}`,
      'Original_' + names[i].replaceAll(' ', '_'));
  }
  await fs.writeFile(path.join(root, 'Workbook_Artifact_Baseline.json'), JSON.stringify(values, null, 2));
  process.exit(0);
}

if (!finalOnly) {
  for (let i = 0; i < names.length; i++) {
    const sheet = workbook.worksheets.getItem(names[i]);
    const spec = edits.sheets[i];
    const first = spec.oldLast + 1;
    const last = spec.oldLast + spec.rows.length;
    const range = sheet.getRange(`A${first}:${spec.lastColumn}${last}`);
    range.values = spec.rows;
    range.format = { font: { name: 'Arial', size: 10 }, wrapText: true, verticalAlignment: 'center' };
    range.format.rowHeight = [95, 54, 76][i];
    for (const [address, value] of Object.entries(spec.updates)) sheet.getRange(address).values = [[value]];
    if (i === 0) {
      sheet.getRange(`A${first}:A${last}`).format.horizontalAlignment = 'center';
      sheet.getRange(`J${first}:J${last}`).setNumberFormat('0.00000');
    }
    if (i === 1) sheet.getRange(`H${first}:H${last}`).setNumberFormat('0%');
  }
}
workbook.recalculate();
console.log((await workbook.inspect({
  kind: 'match', searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',
  options: { useRegex: true, maxResults: 20 }, maxChars: 2000,
})).ndjson);
for (let i = 0; i < names.length; i++) {
  const spec = edits.sheets[i];
  const first = spec.oldLast + 1;
  const last = spec.oldLast + spec.rows.length;
  const prefix = finalOnly ? 'Final_' : 'Authored_';
  await render(spec.name, `A${first}:${spec.lastColumn}${first + 2}`,
    prefix + spec.name.replaceAll(' ', '_'));
  await render(spec.name, `A${last - 2}:${spec.lastColumn}${last}`,
    prefix + 'Last_' + spec.name.replaceAll(' ', '_'));
}
if (!finalOnly) {
  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(path.join(root, 'Workbook_Authored.xlsx'));
}
