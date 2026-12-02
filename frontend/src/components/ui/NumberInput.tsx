import { useEffect, useLayoutEffect, useRef, useState, type InputHTMLAttributes } from 'react';
import { formatNumberInput, numberInputError, parseNumberInput } from '../../utils/numberInput';

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'type' | 'value' | 'onChange'> & {
  value: string | number;
  onValueChange: (raw: string) => void;
  decimalScale?: number;
};

/** Parents keep plain numeric strings/numbers; only the input display is grouped. */
export function NumberInput({ value, onValueChange, decimalScale = 0, min, max, step, onKeyDown, onPaste, ...props }: Props) {
  const [draft, setDraft] = useState(String(value));
  const input = useRef<HTMLInputElement>(null);
  const emitted = useRef(String(value));
  const pendingCaret = useRef<number | null>(null);
  useEffect(() => {
    // Preserve an empty field/trailing decimal while a numeric parent holds 0/1.
    if (String(value) !== emitted.current && !(typeof value === 'number' && Number(emitted.current) === value)) {
      setDraft(String(value));
      emitted.current = String(value);
    }
  }, [value]);
  useEffect(() => {
    input.current?.setCustomValidity(numberInputError(draft, min ?? 0, max, step));
  }, [draft, min, max, step]);
  useLayoutEffect(() => {
    const el = input.current;
    if (!el || pendingCaret.current === null) return;
    let digits = 0, position = 0;
    while (position < el.value.length && digits < pendingCaret.current) {
      if (el.value[position] !== '.') digits++;
      position++;
    }
    el.setSelectionRange(position, position);
    pendingCaret.current = null;
  }, [draft]);
  const commit = (display: string, caret: number) => {
    const raw = parseNumberInput(display, decimalScale);
    if (raw === null) {
      if (input.current) input.current.value = formatNumberInput(draft);
      return;
    }
    emitted.current = raw;
    pendingCaret.current = display.slice(0, caret).replace(/\./g, '').length;
    input.current?.setCustomValidity(numberInputError(raw, min ?? 0, max, step));
    setDraft(raw);
    onValueChange(raw);
  };
  return <input {...props} ref={input} type="text" inputMode={decimalScale > 0 ? 'decimal' : 'numeric'}
    value={formatNumberInput(draft)} min={min} max={max} step={step}
    onChange={event => {
      let display = event.target.value;
      const caret = event.target.selectionStart ?? display.length;
      const inserted = (event.nativeEvent as InputEvent).data;
      // Some mobile numeric keyboards emit a dot despite Vietnamese locale.
      if (decimalScale > 0 && inserted === '.') display = display.slice(0, caret - 1) + ',' + display.slice(caret);
      commit(display, caret);
    }}
    onPaste={event => {
      onPaste?.(event);
      if (event.defaultPrevented) return;
      const text = event.clipboardData.getData('text').trim().replace(/\s*(?:₫|VND)$/i, '');
      if (decimalScale === 0) {
        if (/^-?\d{1,3}(,\d{3})+$/.test(text)) {
          event.preventDefault();
          const el = event.currentTarget, start = el.selectionStart ?? 0, end = el.selectionEnd ?? start;
          commit(el.value.slice(0, start) + text.replace(/,/g, '.') + el.value.slice(end), start + text.length);
        } else if (text.includes('.') && !/^-?\d{1,3}(\.\d{3})+$/.test(text)) {
          // Do not silently turn an API decimal such as 5000000.00 into 500000000 VND.
          event.preventDefault();
          event.currentTarget.setCustomValidity('Dán số tiền nguyên, ví dụ 5.000.000.');
          event.currentTarget.reportValidity();
        }
        return;
      }
      // Accept an unambiguous decimal paste such as 1.5, while 1.000 remains grouped.
      if (/^-?\d+\.\d+$/.test(text) && !/^-?\d{1,3}(\.\d{3})+$/.test(text)) {
        event.preventDefault();
        const el = event.currentTarget, start = el.selectionStart ?? 0, end = el.selectionEnd ?? start;
        commit(el.value.slice(0, start) + text.replace('.', ',') + el.value.slice(end), start + text.length);
      }
    }}
    onKeyDown={event => {
      onKeyDown?.(event);
      if (event.defaultPrevented) return;
      const el = event.currentTarget, start = el.selectionStart ?? 0;
      if (start !== el.selectionEnd) return;
      if (event.key === 'Backspace' && el.value[start - 1] === '.') {
        event.preventDefault();
        commit(el.value.slice(0, start - 2) + el.value.slice(start), Math.max(0, start - 2));
      } else if (event.key === 'Delete' && el.value[start] === '.') {
        event.preventDefault();
        commit(el.value.slice(0, start) + el.value.slice(start + 2), start);
      }
    }} />;
}

/** Forms using FormData submit the canonical value, never the displayed separators. */
export function FormNumberInput({ name, defaultValue = '', ...props }: Omit<Props, 'value' | 'onValueChange' | 'defaultValue'> & {
  name: string;
  defaultValue?: string | number;
}) {
  const [value, setValue] = useState(String(defaultValue));
  return <>
    <NumberInput {...props} value={value} onValueChange={setValue} />
    <input type="hidden" name={name} value={value} disabled={props.disabled} />
  </>;
}
