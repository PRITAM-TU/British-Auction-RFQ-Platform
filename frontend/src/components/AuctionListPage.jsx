import React from 'react';
import { ArrowRight, Clock, Gavel, Plus, RefreshCw, Search, ShieldAlert, TrendingDown } from 'lucide-react';
import { StatusBadge, TriggerWindowBadge } from './StatusBadge';
import { TRIGGER_LABELS, formatCountdown, formatCurrency, formatDateTime } from '../utils/formatters';

const STATUS_TABS = ['All', 'Active', 'Closed', 'Force Closed', 'Scheduled'];

export default function AuctionListPage({
  rfqs,
  loading,
  error,
  statusFilter,
  onStatusFilterChange,
  search,
  onSearchChange,
  onRefresh,
  onSelectRfq,
  onOpenCreate,
  nowMs,
}) {
  const activeCount = rfqs.filter((r) => r.status === 'Active').length;
  const inWindowCount = rfqs.filter((r) => r.in_trigger_window).length;
  const totalBids = rfqs.reduce((sum, r) => sum + r.total_bids_count, 0);
  const totalExtensions = rfqs.reduce((sum, r) => sum + r.extension_count, 0);

  return (
    <div>
      <div
        style={{
          display: 'flex',
          flexWrap: 'wrap',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: 16,
          marginBottom: 20,
        }}
      >
        <div>
          <h1 style={{ margin: 0, fontSize: 24, fontWeight: 700, letterSpacing: '-0.02em' }}>
            British Auction RFQs
          </h1>
          <p style={{ margin: '4px 0 0', fontSize: 14, color: '#475569' }}>
            Real-time reverse bidding with automatic trigger-window extensions and forced close protection.
          </p>
        </div>

        <div style={{ display: 'flex', gap: 10 }}>
          <button className="btn btn-secondary" onClick={onRefresh} title="Refresh auctions">
            <RefreshCw size={15} /> Refresh
          </button>
          <button className="btn btn-primary" onClick={onOpenCreate}>
            <Plus size={16} /> Create British Auction RFQ
          </button>
        </div>
      </div>

      <div className="kpi-grid">
        <div className="kpi-card">
          <div className="kpi-label">Active Auctions</div>
          <div className="kpi-value">{activeCount}</div>
          <div className="kpi-hint">{rfqs.length} total RFQs in view</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">In Trigger Window</div>
          <div className="kpi-value" style={{ color: inWindowCount > 0 ? '#b45309' : undefined }}>
            {inWindowCount}
          </div>
          <div className="kpi-hint">Monitoring for late-bid extensions</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Total Quotes Submitted</div>
          <div className="kpi-value">{totalBids}</div>
          <div className="kpi-hint">Competitive supplier bids</div>
        </div>
        <div className="kpi-card">
          <div className="kpi-label">Auto-Extensions Triggered</div>
          <div className="kpi-value" style={{ color: '#4f46e5' }}>
            {totalExtensions}
          </div>
          <div className="kpi-hint">Capped at Forced Bid Close Time</div>
        </div>
      </div>

      <div className="card">
        <div className="card-header" style={{ flexWrap: 'wrap' }}>
          <div className="filter-pills">
            {STATUS_TABS.map((tab) => (
              <button
                key={tab}
                className={`pill ${statusFilter === tab ? 'active' : ''}`}
                onClick={() => onStatusFilterChange(tab)}
              >
                {tab}
              </button>
            ))}
          </div>

          <div className="search-box">
            <Search size={15} />
            <input
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder="Search RFQ name, ID, or L1 carrier..."
            />
          </div>
        </div>

        {error && (
          <div style={{ padding: 16 }}>
            <div className="alert alert-error">{error}</div>
          </div>
        )}

        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>RFQ Name / Reference ID</th>
                <th>Current Lowest Bid</th>
                <th>Current Bid Close Time</th>
                <th>Forced Close Time</th>
                <th>Auction Status</th>
                <th style={{ textAlign: 'right' }}>Action</th>
              </tr>
            </thead>
            <tbody>
              {loading && rfqs.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', padding: 36, color: '#64748b' }}>
                    Loading British Auctions...
                  </td>
                </tr>
              ) : rfqs.length === 0 ? (
                <tr>
                  <td colSpan={6} style={{ textAlign: 'center', padding: 36, color: '#64748b' }}>
                    No RFQs match the current filters.
                  </td>
                </tr>
              ) : (
                rfqs.map((rfq) => {
                  const wasExtended = rfq.extension_count > 0;
                  return (
                    <tr
                      key={rfq.id}
                      className="table-row-hover"
                      onClick={() => onSelectRfq(rfq.id)}
                    >
                      <td>
                        <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap' }}>
                          <span
                            className="mono"
                            style={{
                              fontSize: 12,
                              fontWeight: 700,
                              color: '#2563eb',
                              background: '#eff6ff',
                              padding: '2px 7px',
                              borderRadius: 6,
                            }}
                          >
                            {rfq.reference_id}
                          </span>
                          {rfq.in_trigger_window && <TriggerWindowBadge />}
                        </div>
                        <div style={{ fontWeight: 600, marginTop: 4 }}>{rfq.name}</div>
                        <div style={{ fontSize: 12, color: '#64748b', marginTop: 2 }}>
                          X={rfq.trigger_window_minutes}m · Y=+{rfq.extension_duration_minutes}m ·{' '}
                          {TRIGGER_LABELS[rfq.extension_trigger_type]}
                        </div>
                      </td>

                      <td>
                        {rfq.current_lowest_bid !== null ? (
                          <div>
                            <div
                              className="mono"
                              style={{ fontWeight: 700, fontSize: 15, color: '#059669' }}
                            >
                              {formatCurrency(rfq.current_lowest_bid, rfq.currency)}
                            </div>
                            <div style={{ fontSize: 12, color: '#475569', display: 'flex', alignItems: 'center', gap: 4 }}>
                              <TrendingDown size={12} color="#059669" />
                              L1: <strong>{rfq.current_l1_carrier}</strong> ({rfq.total_bids_count} bids)
                            </div>
                          </div>
                        ) : (
                          <span style={{ color: '#94a3b8', fontSize: 13 }}>No bids yet</span>
                        )}
                      </td>

                      <td>
                        <div className="mono" style={{ fontWeight: 600 }}>
                          {formatDateTime(rfq.current_bid_close_time)}
                        </div>
                        <div style={{ fontSize: 12, color: '#475569', marginTop: 3, display: 'flex', alignItems: 'center', gap: 6, flexWrap: 'wrap' }}>
                          {rfq.status === 'Active' && (
                            <span className="mono" style={{ color: rfq.in_trigger_window ? '#b45309' : '#0f172a', fontWeight: 600 }}>
                              <Clock size={11} style={{ verticalAlign: '-1px', marginRight: 3 }} />
                              {formatCountdown(rfq.current_bid_close_time, nowMs)}
                            </span>
                          )}
                          {wasExtended && (
                            <span className="badge badge-extended">
                              <Gavel size={11} /> +{rfq.extension_count} ext
                            </span>
                          )}
                        </div>
                      </td>

                      <td>
                        <div className="mono" style={{ fontWeight: 500 }}>
                          {formatDateTime(rfq.forced_bid_close_time)}
                        </div>
                        <div style={{ fontSize: 12, color: '#64748b', marginTop: 2, display: 'flex', alignItems: 'center', gap: 4 }}>
                          <ShieldAlert size={12} /> Hard ceiling
                        </div>
                      </td>

                      <td>
                        <StatusBadge status={rfq.status} />
                      </td>

                      <td style={{ textAlign: 'right' }}>
                        <button
                          className="btn btn-secondary btn-sm"
                          onClick={(e) => {
                            e.stopPropagation();
                            onSelectRfq(rfq.id);
                          }}
                        >
                          Details <ArrowRight size={14} />
                        </button>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
