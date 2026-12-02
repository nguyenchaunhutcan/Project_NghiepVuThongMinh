const zone = 'Asia/Bangkok';
export function formatSessionDate(value?: string | null): string {
  const day = value?.slice(0, 10) ?? '';
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day) || !Number.isFinite(Date.parse(day + 'T00:00:00Z')) || new Date(day+'T00:00:00Z').toISOString().slice(0,10)!==day) return 'Chưa rõ';
  return day.split('-').reverse().join('/');
}
export function formatSourceTime(value?: string | null): string {
  if (!value || !Number.isFinite(Date.parse(value))) return 'Chưa rõ';
  return new Intl.DateTimeFormat('vi-VN', { timeZone: zone, day:'2-digit',month:'2-digit',year:'numeric',hour:'2-digit',minute:'2-digit',hourCycle:'h23' }).format(new Date(value));
}
export function sessionStatus(value?: string | null, now = new Date()): string {
  if (formatSessionDate(value)==='Chưa rõ') return 'Chưa rõ phiên dữ liệu';
  const parts = new Intl.DateTimeFormat('en-CA',{timeZone:zone,year:'numeric',month:'2-digit',day:'2-digit',hour:'2-digit',hourCycle:'h23'}).formatToParts(now);
  const get=(type:string)=>parts.find(p=>p.type===type)?.value ?? '';
  const today=`${get('year')}-${get('month')}-${get('day')}`;
  const day=value!.slice(0,10);
  if(day>today) return 'Ngày dữ liệu cần kiểm tra';
  if(day===today && Number(get('hour'))<16) return 'Giá trong ngày có thể còn cập nhật';
  const end=new Date(today+'T00:00:00Z');
  if(Number(get('hour'))<16) end.setUTCDate(end.getUTCDate()-1);
  let missing=0;
  for(const cursor=new Date(end);cursor.toISOString().slice(0,10)>day && missing<2;cursor.setUTCDate(cursor.getUTCDate()-1)) if(cursor.getUTCDay()!==0&&cursor.getUTCDay()!==6) missing++;
  return missing>=2?'Cần kiểm tra cập nhật':missing===1?'Chưa có phiên mới':'Theo phiên tham chiếu';
}
