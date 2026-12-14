"""Retain native checkbox/style parts and old cells while transplanting Artifact Tool authored additions."""
import argparse
import copy
import hashlib
from pathlib import Path
import re
import zipfile

from lxml import etree as X
from common import load, save

NS = 'http://schemas.openxmlformats.org/spreadsheetml/2006/main'


def tag(name):
    return '{' + NS + '}' + name


def read(path):
    with zipfile.ZipFile(path) as source:
        assert source.testzip() is None
        return {name: source.read(name) for name in source.namelist()}


def xml(tree):
    return X.tostring(tree, xml_declaration=True, encoding='UTF-8', standalone=True)


def canonical(element):
    return X.tostring(element, method='c14n', exclusive=True)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    root = parser.parse_args().root.resolve()
    edits = load(root / 'Workbook_Edits.json')
    source = read(root / 'Original/World_Discoveries_Placement_Google.xlsx')
    authored = read(root / 'Workbook_Authored.xlsx')
    shared = X.fromstring(authored['xl/sharedStrings.xml']) if 'xl/sharedStrings.xml' in authored else []
    strings = [''.join(v.itertext()) for v in shared]
    parts, reports = dict(source), []

    def inline(cell):
        result = copy.deepcopy(cell)
        if result.get('t') == 's':
            value = strings[int(result.find(tag('v')).text)]
            for child in list(result):
                result.remove(child)
            result.set('t', 'inlineStr')
            X.SubElement(X.SubElement(result, tag('is')), tag('t')).text = value
        return result

    for i, spec in enumerate(edits['sheets'], 1):
        part = f'xl/worksheets/sheet{i}.xml'
        original, writer = X.fromstring(source[part]), X.fromstring(authored[part])
        cells = {v.get('r'): v for v in original.findall('.//' + tag('c'))}
        authored_cells = {v.get('r'): v for v in writer.findall('.//' + tag('c'))}
        old, last = spec['oldLast'], spec['oldLast'] + len(spec['rows'])
        table_part = f'xl/tables/table{i}.xml'
        table = X.fromstring(source[table_part])
        table_end = int(re.search(r'\d+$', table.get('ref'))[0])
        exemplars = {re.match(r'[A-Z]+', addr)[0]: v for addr, v in cells.items()
                    if int(re.search(r'\d+$', addr)[0]) == old}
        for address in spec['updates']:
            replacement = inline(authored_cells[address])
            replacement.set('s', cells[address].get('s', '0'))
            cells[address].getparent().replace(cells[address], replacement)
        data = original.find(tag('sheetData'))
        for row in list(data):
            if int(row.get('r')) > old:
                assert all(cell.find(tag('v')) is None and cell.find(tag('is')) is None
                           and cell.find(tag('f')) is None for cell in row), 'Unexpected existing data'
                data.remove(row)
        rows = [v for v in writer.find(tag('sheetData')) if old < int(v.get('r')) <= last]
        assert len(rows) == len(spec['rows'])
        for row in rows:
            appended = X.Element(tag('row'), r=row.get('r'))
            for attr in ('ht', 'customHeight', 'spans'):
                if row.get(attr) is not None:
                    appended.set(attr, row.get(attr))
            for authored_cell in row:
                address = authored_cell.get('r')
                column = re.match(r'[A-Z]+', address)[0]
                cell = inline(authored_cell)
                cell.set('s', exemplars.get(column, {}).get('s', '0'))
                if i == 1 and column == 'A':
                    for child in list(cell):
                        cell.remove(child)
                    cell.set('t', 'b')
                    X.SubElement(cell, tag('v')).text = '0'
                    cell.set('s', cells['A191'].get('s'))
                appended.append(cell)
            data.append(appended)
        dimension = original.find(tag('dimension'))
        if dimension is not None:
            dimension.set('ref', f'A1:{spec["lastColumn"]}{last}')
        for element in original.iter():
            for attr in ('sqref',):
                if element.get(attr):
                    element.set(attr, re.sub(r'(?<=[A-Z])(?:' + str(old) + '|' + str(table_end) + r')(?=\s|$)',
                                            str(last), element.get(attr)))
        parts[part] = xml(original)
        # The supplied tables already extend into blank, omitted starter rows.
        assert re.fullmatch(r'A5:' + spec['lastColumn'] + r'\d+', table.get('ref'))
        table.set('ref', f'A5:{spec["lastColumn"]}{last}')
        if table.find(tag('autoFilter')) is not None:
            table.find(tag('autoFilter')).set('ref', table.get('ref'))
        parts[table_part] = xml(table)
        after = {v.get('r'): canonical(v) for v in original.findall('.//' + tag('c'))}
        before = {v.get('r'): canonical(v) for v in X.fromstring(source[part]).findall('.//' + tag('c'))}
        drift = [addr for addr, value in before.items() if int(re.search(r'\d+$', addr)[0]) <= old
                 and addr not in spec['updates'] and after[addr] != value]
        assert not drift, (spec['name'], drift[:10], before.get(drift[0]) if drift else None,
                           after.get(drift[0]) if drift else None)
        reports.append(dict(sheet=spec['name'], data_rows=last - 5, added=len(rows),
                            approved_existing_cell_updates=len(spec['updates'])))
    changed = [name for name in parts if parts[name] != source[name]]
    assert len(changed) == 6 and all(v.startswith(('xl/worksheets/', 'xl/tables/')) for v in changed)
    target = Path(edits['output'])
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, 'w', zipfile.ZIP_DEFLATED) as destination:
        for name, raw in parts.items():
            destination.writestr(name, raw)
    actual = read(target)
    assert actual.keys() == source.keys()
    assert all(actual[name] == raw for name, raw in source.items() if name not in changed)
    styles = X.fromstring(actual['xl/styles.xml']).find(tag('cellXfs'))
    checkboxes = [v for v in X.fromstring(actual['xl/worksheets/sheet1.xml']).findall('.//' + tag('c'))
                 if re.fullmatch(r'A\d+', v.get('r')) and int(v.get('r')[1:]) >= 6]
    assert len(checkboxes) == 306
    assert all(v.get('t') == 'b' and v.find(tag('v')).text in ('0', '1') for v in checkboxes)
    assert all(0 <= int(v.get('s', '0')) < len(styles) for v in checkboxes)
    # The supplied Google-compatible sheet uses boolean cells and validation, not Excel feature bags.
    original_sheet = X.fromstring(source['xl/worksheets/sheet1.xml'])
    exemplar = original_sheet.find('.//' + tag('c') + '[@r="A191"]')
    assert all(v.get('s') == exemplar.get('s') for v in checkboxes if int(v.get('r')[1:]) > 191)
    save(root / 'Reports/Workbook_Validation.json', dict(sheets=reports, placement_booleans=len(checkboxes),
         checked=sum(int(v.find(tag('v')).text) for v in checkboxes), changed_parts=changed,
         prior_placed_states_and_notes_exact=True, native_feature_parts_byte_exact=True,
         sha256=hashlib.sha256(target.read_bytes()).hexdigest(), output=str(target)))
    print('Verified workbook: 306 placement states; existing states, notes, styles and validation preserved.')


if __name__ == '__main__':
    main()
