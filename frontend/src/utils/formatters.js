export const TRIGGER_LABELS = {
  BID_RECEIVED: 'Bid Received in Last X Minutes',
  ANY_RANK_CHANGE: 'Any Supplier Rank Change in Last X Minutes',
  L1_RANK_CHANGE: 'Lowest Bidder (L1) Rank Change in Last X Minutes',
};

export const TRIGGER_DESCRIPTIONS = {
  BID_RECEIVED: 'Extends whenever any supplier submits a new bid during the trigger window.',
  ANY_RANK_CHANGE: 'Extends only if the new bid changes any supplier ranking (e.g., L3 → L2 or L2 → L1) during the trigger window.',
  L1_RANK_CHANGE: 'Extends only when a new supplier becomes the lowest-priced bidder (L1) during the trigger window.',
};

export function formatCurrency(amount, currency = 'USD') {
  if (amount === null || amount === undefined) return '—';
  try {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency,
      maximumFractionDigits: 2,
    }).format(amount);
  } catch {
    return `${currency} ${Number(amount).toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }
}

export function formatDateTime(isoString) {
  if (!isoString) return '—';
  const d = new Date(isoString);
  return d.toLocaleString(undefined, {
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  });
}

export function formatDateOnly(isoString) {
  if (!isoString) return '—';
  const d = new Date(isoString);
  return d.toLocaleDateString(undefined, {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
  });
}

export function formatCountdown(targetIso, nowMs) {
  if (!targetIso) return '—';
  const diffSec = Math.floor((new Date(targetIso).getTime() - nowMs) / 1000);
  if (diffSec <= 0) return '00:00:00';
  const hrs = Math.floor(diffSec / 3600);
  const mins = Math.floor((diffSec % 3600) / 60);
  const secs = diffSec % 60;
  const pad = (n) => String(n).padStart(2, '0');
  if (hrs >= 24) {
    const days = Math.floor(hrs / 24);
    const remHrs = hrs % 24;
    return `${days}d ${pad(remHrs)}:${pad(mins)}:${pad(secs)}`;
  }
  return `${pad(hrs)}:${pad(mins)}:${pad(secs)}`;
}

export function toLocalInputValue(date) {
  const pad = (n) => String(n).padStart(2, '0');
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}`;
}
