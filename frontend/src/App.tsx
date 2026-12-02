import { useTabRoute } from './navigation/useTabRoute';
import { InvestmentJourney } from './components/guidance/InvestmentJourney';
import { lazy, useState, useEffect } from 'react';
import { TabType, PortfolioValuation, RebalancePlan, UserProfile } from './types';
import { getPortfolioValuation, getRebalancePlan, getUserProfile, executeRebalancePlan } from './services/api';
import { Sidebar } from './components/layout/Sidebar';
import { Header } from './components/layout/Header';
import { AccountModal } from './components/auth/AccountModal';
import { AuthModal } from './components/auth/AuthModal';
import { RebalanceConfirmModal } from './components/trading/RebalanceConfirmModal';
import { useAuth } from './context/AuthContext';
import { useToast } from './context/ToastContext';

import { TabContent } from './components/layout/TabContent';

const OverviewTab = lazy(() => import('./components/tabs/OverviewTab').then(module => ({ default: module.OverviewTab })));
const MarketTab = lazy(() => import('./components/tabs/MarketTab').then(module => ({ default: module.MarketTab })));
const LedgerTab = lazy(() => import('./components/tabs/LedgerTab').then(module => ({ default: module.LedgerTab })));
const EquityAllocationTab = lazy(() => import('./components/tabs/EquityAllocationTab').then(module => ({ default: module.EquityAllocationTab })));
const TaaTab = lazy(() => import('./components/tabs/TaaTab').then(module => ({ default: module.TaaTab })));
const InvestmentComparisonTab = lazy(() => import('./components/tabs/InvestmentComparisonTab').then(module => ({ default: module.InvestmentComparisonTab })));
const SavingsTab = lazy(() => import('./components/tabs/SavingsTab').then(module => ({ default: module.SavingsTab })));
const SurveyTab = lazy(() => import('./components/tabs/SurveyTab').then(module => ({ default: module.SurveyTab })));
const CopilotTab = lazy(() => import('./components/tabs/CopilotTab').then(module => ({ default: module.CopilotTab })));

