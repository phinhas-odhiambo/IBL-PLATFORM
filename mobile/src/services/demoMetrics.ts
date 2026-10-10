import { AttendanceRecord, LogbookEntry } from '../domain/types';
import { RepositoryState } from './iblRepository';

export const attendanceMetrics = (state: RepositoryState) => {
  const records = state.attendance.filter(item => item.placementId === state.placement.id);
  const attended = records.filter(item => Boolean(item.checkInAt && item.checkOutAt)).length;
  const expected = Math.max(1, records.length);
  return { records, attended, expected, percentage: Math.round(attended / expected * 100), today: records.find(item => item.date === new Date().toISOString().slice(0, 10)) };
};
export const progressMetrics = (state: RepositoryState) => {
  const attendance = attendanceMetrics(state);
  const submittedLogbooks = state.logbooks.filter(item => ['SUBMITTED', 'UNDER_REVIEW', 'APPROVED', 'RESUBMITTED'].includes(item.status)).length;
  const logbook = state.logbooks.length ? Math.round(submittedLogbooks / state.logbooks.length * 100) : 0;
  const supervision = state.visits.length ? Math.round(state.visits.filter(item => item.status === 'COMPLETED').length / state.visits.length * 100) : 0;
  const assessment = state.assessments.length ? Math.round(state.assessments.filter(item => ['COMPLETED', 'PUBLISHED'].includes(item.status)).length / state.assessments.length * 100) : 0;
  const report = state.report.status === 'APPROVED' ? 100 : ['SUBMITTED', 'UNDER_REVIEW'].includes(state.report.status) ? 50 : 0;
  return { attendance: attendance.percentage, logbook, supervision, assessment, report, overall: Math.round((attendance.percentage + logbook + supervision + assessment + report) / 5) };
};
export const logbookCounts = (entries: LogbookEntry[]) => ({ draft: entries.filter(item => item.status === 'DRAFT').length, submitted: entries.filter(item => item.status === 'SUBMITTED').length, review: entries.filter(item => item.status === 'UNDER_REVIEW').length, revision: entries.filter(item => item.status === 'REVISION_REQUIRED').length, approved: entries.filter(item => item.status === 'APPROVED').length });
export const accuracyStatus = (accuracy: number): 'GOOD' | 'FAIR' | 'POOR' => accuracy <= 20 ? 'GOOD' : accuracy <= 60 ? 'FAIR' : 'POOR';
export const formatTime = (value?: string) => value ? new Date(value).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit' }) : '—';
export const formatDateTime = (value?: string) => value ? new Date(value).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' }) : '—';
export const workingHours = (record?: AttendanceRecord) => record?.checkInAt && record.checkOutAt ? Math.max(0, (new Date(record.checkOutAt).getTime() - new Date(record.checkInAt).getTime()) / 3600000) : undefined;
export const formatDuration = (hours?: number) => hours === undefined ? '—' : `${Math.floor(hours)}h ${Math.round((hours - Math.floor(hours)) * 60)}m`;
export const placementStatusFor = (startDate: string, endDate: string) => { if (!startDate || !endDate) return 'PENDING_SETUP' as const; const today = new Date(); const current = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, '0')}-${String(today.getDate()).padStart(2, '0')}`; if (current < startDate) return 'UPCOMING' as const; if (current > endDate) return 'COMPLETED' as const; return 'ACTIVE' as const; };
