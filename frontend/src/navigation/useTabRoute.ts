import { useEffect, useState } from 'react';
import type { TabType } from '../types';

export const TAB_PATHS: Record<TabType, string> = {
  overview: '/app/tong-quan', taa: '/app/phan-bo-danh-muc',
  ledger: '/app/so-giao-dich', savings: '/app/so-tiet-kiem',
  market: '/app/thi-truong', markowitz: '/app/toi-uu-co-phieu',
  comparison: '/app/so-sanh-dau-tu', survey: '/app/khao-sat', copilot: '/app/co-van',
};
function readTab(): TabType {
  const pathname = window.location.pathname.replace(/\/+$/, '');
  return (Object.keys(TAB_PATHS) as TabType[]).find(tab => TAB_PATHS[tab] === pathname) ?? 'overview';
}
export function useTabRoute(): [TabType, (tab: TabType) => void] {
  const [activeTab, updateTab] = useState<TabType>(readTab);
  useEffect(() => {
    const sync = () => {
      const tab = readTab();
      const path = TAB_PATHS[tab];
      if (window.location.pathname !== path) window.history.replaceState(null, '', path + window.location.search + window.location.hash);
      updateTab(tab);
    };
    sync();
    window.addEventListener('popstate', sync);
    return () => window.removeEventListener('popstate', sync);
  }, []);
  const navigate = (tab: TabType) => {
    if (!Object.prototype.hasOwnProperty.call(TAB_PATHS, tab)) return;
    const path = TAB_PATHS[tab];
    if (window.location.pathname !== path) window.history.pushState(null, '', path);
    updateTab(tab);
  };
  return [activeTab, navigate];
}
