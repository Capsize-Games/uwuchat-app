import { useQuota } from "../../hooks/useQuota";

interface UsageMeterProps {
  onRefreshRef?: React.MutableRefObject<(() => void) | null>;
}

export function UsageMeter({ onRefreshRef }: UsageMeterProps) {
  const quota = useQuota();

  if (onRefreshRef) onRefreshRef.current = quota.refresh;

  if (quota.loading && quota.turnsUsed === 0) return null;
  if (quota.isUnlimited) {
    return (
      <div className="usage-meter usage-meter--admin">
        Unlimited messages
      </div>
    );
  }
  if (!quota.turnsCap) return null;

  const pct = quota.pct;
  const isWarning = pct >= 80 && pct < 100;
  const isExhausted = pct >= 100;
  // Tierless, capped accounts are on the free allowance.
  const isFreeTier =
    quota.tier === null &&
    !quota.isUnlimited &&
    quota.turnsCap !== null;

  const cls = [
    "usage-meter",
    isWarning && "usage-meter--warning",
    isExhausted && "usage-meter--exhausted",
  ]
    .filter(Boolean)
    .join(" ");

  return (
    <div className={cls}>
      <div className="usage-meter__bar-track">
        <div
          className="usage-meter__bar-fill"
          // eslint-disable-next-line no-restricted-syntax -- computed dimension from state/prop
          style={{ width: `${Math.min(pct, 100)}%` }}
        />
      </div>
      <div className="usage-meter__label">
        {isExhausted
          ? isFreeTier
            ? "Free message limit reached — upgrade to keep chatting"
            : "Message limit reached"
          : (
            `${quota.turnsUsed} / ${quota.turnsCap} messages · ${Math.round(pct)}% used`
          )}
      </div>
    </div>
  );
}
