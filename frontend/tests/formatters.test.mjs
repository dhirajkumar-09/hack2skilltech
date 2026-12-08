import assert from 'node:assert/strict';
import test from 'node:test';
import { formatCsvRow, sanitizeCsvCell, tokenizeInlineMarkdown } from '../src/utils/formatters.ts';

test('tokenizeInlineMarkdown splits text, bold, and code safely without interpreting HTML', () => {
  const line = 'Transfer **20 units** to `FAC-A` <script>alert(1)</script> immediately.';
  const tokens = tokenizeInlineMarkdown(line);

  assert.deepEqual(tokens, [
    { kind: 'text', value: 'Transfer ' },
    { kind: 'bold', value: '20 units' },
    { kind: 'text', value: ' to ' },
    { kind: 'code', value: 'FAC-A' },
    { kind: 'text', value: ' <script>alert(1)</script> immediately.' },
  ]);
});

test('tokenizeInlineMarkdown preserves empty-content markers as plain text', () => {
  const tokens = tokenizeInlineMarkdown('Empty ** and ` markers stay text.');
  assert.deepEqual(tokens, [{ kind: 'text', value: 'Empty ** and ` markers stay text.' }]);
});

test('sanitizeCsvCell prevents spreadsheet formula injection and escapes quotes', () => {
  assert.equal(sanitizeCsvCell('=CMD("calc")'), '"\'=CMD(""calc"")"');
  assert.equal(sanitizeCsvCell('+SUM(A1:A2)'), '"\'+SUM(A1:A2)"');
  assert.equal(sanitizeCsvCell('-2+3'), '"\'-2+3"');
  assert.equal(sanitizeCsvCell('@IMPORTXML()'), '"\'@IMPORTXML()"');
  assert.equal(sanitizeCsvCell('\t=1+1'), '"\'\t=1+1"');
  assert.equal(sanitizeCsvCell('\r=1+1'), '"\'\r=1+1"');
  assert.equal(sanitizeCsvCell('Insulin "100U"'), '"Insulin ""100U"""');
  assert.equal(sanitizeCsvCell('Facility A'), '"Facility A"');
});

test('formatCsvRow serializes mixed scalar cells with quoting and injection protection', () => {
  const row = formatCsvRow(['Medicine X', 'Facility A', 5, '=1+1', true]);
  assert.equal(row, '"Medicine X","Facility A","5","\'=1+1","true"');
});