export default function App() {
  const { user: authUser, isAuthenticated, refreshUser } = useAuth();
  const toast = useToast();
  const [activeTab, setActiveTab] = useTabRoute();
  const [valuation, setValuation] = useState<PortfolioValuation | null>(null);
  const [plan, setPlan] = useState<RebalancePlan | null>(null);
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [confirmedExecution, setConfirmedExecution] = useState(false);
  const [executingRebalance, setExecutingRebalance] = useState(false);
  const [accountSection, setAccountSection] = useState<'profile' | 'security' | null>(null);
  const [isAuthModalOpen, setIsAuthModalOpen] = useState(false);
  const [isRebalanceModalOpen, setIsRebalanceModalOpen] = useState(false);
  const [isSidebarCollapsed, setIsSidebarCollapsed] = useState<boolean>(() => {
    try {
      return localStorage.getItem('sidebar_collapsed') === 'true';
    } catch {
      return false;
    }
  });

  const toggleSidebar = () => {
    setIsSidebarCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem('sidebar_collapsed', String(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  useEffect(() => { window.scrollTo(0, 0); }, [activeTab]);

  // Survey state (5 questions: 0, 7, 14, 20)
  const [surveyScores, setSurveyScores] = useState<number[]>([14, 14, 14, 14, 12]);

  const loadData = async () => {
    setLoading(true);
    try {
      const [valData, planData, profData] = await Promise.all([
        getPortfolioValuation(),
        getRebalancePlan(),
        getUserProfile(),
      ]);
      setValuation(valData);
      setPlan(planData);
      setProfile(profData);
      if (planData?.driftDetected) {
        setConfirmedExecution(false);
      }
    } catch (e) {
      console.error("Failed to load portfolio data", e);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [isAuthenticated]);

  const handleOpenRebalanceModal = () => {
    if (!isAuthenticated) {
      setIsAuthModalOpen(true);
      toast.warning(
        "Vui lòng đăng nhập để thực hiện tái cơ cấu danh mục tài sản.",
        "Yêu cầu xác thực danh tính"
      );
      return;
    }
    setIsRebalanceModalOpen(true);
  };

  const handleExecuteActualRebalance = async () => {
    setExecutingRebalance(true);
    try {
      if (!plan?.planToken) throw new Error('Vui lòng tải lại và xem kế hoạch trước khi xác nhận.');
      const res = await executeRebalancePlan(plan.planToken);
      setConfirmedExecution(res.updatedPlan?.driftDetected === false);
      setIsRebalanceModalOpen(false);
      await loadData();
      toast.success(
        "Đã ghi giao dịch tái cân bằng vào danh mục mô phỏng. Xem chi tiết trong Sổ giao dịch.",
        "Đã thực hiện mô phỏng"
      );
    } catch (err: any) {
      const errorMsg = err.message || String(err);
      if (
        errorMsg.includes("đăng nhập") ||
        errorMsg.includes("401") ||
        errorMsg.includes("Unauthorized")
      ) {
        setIsRebalanceModalOpen(false);
        setIsAuthModalOpen(true);
        toast.warning(
          "Vui lòng đăng nhập để thực hiện tái cơ cấu danh mục tài sản.",
          "Yêu cầu xác thực danh tính"
        );
      } else {
        toast.error(errorMsg, "Lỗi thực thi tái cơ cấu");
        setIsRebalanceModalOpen(false);
        await loadData();
      }
    } finally {
      setExecutingRebalance(false);
    }
  };

  const activeUserProfile = authUser || profile;

  return (
    <div className="min-h-screen bg-surface flex text-text-primary">
      {/* 1. Global Navigation Sidebar */}
      <Sidebar
        activeTab={activeTab}
        setActiveTab={setActiveTab}
        isCollapsed={isSidebarCollapsed}
        onToggleCollapse={toggleSidebar}
      />

      {/* 2. Main Content Wrapper */}
      <div
        className={`${
          isSidebarCollapsed ? 'md:ml-20' : 'md:ml-56'
        } transition-all duration-300 ease-in-out min-w-0 flex-1 flex flex-col min-h-screen`}
      >
        <Header
          activeTab={activeTab}
          profile={activeUserProfile}
          loading={loading}
          onRefresh={loadData}
          onOpenAuth={() => setIsAuthModalOpen(true)}
          onOpenAccount={setAccountSection}
        />

        <main className={`vnx-workspace px-4 pb-4 sm:px-8 sm:pb-8 pt-4 flex flex-col gap-6 flex-1 min-w-0`}>
          <label className="block md:hidden text-sm text-text-primary space-y-2">
            <span>Chuyển mục</span>
            <select value={activeTab} onChange={event => setActiveTab(event.target.value as TabType)} className="w-full rounded-lg bg-surface-container-low border border-border-subtle px-3 py-2">
              <optgroup label="Danh mục">
                <option value="overview">Tổng quan tài sản</option><option value="taa">Phân bổ danh mục</option>
                <option value="ledger">Sổ giao dịch</option><option value="savings">Sổ tiết kiệm</option>
              </optgroup>
              <optgroup label="Phân tích">
                <option value="market">Thị trường</option><option value="markowitz">Tối ưu cổ phiếu</option>
                <option value="comparison">So sánh đầu tư</option>
              </optgroup>
              <optgroup label="Cá nhân">
                <option value="survey">Khảo sát</option><option value="copilot">Cố vấn</option>
              </optgroup>
            </select>
          </label>
          {activeUserProfile?.email === `${activeUserProfile?.username}@demo.equifolio.test` &&
            ['demo_balanced', 'demo_growth', 'demo_defensive'].includes(activeUserProfile?.username ?? '') && (
              <p role="status" className="rounded-lg border border-border-subtle bg-surface-container-low px-4 py-3 text-sm text-text-primary">
                <strong>Tài khoản demo.</strong> Lịch sử danh mục, giao dịch và chỉ số hiệu suất là dữ liệu mô phỏng để kiểm thử.
              </p>
          )}
          {['overview','survey','taa'].includes(activeTab) && <InvestmentJourney userId={authUser?.id} plan={plan} activeTab={activeTab} onNavigate={setActiveTab} canViewPlan={!!plan?.planToken && !!plan.actions?.length && !loading && !executingRebalance} onViewPlan={()=>{setActiveTab('taa');handleOpenRebalanceModal();}}/>}
          <TabContent key={`content-${activeTab}`}>
          {activeTab === 'overview' && (
            <OverviewTab
              valuation={valuation}
              plan={plan}
              profile={activeUserProfile}
              confirmedExecution={confirmedExecution}
              onConfirmRebalance={handleOpenRebalanceModal}
              executing={executingRebalance}
              onNavigateToSurvey={() => setActiveTab('survey')}
              onTradeSuccess={loadData}
            />
          )}

          {activeTab === 'market' && (
            <MarketTab
              plan={plan}
              valuation={valuation}
              onTradeSuccess={loadData}
              onNavigateTab={(tab) => setActiveTab(tab as TabType)}
            />
          )}

          {activeTab === 'ledger' && <LedgerTab valuation={valuation} onRefresh={loadData} onNavigateToSavings={() => setActiveTab('savings')} />}

          {activeTab === 'markowitz' && <EquityAllocationTab key={authUser?.id ?? 'guest'}
            valuation={valuation} plan={plan} profile={profile} authenticated={isAuthenticated}
            onNavigate={setActiveTab} onLogin={() => setIsAuthModalOpen(true)} />}

          {activeTab === 'taa' && (
            <TaaTab
              plan={plan}
              profile={activeUserProfile}
              valuation={valuation}
              onRefreshData={async () => { setConfirmedExecution(false); await loadData(); }}
              onConfirmRebalance={handleOpenRebalanceModal}
              executing={executingRebalance}
            />
          )}

          {activeTab === 'comparison' && <InvestmentComparisonTab key={authUser?.id ?? 'guest'} plan={plan} profile={activeUserProfile} />}

          {activeTab === 'savings' && <SavingsTab onRefresh={loadData} />}

          {activeTab === 'survey' && (
            <SurveyTab
              authenticated={isAuthenticated}
              onLogin={()=>setIsAuthModalOpen(true)}
              surveyScores={surveyScores}
              setSurveyScores={setSurveyScores}
              onInvestmentSaved={async () => { setConfirmedExecution(false); await loadData(); }}
              onApplyProfile={async () => {
                setConfirmedExecution(false);
                await loadData();
                await refreshUser();
                setActiveTab('taa');
              }}
            />
          )}

          {activeTab === 'copilot' && <CopilotTab key={authUser?.id ?? 'guest'} />}
          </TabContent>
        </main>
      </div>

      {/* Rebalance Confirmation Modal with Early Withdrawal Warnings */}
      <RebalanceConfirmModal
        key={plan?.planToken ?? 'no-plan'}
        isOpen={isRebalanceModalOpen}
        onClose={() => setIsRebalanceModalOpen(false)}
        onConfirm={handleExecuteActualRebalance}
        plan={plan}
        executing={executingRebalance}
      />

      {accountSection && isAuthenticated && <AccountModal initialSection={accountSection}
        onClose={() => setAccountSection(null)} onUpdated={loadData}
        onPasswordChanged={() => { setAccountSection(null); setIsAuthModalOpen(true); toast.success('Đã đổi mật khẩu. Đăng nhập lại bằng mật khẩu mới.'); void loadData(); }} />}

      {/* Auth Modal for Login and Registration */}
      <AuthModal
        isOpen={isAuthModalOpen}
        onClose={() => setIsAuthModalOpen(false)}
        onSuccess={loadData}
      />
    </div>
  );
}
