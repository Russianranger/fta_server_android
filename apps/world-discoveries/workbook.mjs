import fs from 'node:fs/promises';
import path from 'node:path';
import { FileBlob, SpreadsheetFile } from '@oai/artifact-tool';

const root = path.resolve(process.argv[2]);
const inspectOnly = process.argv.includes('--inspect');
const finalOnly = process.argv.includes('--verify');
const edits = inspectOnly ? null : JSON.parse(await fs.readFile(path.join(root, 'Workbook_Edits.json'), 'utf8'));
const source = finalOnly ? edits.output : path.join(root, 'Original/World_Discoveries_Placement_Google.xlsx');
const workbook = await SpreadsheetFile.importXlsx(await FileBlob.load(source));
const names = ['Placement', 'Starter loot', 'Custom items'];
const sheets = names.map(name => workbook.worksheets.getItem(name));
await fs.mkdir(path.join(root, 'Previews/Workbook'), { recursive: true });

async function preview(sheetName, range, name) {
  const blob = await workbook.render({ sheetName, range, scale: 1, format: 'png' });
  await fs.writeFile(path.join(root, 'Previews/Workbook', name + '.png'), new Uint8Array(await blob.arrayBuffer()));
}

console.log((await workbook.inspect({
  kind: 'workbook,sheet,table', maxChars: 3500, tableMaxRows: 2, tableMaxCols: 6,
})).ndjson);

if (inspectOnly) {
  await preview('Placement', 'A5:H8', 'Original_Placement');
  await preview('Custom items', 'A60:H62', 'Original_Items');
  await fs.writeFile(path.join(root, 'Workbook_Artifact_Baseline.json'), JSON.stringify(
    sheets.map((sheet, i) => ({
      name: names[i], values: sheet.getRange(['A1:L191', 'A1:J478', 'A1:H244'][i]).values,
    })), null, 2));
  process.exit(0);
}

if (!finalOnly) {
  for (let i = 0; i < sheets.length; i++) {
    const sheet = sheets[i];
    const spec = edits.sheets[i];
    if (sheet.name !== spec.name) throw new Error('Workbook sheet order mismatch');
    const first = spec.oldLast + 1;
    const last = spec.oldLast + spec.rows.length;
    const range = sheet.getRange(`A${first}:${spec.lastColumn}${last}`);
    range.values = spec.rows;
    range.format = { font: { name: 'Arial', size: 10 }, wrapText: true, verticalAlignment: 'center' };
    range.format.rowHeight = i === 0 ? 95 : i === 1 ? 54 : 76;
    for (const [cell, value] of Object.entries(spec.updates)) sheet.getRange(cell).values = [[value]];
    if (i === 0) {
      sheet.getRange(`A${first}:A${last}`).format.horizontalAlignment = 'center';
      sheet.getRange(`J${first}:J${last}`).setNumberFormat('0.00');
    }
    if (i === 1) sheet.getRange(`H${first}:H${last}`).setNumberFormat('0%');
  }
}

workbook.recalculate();
console.log((await workbook.inspect({
  kind: 'match', searchTerm: '#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A|#NUM!|#NULL!|#SPILL!|#CALC!',
  options: { useRegex: true, maxResults: 20 }, maxChars: 2000,
})).ndjson);
for (let i = 0; i < sheets.length; i++) {
  const spec = edits.sheets[i];
  const first = spec.oldLast + spec.restoredCount + 1;
  await preview(spec.name, `A${first}:${spec.previewColumn}${first + 2}`,
    (finalOnly ? 'Final_' : 'Authored_') + spec.name.replaceAll(' ', '_'));
  const last = spec.oldLast + spec.rows.length;
  await preview(spec.name, `A${last - 2}:${spec.previewColumn}${last}`,
    (finalOnly ? 'Final_Last_' : 'Authored_Last_') + spec.name.replaceAll(' ', '_'));
}
if (!finalOnly) {
  const output = await SpreadsheetFile.exportXlsx(workbook);
  await output.save(path.join(root, 'Workbook_Authored.xlsx'));
}
