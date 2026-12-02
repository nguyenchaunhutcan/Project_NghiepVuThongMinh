const definitions:Record<string,string>={
 NAV:'Giá trị tài sản ròng: tổng giá trị tài sản sau khi trừ nghĩa vụ phải trả.',
 ETF:'Quỹ hoán đổi danh mục. ETF theo chỉ số theo dõi một rổ chứng khoán; giá vẫn có thể giảm.',
 SAA:'Phân bổ chiến lược: tỷ trọng dài hạn bạn chọn làm mốc cho danh mục.',
 TAA:'Phân bổ theo tín hiệu thị trường: điều chỉnh quanh tỷ trọng dài hạn khi có dữ liệu phù hợp.',
 MA:'Trung bình giá của một số phiên. MA20, MA50 và MA200 tương ứng 20, 50 và 200 phiên; không bảo đảm hướng giá tiếp theo.',
 RSI:'Chỉ số động lượng từ 0 đến 100. Mốc 30/70 là tham chiếu, không phải lệnh mua hoặc bán.',
 'Điểm dự báo':'Điểm do mô hình tính để thể hiện xu hướng. Không mặc định là xác suất thắng hoặc lợi nhuận kỳ vọng; cần đọc ngày dữ liệu và kết quả kiểm định.'
};
export function Glossary({ terms }: {terms:string[]}) {
 return <details className="border-t border-border-subtle pt-4 text-xs text-text-secondary"><summary className="cursor-pointer font-medium">Giải thích thuật ngữ · {terms.join(', ')}</summary><dl className="mt-4 grid gap-4 sm:grid-cols-2">{terms.filter(t=>definitions[t]).map(term=><div key={term}><dt className="font-semibold text-text-primary"><abbr className="cursor-help no-underline" title={definitions[term]} tabIndex={0}>{term}</abbr></dt><dd className="mt-1 leading-relaxed">{definitions[term]}</dd></div>)}</dl></details>;
}
