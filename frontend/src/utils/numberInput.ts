/** Display Vietnamese grouping without converting the editable value through a float. */
export function formatNumberInput(raw: string | number): string {
  if (typeof raw === 'number' && !Number.isFinite(raw)) return '';
  const [integer, fraction] = String(raw).split('.');
  const grouped = integer.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return grouped + (fraction !== undefined ? ',' + fraction : '');
}

/** The UI accepts dots as grouping and a comma as the decimal separator. */
export function parseNumberInput(display: string, decimals = 0): string | null {
  const candidate = display.trim().replace(/\s*(?:₫|VND)$/i, '');
  if (!/^-?[\d.,\s]*$/.test(candidate)) return null;
  // Keep a negative sign visible so min validation rejects it, never turn -5 into +5.
  if (candidate.includes(',') && candidate.lastIndexOf('.') > candidate.indexOf(',')) return null;
  const negative = candidate.startsWith('-');
  const clean = candidate.replace(/[^\d,]/g, '');
  const [whole = '', ...fractions] = clean.split(',');
  if (whole.length > 15) return null;
  const integer = whole.replace(/^0+(?=\d)/, '');
  const fraction = fractions.join('').slice(0, decimals);
  if (fractions.length > 1 || (decimals === 0 && fractions.length > 0)) return null;
  const decimal = decimals > 0 && fractions.length > 0 ? '.' + fraction : '';
  return (negative ? '-' : '') + (integer || (decimal ? '0' : '')) + decimal;
}

export function numberInputError(raw: string, min?: number | string, max?: number | string, step?: number | string): string {
  if (raw === '') return ''; // Native required validation handles the empty case.
  const value = Number(raw);
  if (!Number.isFinite(value) || raw === '-') return 'Nhập một số hợp lệ.';
  if (min !== undefined && value < Number(min)) return `Giá trị tối thiểu là ${formatNumberInput(min)}.`;
  if (max !== undefined && value > Number(max)) return `Giá trị tối đa là ${formatNumberInput(max)}.`;
  if (step !== undefined && step !== 'any' && Number(step) > 0) {
    const units = (value - Number(min ?? 0)) / Number(step);
    if (Math.abs(units - Math.round(units)) > 1e-7) return `Nhập theo bước ${formatNumberInput(step)}.`;
  }
  return '';
}
