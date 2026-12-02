export function passwordError(value: string): string {
  if (!value.trim() || [...value].length < 12) return 'Mật khẩu cần ít nhất 12 ký tự.';
  if (new TextEncoder().encode(value).length > 72) return 'Mật khẩu quá dài. Tối đa 72 byte; chữ có dấu có thể chiếm nhiều byte.';
  return '';
}
