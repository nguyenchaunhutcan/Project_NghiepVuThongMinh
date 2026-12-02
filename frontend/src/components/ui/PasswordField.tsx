import { useState, type InputHTMLAttributes } from 'react';
import { Eye, EyeOff } from 'lucide-react';
export const accountInput = 'w-full rounded-lg border border-border-subtle bg-surface-container-low px-3.5 py-3 text-sm text-text-primary outline-none focus:border-accent-emerald focus:ring-2 focus:ring-accent-emerald/15 disabled:opacity-60';
export const accountButton = 'inline-flex w-full items-center justify-center gap-2 rounded-lg bg-accent-emerald px-4 py-3 text-sm font-semibold text-white hover:opacity-90 disabled:opacity-50';
type Props = Omit<InputHTMLAttributes<HTMLInputElement>, 'type'> & { label: string; id: string };
export function PasswordField({ label, id, ...props }: Props) {
  const [visible, setVisible] = useState(false);
  return <div><label htmlFor={id} className="mb-2 block text-sm font-medium">{label}</label><div className="relative"><input {...props} id={id} type={visible ? 'text' : 'password'} className={`${accountInput} pr-12`}/><button type="button" aria-label={`${visible ? 'Ẩn' : 'Hiện'} ${label.toLowerCase()}`} aria-pressed={visible} onClick={() => setVisible(!visible)} className="absolute right-2 top-1/2 -translate-y-1/2 rounded-md p-2 text-text-secondary hover:text-text-primary">{visible ? <EyeOff size={17}/> : <Eye size={17}/>}</button></div></div>;
}
