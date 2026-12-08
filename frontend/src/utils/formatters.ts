/**
 * Shared pure formatting & sanitization helpers for Project MedSupply.
 */

export interface InlineToken {
  kind: 'text' | 'bold' | 'code';
  value: string;
}

/**
 * Tokenizes limited inline Markdown spans (**bold** and `code`) into typed
 * segments for safe React rendering without dangerouslySetInnerHTML.
 */
export function tokenizeInlineMarkdown(line: string): InlineToken[] {
  const parts = line.split(/(\*\*.*?\*\*|`.*?`)/g);
  const result: InlineToken[] = [];
  for (const part of parts) {
    if (!part) continue;
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      result.push({ kind: 'bold', value: part.slice(2, -2) });
    } else if (part.startsWith('`') && part.endsWith('`') && part.length > 2) {
      result.push({ kind: 'code', value: part.slice(1, -1) });
    } else {
      result.push({ kind: 'text', value: part });
    }
  }
  return result;
}

/**
 * Escapes CSV cell contents and neutralizes spreadsheet formula injection
 * (=, +, -, @, tab, CR) by prefixing a leading apostrophe inside double quotes.
 */
export function sanitizeCsvCell(raw: string): string {
  const safe = /^[=+\-@\t\r]/.test(raw) ? `'${raw}` : raw;
  return `"${safe.replace(/"/g, '""')}"`;
}

/**
 * Formats an array of scalar cell values into a formula-safe CSV line.
 */
export function formatCsvRow(cells: readonly (string | number | boolean)[]): string {
  return cells.map((cell) => sanitizeCsvCell(String(cell))).join(',');
}
