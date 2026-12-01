import React from 'react';
import { AlertTriangle, CheckCircle2, Clock, Lock, Zap } from 'lucide-react';

export function StatusBadge({ status }) {
  switch (status) {
    case 'Active':
      return (
        <span className="badge badge-active">
          <Zap size={12} /> Active
        </span>
      );
    case 'Force Closed':
      return (
        <span className="badge badge-force-closed">
          <Lock size={12} /> Force Closed
        </span>
      );
    case 'Closed':
      return (
        <span className="badge badge-closed">
          <CheckCircle2 size={12} /> Closed
        </span>
      );
    case 'Scheduled':
    default:
      return (
        <span className="badge badge-scheduled">
          <Clock size={12} /> Scheduled
        </span>
      );
  }
}

export function TriggerWindowBadge() {
  return (
    <span className="badge badge-window">
      <AlertTriangle size={12} /> In Trigger Window
    </span>
  );
}
