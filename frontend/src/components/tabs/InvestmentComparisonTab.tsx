import { RebalancePlan, UserProfile } from '../../types';
import { InvestmentComparison } from '../optimizer/InvestmentComparison';

export function InvestmentComparisonTab({ plan, profile }: {
  plan: RebalancePlan | null;
  profile: UserProfile | null;
}) {
  const targets = plan?.saaTargets ?? plan?.targetAllocations;
  return <InvestmentComparison riskScore={profile?.riskScore} currentWeights={targets ? [
    targets.STOCK ?? .35, targets.GOLD ?? .35, targets.SAVINGS ?? .2, targets.CASH ?? .1,
  ] : undefined} />;
}
