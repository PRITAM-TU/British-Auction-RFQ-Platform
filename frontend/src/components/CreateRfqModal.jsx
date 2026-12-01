import React, { useState } from 'react';
import { Sparkles, X } from 'lucide-react';
import { api } from '../api';
import { TRIGGER_DESCRIPTIONS, toLocalInputValue } from '../utils/formatters';

function buildInitialState() {
  const now = new Date();
  const start = new Date(now.getTime() - 5 * 60000);
  const close = new Date(now.getTime() + 8 * 60000);
  const forced = new Date(now.getTime() + 23 * 60000);
  const pickup = new Date(now.getTime() + 7 * 86400000);
  const randomSuffix = Math.floor(100 + Math.random() * 900);

  return {
    reference_id: `RFQ-2026-${randomSuffix}`,
    name: '',
    description: '',
    currency: 'USD',
    is_british_auction: true,
    bid_start_time: toLocalInputValue(start),
    bid_close_time: toLocalInputValue(close),
    forced_bid_close_time: toLocalInputValue(forced),
    pickup_service_date: toLocalInputValue(pickup),
    trigger_window_minutes: 10,
    extension_duration_minutes: 5,
    extension_trigger_type: 'BID_RECEIVED',
  };
}

export default function CreateRfqModal({ onClose, onCreated }) {
  const [form, setForm] = useState(buildInitialState);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  const update = (field, value) => {
    setForm((prev) => ({ ...prev, [field]: value }));
    setError('');
  };

  const applyDemoPreset = () => {
    const now = new Date();
    const start = new Date(now.getTime() - 5 * 60000);
    const close = new Date(now.getTime() + 7 * 60000);
    const forced = new Date(now.getTime() + 19 * 60000);
    const pickup = new Date(now.getTime() + 10 * 86400000);
    setForm((prev) => ({
      ...prev,
      name: prev.name || 'Ningbo (CNNGB) → Antwerp (BEANR) 40\'HC Freight',
      description: 'Live British Auction configured inside its 10-minute trigger window.',
      bid_start_time: toLocalInputValue(start),
      bid_close_time: toLocalInputValue(close),
      forced_bid_close_time: toLocalInputValue(forced),
      pickup_service_date: toLocalInputValue(pickup),
      trigger_window_minutes: 10,
      extension_duration_minutes: 5,
    }));
    setError('');
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');

    const startDate = new Date(form.bid_start_time);
    const closeDate = new Date(form.bid_close_time);
    const forcedDate = new Date(form.forced_bid_close_time);
    const pickupDate = new Date(form.pickup_service_date);

    if (closeDate <= startDate) {
      setError('Bid Close Date & Time must be strictly later than Bid Start Date & Time.');
      return;
    }
    if (forcedDate <= closeDate) {
      setError('Forced Bid Close Date & Time must be strictly later than Bid Close Date & Time.');
      return;
    }

    setSubmitting(true);
    try {
      const created = await api.createRfq({
        reference_id: form.reference_id.trim(),
        name: form.name.trim(),
        description: form.description.trim() || null,
        currency: form.currency,
        is_british_auction: form.is_british_auction,
        bid_start_time: startDate.toISOString(),
        bid_close_time: closeDate.toISOString(),
        forced_bid_close_time: forcedDate.toISOString(),
        pickup_service_date: pickupDate.toISOString(),
        trigger_window_minutes: Number(form.trigger_window_minutes),
        extension_duration_minutes: Number(form.extension_duration_minutes),
        extension_trigger_type: form.extension_trigger_type,
      });
      onCreated(created);
    } catch (err) {
      setError(err.message || 'Failed to create RFQ');
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="modal-backdrop" onClick={onClose}>
      <div className="modal" onClick={(e) => e.stopPropagation()}>
        <div className="card-header">
          <h2 className="card-title">Create British Auction RFQ</h2>
          <div style={{ display: 'flex', gap: 8 }}>
            <button type="button" className="btn btn-secondary btn-sm" onClick={applyDemoPreset}>
              <Sparkles size={14} /> Fill Live Window Demo
            </button>
            <button type="button" className="btn btn-secondary btn-sm" onClick={onClose}>
              <X size={16} />
            </button>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="card-body">
          {error && (
            <div className="alert alert-error" style={{ marginBottom: 16 }}>
              {error}
            </div>
          )}

          <div className="form-grid">
            <div className="form-group">
              <label className="form-label">RFQ Reference ID *</label>
              <input
                className="form-input"
                required
                value={form.reference_id}
                onChange={(e) => update('reference_id', e.target.value)}
                placeholder="e.g., RFQ-2026-205"
              />
            </div>

            <div className="form-group">
              <label className="form-label">Currency *</label>
              <select
                className="form-select"
                value={form.currency}
                onChange={(e) => update('currency', e.target.value)}
              >
                <option value="USD">USD ($)</option>
                <option value="EUR">EUR (€)</option>
                <option value="GBP">GBP (£)</option>
                <option value="INR">INR (₹)</option>
              </select>
            </div>

            <div className="form-group full">
              <label className="form-label">RFQ Name / Shipment Title *</label>
              <input
                className="form-input"
                required
                value={form.name}
                onChange={(e) => update('name', e.target.value)}
                placeholder="e.g., Shanghai to Rotterdam 40'HC FCL Ocean Freight"
              />
            </div>

            <div className="form-group full">
              <label className="form-label">Description / Scope</label>
              <textarea
                className="form-textarea"
                rows={2}
                value={form.description}
                onChange={(e) => update('description', e.target.value)}
                placeholder="Cargo details, Incoterms, special handling requirements..."
              />
            </div>

            <div className="form-group">
              <label className="form-label">Bid Start Date & Time *</label>
              <input
                type="datetime-local"
                className="form-input"
                required
                value={form.bid_start_time}
                onChange={(e) => update('bid_start_time', e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Bid Close Date & Time *</label>
              <input
                type="datetime-local"
                className="form-input"
                required
                value={form.bid_close_time}
                onChange={(e) => update('bid_close_time', e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Forced Bid Close Date & Time * (Hard Ceiling)</label>
              <input
                type="datetime-local"
                className="form-input"
                required
                value={form.forced_bid_close_time}
                onChange={(e) => update('forced_bid_close_time', e.target.value)}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Pickup / Service Date *</label>
              <input
                type="datetime-local"
                className="form-input"
                required
                value={form.pickup_service_date}
                onChange={(e) => update('pickup_service_date', e.target.value)}
              />
            </div>

            <div className="form-group full" style={{ marginTop: 6 }}>
              <label
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: 10,
                  padding: '10px 14px',
                  background: '#f8fafc',
                  border: '1px solid #e2e8f0',
                  borderRadius: 8,
                  cursor: 'pointer',
                }}
              >
                <input
                  type="checkbox"
                  checked={form.is_british_auction}
                  onChange={(e) => update('is_british_auction', e.target.checked)}
                />
                <div>
                  <div style={{ fontWeight: 600, fontSize: 14 }}>
                    Enable British Auction Auto-Extension Rules
                  </div>
                  <div style={{ fontSize: 12, color: '#64748b' }}>
                    Automatically extend Bid Close Time when qualifying bidding activity occurs near close.
                  </div>
                </div>
              </label>
            </div>

            {form.is_british_auction && (
              <>
                <div className="form-group">
                  <label className="form-label">Trigger Window (X Minutes) *</label>
                  <input
                    type="number"
                    min={1}
                    max={1440}
                    className="form-input"
                    required
                    value={form.trigger_window_minutes}
                    onChange={(e) => update('trigger_window_minutes', e.target.value)}
                  />
                </div>

                <div className="form-group">
                  <label className="form-label">Extension Duration (Y Minutes) *</label>
                  <input
                    type="number"
                    min={1}
                    max={1440}
                    className="form-input"
                    required
                    value={form.extension_duration_minutes}
                    onChange={(e) => update('extension_duration_minutes', e.target.value)}
                  />
                </div>

                <div className="form-group full">
                  <label className="form-label">Extension Trigger Rule *</label>
                  <select
                    className="form-select"
                    value={form.extension_trigger_type}
                    onChange={(e) => update('extension_trigger_type', e.target.value)}
                  >
                    <option value="BID_RECEIVED">a) Bid Received in Last X Minutes</option>
                    <option value="ANY_RANK_CHANGE">b) Any Supplier Rank Change in Last X Minutes</option>
                    <option value="L1_RANK_CHANGE">c) Lowest Bidder (L1) Rank Change in Last X Minutes</option>
                  </select>
                  <span style={{ fontSize: 12, color: '#475569', marginTop: 4 }}>
                    {TRIGGER_DESCRIPTIONS[form.extension_trigger_type]}
                  </span>
                </div>
              </>
            )}
          </div>

          <div
            style={{
              display: 'flex',
              justifyContent: 'flex-end',
              gap: 10,
              marginTop: 22,
              paddingTop: 16,
              borderTop: '1px solid #e2e8f0',
            }}
          >
            <button type="button" className="btn btn-secondary" onClick={onClose}>
              Cancel
            </button>
            <button type="submit" className="btn btn-primary" disabled={submitting}>
              {submitting ? 'Creating RFQ...' : 'Create British Auction RFQ'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
