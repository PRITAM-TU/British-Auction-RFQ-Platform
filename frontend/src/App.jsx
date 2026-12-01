import React, { useCallback, useEffect, useState } from 'react';
import { Gavel } from 'lucide-react';
import { api } from './api';
import AuctionDetailPage from './components/AuctionDetailPage';
import AuctionListPage from './components/AuctionListPage';
import CreateRfqModal from './components/CreateRfqModal';

export default function App() {
  const [rfqs, setRfqs] = useState([]);
  const [selectedRfqId, setSelectedRfqId] = useState(null);
  const [selectedRfq, setSelectedRfq] = useState(null);
  const [statusFilter, setStatusFilter] = useState('All');
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [showCreateModal, setShowCreateModal] = useState(false);
  const [nowMs, setNowMs] = useState(() => Date.now());

  // 1-second tick for live countdowns
  useEffect(() => {
    const timer = setInterval(() => setNowMs(Date.now()), 1000);
    return () => clearInterval(timer);
  }, []);

  const fetchList = useCallback(async () => {
    try {
      const data = await api.listRfqs({ status: statusFilter, search });
      setRfqs(data);
      setError('');
    } catch (err) {
      setError(err.message || 'Failed to load RFQs');
    } finally {
      setLoading(false);
    }
  }, [statusFilter, search]);

  const fetchDetail = useCallback(async (id) => {
    try {
      const data = await api.getRfq(id);
      setSelectedRfq(data);
      setError('');
    } catch (err) {
      setError(err.message || 'Failed to load RFQ details');
    }
  }, []);

  useEffect(() => {
    fetchList();
  }, [fetchList]);

  useEffect(() => {
    if (selectedRfqId !== null) {
      fetchDetail(selectedRfqId);
    }
  }, [selectedRfqId, fetchDetail]);

  // Auto-poll every 3 seconds to keep status, close times, and rankings fresh
  useEffect(() => {
    const interval = setInterval(() => {
      if (selectedRfqId !== null) {
        fetchDetail(selectedRfqId);
      } else {
        fetchList();
      }
    }, 3000);
    return () => clearInterval(interval);
  }, [selectedRfqId, fetchDetail, fetchList]);

  const handleCreatedRfq = (created) => {
    setShowCreateModal(false);
    fetchList();
    setSelectedRfqId(created.id);
    setSelectedRfq(created);
  };

  return (
    <div>
      <header className="topbar">
        <div className="topbar-inner">
          <div
            className="brand"
            onClick={() => {
              setSelectedRfqId(null);
              setSelectedRfq(null);
              fetchList();
            }}
          >
            <div className="brand-icon">
              <Gavel size={20} />
            </div>
            <div>
              <div className="brand-title">British Auction RFQ Platform</div>
              <div className="brand-sub">FastAPI · In-Memory SQLite · React</div>
            </div>
          </div>

          <div style={{ fontSize: 12, color: '#cbd5e1' }}>
            Live UTC Sync · {new Date(nowMs).toLocaleTimeString()}
          </div>
        </div>
      </header>

      <main className="container">
        {selectedRfqId !== null && selectedRfq ? (
          <AuctionDetailPage
            rfq={selectedRfq}
            onBack={() => {
              setSelectedRfqId(null);
              setSelectedRfq(null);
              fetchList();
            }}
            onUpdated={(updated) => {
              setSelectedRfq(updated);
              fetchList();
            }}
            nowMs={nowMs}
          />
        ) : (
          <AuctionListPage
            rfqs={rfqs}
            loading={loading}
            error={error}
            statusFilter={statusFilter}
            onStatusFilterChange={setStatusFilter}
            search={search}
            onSearchChange={setSearch}
            onRefresh={fetchList}
            onSelectRfq={(id) => setSelectedRfqId(id)}
            onOpenCreate={() => setShowCreateModal(true)}
            nowMs={nowMs}
          />
        )}
      </main>

      {showCreateModal && (
        <CreateRfqModal
          onClose={() => setShowCreateModal(false)}
          onCreated={handleCreatedRfq}
        />
      )}
    </div>
  );
}
