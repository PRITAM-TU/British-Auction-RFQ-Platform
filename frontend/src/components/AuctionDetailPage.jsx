import React, { useMemo, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  ArrowLeft,
  Award,
  CheckCircle2,
  Clock,
  Gavel,
  Lock,
  Send,
  Settings2,
  ShieldAlert,
  TrendingDown,
} from 'lucide-react';
import { api } from '../api';
import { StatusBadge, TriggerWindowBadge } from './StatusBadge';
import {
  TRIGGER_DESCRIPTIONS,
  TRIGGER_LABELS,
  formatCountdown,
  formatCurrency,
  formatDateOnly,
  formatDateTime,
} from '../utils/formatters';

function defaultValidityDate() {
  const d = new Date(Date.now() + 30 * 86400000);
  return d.toISOString().slice(0, 10);
}

export default function AuctionDetailPage({ rfq, onBack, onUpdated, nowMs }) {
  const [bidForm, setBidForm] = useState({
    carrier_name: '',
    freight_charges: '',
    origin_charges: '300',
    destination_charges: '350',
    transit_time_days: '24',
    quote_validity_date: defaultValidityDate(),
    notes: '',
  });
  const [submitting, setSubmitting] = useState(false);
  const [bidError, setBidError] = useState('');
  const [lastResult, setLastResult] = useState(null);
  const [forceClosing, setForceClosing] = useState(false);

  const totalPreview = useMemo(() => {
    const f = parseFloat(bidForm.freight_charges) || 0;
    const o = parseFloat(bidForm.origin_charges) || 0;
    const d = parseFloat(bidForm.destination_charges) || 0;
    return f + o + d;
  }, [bidForm.freight_charges, bidForm.origin_charges, bidForm.destination_charges]);

  const carrierSuggestions = useMemo(() => {
    const existing = rfq.supplier_rankings.map((s) => s.carrier_name);
    const defaults = ['Maersk Line', 'MSC Cargo', 'Hapag-Lloyd', 'CMA CGM', 'DHL Global Forwarding'];
    return Array.from(new Set([...existing, ...defaults])).slice(0, 6);
  }, [rfq.supplier_rankings]);

  const selectedCarrierBest = useMemo(() => {
    const key = bidForm.carrier_name.trim().toLowerCase();
    if (!key) return null;
    return rfq.supplier_rankings.find((s) => s.carrier_name.trim().toLowerCase() === key) || null;
  }, [bidForm.carrier_name, rfq.supplier_rankings]);

  const handleCarrierChipClick = (carrier) => {
    const existing = rfq.supplier_rankings.find(
      (s) => s.carrier_name.toLowerCase() === carrier.toLowerCase()
    );
    const targetFreight = existing
      ? Math.max(100, existing.freight_charges - 150)
      : rfq.current_lowest_bid
      ? Math.max(100, Math.round(rfq.current_lowest_bid - 650 - 100))
      : 2200;

    setBidForm((prev) => ({
      ...prev,
      carrier_name: carrier,
      freight_charges: String(targetFreight),
      origin_charges: existing ? String(existing.origin_charges) : '300',
      destination_charges: existing ? String(existing.destination_charges) : '350',
    }));
    setBidError('');
  };

  const handleSubmitBid = async (e) => {
    e.preventDefault();
    setBidError('');
    setLastResult(null);
    setSubmitting(true);
    try {
      const result = await api.submitBid(rfq.id, {
        carrier_name: bidForm.carrier_name.trim(),
        freight_charges: Number(bidForm.freight_charges),
        origin_charges: Number(bidForm.origin_charges),
        destination_charges: Number(bidForm.destination_charges),
        transit_time_days: Number(bidForm.transit_time_days),
        quote_validity_date: new Date(`${bidForm.quote_validity_date}T23:59:59`).toISOString(),
        notes: bidForm.notes.trim() || null,
      });
      setLastResult(result);
      onUpdated(result.rfq);
      setBidForm((prev) => ({ ...prev, notes: '' }));
    } catch (err) {
      setBidError(err.message || 'Failed to submit bid');
    } finally {
      setSubmitting(false);
    }
  };

  const handleForceClose = async () => {
    if (!window.confirm('Force close this British Auction immediately? No further bids will be accepted.')) {
      return;
    }
    setForceClosing(true);
    try {
      const updated = await api.forceCloseRfq(rfq.id, 'Force closed from Auction Details dashboard.');
      onUpdated(updated);
    } catch (err) {
      setBidError(err.message || 'Failed to force close auction');
    } finally {
      setForceClosing(false);
    }
  };

  const isActive = rfq.status === 'Active';
  const headroomMin = Math.max(
    0,
    Math.round((new Date(rfq.forced_bid_close_time) - new Date(rfq.current_bid_close_time)) / 60000)
  );

  return (
    <div>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 12,
          marginBottom: 18,
        }}
      >
        <div>
          <button className="btn btn-secondary btn-sm" onClick={onBack} style={{ marginBottom: 10 }}>
            <ArrowLeft size={14} /> Back to Auctions
          </button>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <span
              className="mono"
              style={{
                fontSize: 13,
                fontWeight: 700,
                color: '#2563eb',
                background: '#eff6ff',
                padding: '3px 9px',
                borderRadius: 6,
              }}
            >
              {rfq.reference_id}
            </span>
            <StatusBadge status={rfq.status} />
            {rfq.in_trigger_window && <TriggerWindowBadge />}
            {rfq.extension_count > 0 && (
              <span className="badge badge-extended">
                <Gavel size={12} /> Extended {rfq.extension_count}x
              </span>
            )}
          </div>

          <h1 style={{ margin: '8px 0 4px', fontSize: 22, fontWeight: 700 }}>{rfq.name}</h1>
          {rfq.description && (
            <p style={{ margin: 0, fontSize: 14, color: '#475569' }}>{rfq.description}</p>
          )}
        </div>

        {(rfq.status === 'Active' || rfq.status === 'Scheduled') && (
          <button
            className="btn btn-danger"
            onClick={handleForceClose}
            disabled={forceClosing}
          >
            <Lock size={15} /> {forceClosing ? 'Force Closing...' : 'Force Close Auction'}
          </button>
        )}
      </div>

      {/* Telemetry Strip */}
      <div className="stat-strip">
        <div className={`stat-box ${rfq.current_lowest_bid ? 'highlight-emerald' : ''}`}>
          <div className="kpi-label">Current Lowest Bid (L1)</div>
          <div className="kpi-value mono" style={{ fontSize: 22, color: '#059669' }}>
            {rfq.current_lowest_bid !== null
              ? formatCurrency(rfq.current_lowest_bid, rfq.currency)
              : 'No bids'}
          </div>
          <div className="kpi-hint">
            {rfq.current_l1_carrier
              ? `Leader: ${rfq.current_l1_carrier} (${rfq.unique_suppliers_count} suppliers)`
              : 'Awaiting first supplier quote'}
          </div>
        </div>

        <div className={`stat-box ${rfq.in_trigger_window ? 'highlight-amber' : ''}`}>
          <div className="kpi-label">Current Bid Close Time</div>
          <div className="kpi-value mono" style={{ fontSize: 22 }}>
            {isActive ? formatCountdown(rfq.current_bid_close_time, nowMs) : rfq.status}
          </div>
          <div className="kpi-hint">
            {formatDateTime(rfq.current_bid_close_time)}
            {rfq.extension_count > 0 && (
              <span style={{ display: 'block', color: '#4f46e5' }}>
                Original: {formatDateTime(rfq.initial_bid_close_time)}
              </span>
            )}
          </div>
        </div>

        <div className="stat-box">
          <div className="kpi-label">Trigger Window (X={rfq.trigger_window_minutes}m)</div>
          <div
            className="kpi-value"
            style={{
              fontSize: 18,
              color: rfq.in_trigger_window ? '#b45309' : '#0f172a',
              marginTop: 8,
            }}
          >
            {rfq.in_trigger_window
              ? 'ACTIVE NOW'
              : isActive
              ? `Starts in ${formatCountdown(rfq.trigger_window_start, nowMs)}`
              : 'Inactive'}
          </div>
          <div className="kpi-hint">Window starts {formatDateTime(rfq.trigger_window_start)}</div>
        </div>

        <div className="stat-box">
          <div className="kpi-label">Forced Bid Close (Hard Cap)</div>
          <div className="kpi-value mono" style={{ fontSize: 18, marginTop: 8 }}>
            {formatDateTime(rfq.forced_bid_close_time)}
          </div>
          <div className="kpi-hint">
            {headroomMin > 0
              ? `${headroomMin} min extension headroom left`
              : 'Reached forced close ceiling'}
          </div>
        </div>
      </div>

      {/* Auction Configuration Card */}
      <div className="card" style={{ marginBottom: 20 }}>
        <div className="card-header">
          <h2 className="card-title">
            <Settings2 size={16} /> British Auction Configuration & Logistics Schedule
          </h2>
          <span style={{ fontSize: 12, color: '#64748b' }}>
            Pickup / Service Date: <strong>{formatDateOnly(rfq.pickup_service_date)}</strong>
          </span>
        </div>
        <div
          className="card-body"
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
            gap: 16,
          }}
        >
          <div>
            <div className="kpi-label">Trigger Window (X)</div>
            <div style={{ fontWeight: 700, fontSize: 16, marginTop: 4 }}>
              {rfq.trigger_window_minutes} minutes
            </div>
            <div style={{ fontSize: 12, color: '#64748b' }}>Monitored prior to Current Close</div>
          </div>
          <div>
            <div className="kpi-label">Extension Duration (Y)</div>
            <div style={{ fontWeight: 700, fontSize: 16, marginTop: 4 }}>
              +{rfq.extension_duration_minutes} minutes
            </div>
            <div style={{ fontSize: 12, color: '#64748b' }}>Added per qualifying trigger</div>
          </div>
          <div>
            <div className="kpi-label">Extension Trigger Rule</div>
            <div style={{ fontWeight: 700, fontSize: 15, marginTop: 4 }}>
              {TRIGGER_LABELS[rfq.extension_trigger_type]}
            </div>
            <div style={{ fontSize: 12, color: '#64748b' }}>
              {TRIGGER_DESCRIPTIONS[rfq.extension_trigger_type]}
            </div>
          </div>
          <div>
            <div className="kpi-label">Bid Window</div>
            <div style={{ fontSize: 13, marginTop: 4 }}>
              <strong>Start:</strong> {formatDateTime(rfq.bid_start_time)}
            </div>
            <div style={{ fontSize: 13 }}>
              <strong>Initial Close:</strong> {formatDateTime(rfq.initial_bid_close_time)}
            </div>
          </div>
        </div>
      </div>

      {/* Main Two-Column Content */}
      <div className="detail-grid">
        <div className="stack">
          {/* Supplier Ranking Leaderboard */}
          <div className="card">
            <div className="card-header">
              <h2 className="card-title">
                <Award size={16} color="#059669" /> Supplier Ranking (L1, L2, L3...)
              </h2>
              <span style={{ fontSize: 12, color: '#64748b' }}>
                Ranked by each supplier&apos;s lowest quote
              </span>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Rank</th>
                    <th>Carrier / Supplier</th>
                    <th>Lowest Total</th>
                    <th>Charges Breakdown</th>
                    <th>Transit</th>
                    <th>Quote Validity</th>
                  </tr>
                </thead>
                <tbody>
                  {rfq.supplier_rankings.length === 0 ? (
                    <tr>
                      <td colSpan={6} style={{ textAlign: 'center', padding: 28, color: '#64748b' }}>
                        No supplier rankings yet. Submit the first quote to establish L1.
                      </td>
                    </tr>
                  ) : (
                    rfq.supplier_rankings.map((item) => (
                      <tr key={item.carrier_name}>
                        <td>
                          <span
                            className={`rank-badge ${
                              item.rank === 1
                                ? 'rank-l1'
                                : item.rank === 2
                                ? 'rank-l2'
                                : 'rank-other'
                            }`}
                          >
                            {item.rank_label}
                          </span>
                        </td>
                        <td>
                          <div style={{ fontWeight: 600 }}>{item.carrier_name}</div>
                          <div style={{ fontSize: 12, color: '#64748b' }}>
                            {item.bid_count} {item.bid_count === 1 ? 'bid' : 'bids'} submitted
                          </div>
                        </td>
                        <td className="mono" style={{ fontWeight: 700, color: item.rank === 1 ? '#059669' : '#0f172a' }}>
                          {formatCurrency(item.lowest_total_price, rfq.currency)}
                        </td>
                        <td style={{ fontSize: 12, color: '#475569' }}>
                          <div>Freight: {formatCurrency(item.freight_charges, rfq.currency)}</div>
                          <div>
                            Origin: {formatCurrency(item.origin_charges, rfq.currency)} · Dest:{' '}
                            {formatCurrency(item.destination_charges, rfq.currency)}
                          </div>
                        </td>
                        <td>{item.transit_time_days} days</td>
                        <td style={{ fontSize: 13 }}>{formatDateOnly(item.quote_validity_date)}</td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>

          {/* All Supplier Bids Sorted by Price */}
          <div className="card">
            <div className="card-header">
              <h2 className="card-title">
                <TrendingDown size={16} /> All Supplier Bids (Sorted by Price)
              </h2>
              <span style={{ fontSize: 12, color: '#64748b' }}>
                {rfq.all_bids.length} total quotes
              </span>
            </div>
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Price</th>
                    <th>Carrier</th>
                    <th>Freight / Origin / Dest</th>
                    <th>Transit & Validity</th>
                    <th>Submitted</th>
                  </tr>
                </thead>
                <tbody>
                  {rfq.all_bids.length === 0 ? (
                    <tr>
                      <td colSpan={5} style={{ textAlign: 'center', padding: 28, color: '#64748b' }}>
                        No bids submitted yet.
                      </td>
                    </tr>
                  ) : (
                    rfq.all_bids.map((bid) => (
                      <tr key={bid.id}>
                        <td>
                          <div className="mono" style={{ fontWeight: 700 }}>
                            {formatCurrency(bid.total_price, rfq.currency)}
                          </div>
                          {bid.is_supplier_best_bid && bid.current_supplier_rank_label && (
                            <span
                              className={`rank-badge ${
                                bid.current_supplier_rank === 1
                                  ? 'rank-l1'
                                  : bid.current_supplier_rank === 2
                                  ? 'rank-l2'
                                  : 'rank-other'
                              }`}
                              style={{ marginTop: 4 }}
                            >
                              {bid.current_supplier_rank_label} Best
                            </span>
                          )}
                        </td>
                        <td>
                          <div style={{ fontWeight: 600 }}>{bid.carrier_name}</div>
                          {bid.triggered_extension && (
                            <span className="badge badge-extended" style={{ marginTop: 4 }}>
                              <Gavel size={11} /> Extended Close
                            </span>
                          )}
                          {bid.notes && (
                            <div style={{ fontSize: 12, color: '#64748b', marginTop: 3 }}>
                              {bid.notes}
                            </div>
                          )}
                        </td>
                        <td className="mono" style={{ fontSize: 12, color: '#475569' }}>
                          <div>F: {formatCurrency(bid.freight_charges, rfq.currency)}</div>
                          <div>O: {formatCurrency(bid.origin_charges, rfq.currency)}</div>
                          <div>D: {formatCurrency(bid.destination_charges, rfq.currency)}</div>
                        </td>
                        <td style={{ fontSize: 12 }}>
                          <div>
                            <strong>{bid.transit_time_days} days</strong> transit
                          </div>
                          <div style={{ color: '#64748b' }}>
                            Valid until {formatDateOnly(bid.quote_validity_date)}
                          </div>
                        </td>
                        <td style={{ fontSize: 12, color: '#475569' }}>
                          {formatDateTime(bid.submitted_at)}
                        </td>
                      </tr>
                    ))
                  )}
                </tbody>
              </table>
            </div>
          </div>
        </div>

        {/* Right Column: Submit Quote + Activity Log */}
        <div className="stack">
          <div className="card">
            <div className="card-header">
              <h2 className="card-title">
                <Send size={16} color="#2563eb" /> Submit Supplier Quote
              </h2>
              {isActive && rfq.in_trigger_window && <TriggerWindowBadge />}
            </div>

            <div className="card-body">
              {!isActive ? (
                <div className="alert alert-warning">
                  <ShieldAlert size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                  <div>
                    This auction is currently <strong>{rfq.status}</strong>. Bidding is closed.
                  </div>
                </div>
              ) : (
                <form onSubmit={handleSubmitBid}>
                  {rfq.in_trigger_window && (
                    <div className="alert alert-info" style={{ marginBottom: 14 }}>
                      <AlertTriangle size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                      <div>
                        <strong>Trigger Window Active!</strong> Qualifying bids under{' '}
                        <strong>{TRIGGER_LABELS[rfq.extension_trigger_type]}</strong> will extend
                        close by <strong>+{rfq.extension_duration_minutes}m</strong> (up to{' '}
                        {formatDateTime(rfq.forced_bid_close_time)}).
                      </div>
                    </div>
                  )}

                  {lastResult && (
                    <div
                      className={`alert ${
                        lastResult.extension_triggered ? 'alert-info' : 'alert-success'
                      }`}
                      style={{ marginBottom: 14 }}
                    >
                      <CheckCircle2 size={16} style={{ flexShrink: 0, marginTop: 2 }} />
                      <div>
                        <strong>
                          Bid submitted ({formatCurrency(lastResult.bid.total_price, rfq.currency)})
                        </strong>
                        {lastResult.extension_triggered ? (
                          <div style={{ marginTop: 4 }}>
                            Auction extended to{' '}
                            <strong>{formatDateTime(lastResult.new_close_time)}</strong>.{' '}
                            {lastResult.extension_reason}
                          </div>
                        ) : (
                          <div style={{ marginTop: 4 }}>
                            No time extension triggered ({TRIGGER_LABELS[rfq.extension_trigger_type]}).
                          </div>
                        )}
                      </div>
                    </div>
                  )}

                  {bidError && (
                    <div className="alert alert-error" style={{ marginBottom: 14 }}>
                      {bidError}
                    </div>
                  )}

                  <div style={{ marginBottom: 12 }}>
                    <div style={{ fontSize: 12, color: '#64748b', marginBottom: 6 }}>
                      Quick-select carrier (auto-calculates lower freight):
                    </div>
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: 6 }}>
                      {carrierSuggestions.map((c) => (
                        <button
                          key={c}
                          type="button"
                          className="chip"
                          onClick={() => handleCarrierChipClick(c)}
                        >
                          {c}
                        </button>
                      ))}
                    </div>
                  </div>

                  <div className="form-grid">
                    <div className="form-group full">
                      <label className="form-label">Carrier / Supplier Name *</label>
                      <input
                        className="form-input"
                        required
                        value={bidForm.carrier_name}
                        onChange={(e) => setBidForm({ ...bidForm, carrier_name: e.target.value })}
                        placeholder="e.g., Maersk Line"
                      />
                      {selectedCarrierBest && (
                        <span style={{ fontSize: 12, color: '#475569' }}>
                          Current best for {selectedCarrierBest.carrier_name}:{' '}
                          <strong>
                            {formatCurrency(selectedCarrierBest.lowest_total_price, rfq.currency)}
                          </strong>{' '}
                          ({selectedCarrierBest.rank_label}). New bid must be strictly lower.
                        </span>
                      )}
                    </div>

                    <div className="form-group">
                      <label className="form-label">Freight Charges *</label>
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        className="form-input"
                        required
                        value={bidForm.freight_charges}
                        onChange={(e) => setBidForm({ ...bidForm, freight_charges: e.target.value })}
                        placeholder="2200"
                      />
                    </div>

                    <div className="form-group">
                      <label className="form-label">Origin Charges *</label>
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        className="form-input"
                        required
                        value={bidForm.origin_charges}
                        onChange={(e) => setBidForm({ ...bidForm, origin_charges: e.target.value })}
                      />
                    </div>

                    <div className="form-group">
                      <label className="form-label">Destination Charges *</label>
                      <input
                        type="number"
                        step="0.01"
                        min="0"
                        className="form-input"
                        required
                        value={bidForm.destination_charges}
                        onChange={(e) =>
                          setBidForm({ ...bidForm, destination_charges: e.target.value })
                        }
                      />
                    </div>

                    <div className="form-group">
                      <label className="form-label">Transit Time (Days) *</label>
                      <input
                        type="number"
                        min="1"
                        max="365"
                        className="form-input"
                        required
                        value={bidForm.transit_time_days}
                        onChange={(e) => setBidForm({ ...bidForm, transit_time_days: e.target.value })}
                      />
                    </div>

                    <div className="form-group full">
                      <label className="form-label">Validity of Quote *</label>
                      <input
                        type="date"
                        className="form-input"
                        required
                        value={bidForm.quote_validity_date}
                        onChange={(e) =>
                          setBidForm({ ...bidForm, quote_validity_date: e.target.value })
                        }
                      />
                    </div>

                    <div className="form-group full">
                      <label className="form-label">Quote Notes (Optional)</label>
                      <input
                        className="form-input"
                        value={bidForm.notes}
                        onChange={(e) => setBidForm({ ...bidForm, notes: e.target.value })}
                        placeholder="Free time, routing, vessel schedule..."
                      />
                    </div>
                  </div>

                  <div
                    style={{
                      marginTop: 14,
                      padding: '10px 14px',
                      borderRadius: 8,
                      background: '#f8fafc',
                      border: '1px solid #e2e8f0',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                    }}
                  >
                    <span style={{ fontSize: 13, fontWeight: 600, color: '#475569' }}>
                      Total Quote Price
                    </span>
                    <span className="mono" style={{ fontSize: 18, fontWeight: 700, color: '#0f172a' }}>
                      {formatCurrency(totalPreview, rfq.currency)}
                    </span>
                  </div>

                  <button
                    type="submit"
                    className="btn btn-primary"
                    style={{ width: '100%', marginTop: 14 }}
                    disabled={submitting}
                  >
                    <Send size={15} /> {submitting ? 'Submitting Quote...' : 'Submit Competitive Bid'}
                  </button>
                </form>
              )}
            </div>
          </div>

          {/* Activity Log */}
          <div className="card">
            <div className="card-header">
              <h2 className="card-title">
                <Activity size={16} /> Auction Activity Log
              </h2>
              <span style={{ fontSize: 12, color: '#64748b' }}>
                {rfq.activity_logs.length} events
              </span>
            </div>

            <div className="card-body">
              <div className="timeline">
                {rfq.activity_logs.map((log) => {
                  const isExt = log.event_type === 'AUCTION_EXTENDED';
                  const isFc = log.event_type === 'FORCE_CLOSED';
                  return (
                    <div
                      key={log.id}
                      className={`timeline-item ${isExt ? 'extended' : ''} ${
                        isFc ? 'force-closed' : ''
                      }`}
                    >
                      <div
                        style={{
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: 8,
                          marginBottom: 4,
                        }}
                      >
                        <span
                          style={{
                            fontSize: 11,
                            fontWeight: 700,
                            letterSpacing: '0.04em',
                            textTransform: 'uppercase',
                            color: isExt ? '#4f46e5' : isFc ? '#dc2626' : '#475569',
                          }}
                        >
                          {log.event_type.replace(/_/g, ' ')}
                        </span>
                        <span style={{ fontSize: 11, color: '#64748b' }}>
                          <Clock size={10} style={{ verticalAlign: '-1px', marginRight: 3 }} />
                          {formatDateTime(log.created_at)}
                        </span>
                      </div>

                      <div style={{ fontSize: 13, fontWeight: 600, color: '#0f172a' }}>
                        {log.message}
                      </div>

                      {log.reason && (
                        <div style={{ fontSize: 12, color: '#334155', marginTop: 5 }}>
                          <strong>Reason:</strong> {log.reason}
                        </div>
                      )}

                      {isExt && log.previous_close_time && log.new_close_time && (
                        <div
                          className="mono"
                          style={{
                            fontSize: 11,
                            color: '#4338ca',
                            marginTop: 6,
                            paddingTop: 6,
                            borderTop: '1px dashed #c7d2fe',
                          }}
                        >
                          {formatDateTime(log.previous_close_time)} →{' '}
                          {formatDateTime(log.new_close_time)} (+{log.extension_minutes_added}m)
                        </div>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
