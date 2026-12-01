const API_BASE = '/api';

async function request(path, options = {}) {
  const res = await fetch(`${API_BASE}${path}`, {
    headers: {
      'Content-Type': 'application/json',
      ...(options.headers || {}),
    },
    ...options,
  });

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    let message = 'Request failed';
    if (data?.detail) {
      if (typeof data.detail === 'string') {
        message = data.detail;
      } else if (Array.isArray(data.detail)) {
        message = data.detail.map((err) => err.msg || JSON.stringify(err)).join('; ');
      }
    }
    throw new Error(message);
  }
  return data;
}

export const api = {
  listRfqs: (params = {}) => {
    const query = new URLSearchParams();
    if (params.status && params.status !== 'All') query.set('status', params.status);
    if (params.search) query.set('search', params.search);
    const qs = query.toString();
    return request(`/rfqs${qs ? `?${qs}` : ''}`);
  },
  getRfq: (id) => request(`/rfqs/${id}`),
  createRfq: (payload) =>
    request('/rfqs', {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  submitBid: (rfqId, payload) =>
    request(`/rfqs/${rfqId}/bids`, {
      method: 'POST',
      body: JSON.stringify(payload),
    }),
  forceCloseRfq: (rfqId, reason) =>
    request(`/rfqs/${rfqId}/force-close`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    }),
};
