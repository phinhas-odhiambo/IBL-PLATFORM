import { readState, writeState } from './storage';
import { Application, AttendanceRecord, Completion, DemoAccount, DemoDocument, FinalReport, LogbookEntry, Notification, Placement, Student, SupervisionVisit, SupervisorAssignment, Assessment } from '../domain/types';

export interface RepositoryState {
  student: Student; accounts: DemoAccount[]; currentUserId?: string; applications: Application[]; placement: Placement; supervisors: SupervisorAssignment[]; attendance: AttendanceRecord[]; logbooks: LogbookEntry[]; visits: SupervisionVisit[]; assessments: Assessment[]; report: FinalReport; completion: Completion; notifications: Notification[]; documents: DemoDocument[]; syncQueue: string[];
}

const now = new Date().toISOString();
export const demoState: RepositoryState = {
  student: { id: 'student-placeholder', name: '', registrationNumber: '', programme: '', department: '' },
  accounts: [],
  applications: [],
  placement: { id: 'placement-1', organization: 'Spatial Works Ltd', title: 'Geospatial Survey Attachment', department: 'Surveying', startDate: '2026-01-05', expectedEndDate: '2026-03-31', status: 'ACTIVE', activatedAt: now, address: 'Industrial Area, Nairobi', organizationType: 'Geospatial services' },
  supervisors: [
    { id: 'assignment-1', placementId: 'placement-1', name: 'Dr. Wanjiku Mwangi', email: 'wanjiku@university.example', type: 'ACADEMIC', assignedAt: '2026-01-02', isPrimary: true },
    { id: 'assignment-2', placementId: 'placement-1', name: 'Peter Otieno', email: 'peter@spatialworks.example', type: 'INDUSTRY', assignedAt: '2026-01-03', isPrimary: true }
  ],
  attendance: [],
  logbooks: [],
  visits: [{ id: 'visit-1', placementId: 'placement-1', assignmentId: 'assignment-1', supervisorName: 'Dr. Wanjiku Mwangi', scheduledAt: '2026-02-14T09:00:00Z', status: 'SCHEDULED', observations: '', followUpActions: '' }],
  assessments: [{ id: 'assessment-1', placementId: 'placement-1', type: 'INDUSTRY_SUPERVISOR', assessor: 'Peter Otieno', status: 'SUBMITTED', feedback: 'Good progress with field data collection.' }],
  report: { id: 'report-1', placementId: 'placement-1', version: 1, title: '', summary: '', documentReference: '', status: 'DRAFT', syncState: 'LOCAL' },
  completion: { id: 'completion-1', placementId: 'placement-1', status: 'NOT_READY', attendanceSummary: '0 verified days', logbookSummary: 'No entries submitted', supervisionSummary: '1 visit scheduled', assessmentSummary: '1 assessment in progress' },
  notifications: [{ id: 'notification-1', type: 'SUPERVISION_SCHEDULED', title: 'Supervision visit scheduled', message: 'Your academic supervision visit is scheduled for 14 February 2026.', relatedItem: 'placement-1', createdAt: now, isRead: false }],
  documents: [],
  syncQueue: []
};

export interface IblRepository { load(): Promise<RepositoryState>; save(state: RepositoryState): Promise<void>; }
export class LocalDemoRepository implements IblRepository {
  async load(): Promise<RepositoryState> {
    const state = await readState<RepositoryState>();
    return state ? { ...demoState, ...state, accounts: state.accounts || [], documents: state.documents || [], currentUserId: state.currentUserId } : demoState;
  }
  async save(state: RepositoryState): Promise<void> { await writeState(state); }
}
