import { simulateInvestments, type ComparisonData, type ComparisonOptions } from '../utils/investmentComparison';
self.onmessage = (event: MessageEvent<{ data: ComparisonData; options: ComparisonOptions }>) => {
  try { self.postMessage({ result: simulateInvestments(event.data.data, event.data.options) }); }
  catch (error) { self.postMessage({ error: error instanceof Error ? error.message : 'Chưa tính được mô phỏng.' }); }
};
