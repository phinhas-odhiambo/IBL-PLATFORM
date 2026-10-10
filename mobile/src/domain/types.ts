export type SyncState = 'LOCAL' | 'PENDING_SYNC' | 'SYNCING' | 'SYNCED' | 'SYNC_FAILED';
export type ApplicationStatus = 'DRAFT' | 'SUBMITTED' | 'UNDER_REVIEW' | 'CHANGES_REQUESTED' | 'ORGANIZATION_ACCEPTED' | 'ORGANIZATION_REJECTED' | 'APPROVED' | 'REJECTED' | 'WITHDRAWN' | 'CONVERTED' | 'EXPIRED';
export type PlacementStatus = 'PENDING_SETUP' | 'APPROVED' | 'UPCOMING' | 'ACTIVE' | 'SUSPENDED' | 'COMPLETED' | 'CANCELLED';
export type SupervisorType = 'ACADEMIC' | 'INDUSTRY';
export type AttendanceStatus = 'PENDING' | 'PRESENT' | 'LATE' | 'ABSENT' | 'ON_LEAVE' | 'REJECTED';
export type VerificationStatus = 'UNVERIFIED' | 'VERIFIED' | 'FLAGGED';
export type LogbookStatus = 'DRAFT' | 'SUBMITTED' | 'UNDER_REVIEW' | 'APPROVED' | 'REVISION_REQUIRED' | 'RESUBMITTED' | 'REJECTED';
export type VisitStatus = 'SCHEDULED' | 'COMPLETED' | 'MISSED' | 'CANCELLED';
export type AssessmentStatus = 'DRAFT' | 'SUBMITTED' | 'RETURNED' | 'COMPLETED' | 'PUBLISHED';
export type ReportStatus = 'DRAFT' | 'SUBMITTED' | 'UNDER_REVIEW' | 'REVISION_REQUIRED' | 'APPROVED' | 'REJECTED';
export type CompletionStatus = 'NOT_READY' | 'READY_FOR_REVIEW' | 'UNDER_REVIEW' | 'REVISION_REQUIRED' | 'APPROVED' | 'REJECTED';

export interface DemoAccount { id: string; fullName: string; registrationNumber: string; email: string; phone: string; department: string; programme: string; yearOfStudy: string; password: string; }
export interface Student { id: string; name: string; registrationNumber: string; programme: string; department: string; email?: string; phone?: string; yearOfStudy?: string; }
export interface Application { id: string; studentId: string; organization?: string; title: string; department: string; description: string; objectives: string; startDate: string; expectedEndDate: string; status: ApplicationStatus; syncState: SyncState; revisionReason?: string; rejectionReason?: string; }
export interface Placement { id: string; applicationId?: string; organization: string; title: string; department: string; startDate: string; expectedEndDate: string; status: PlacementStatus; activatedAt?: string; address?: string; organizationType?: string; description?: string; objectives?: string; }
export interface SupervisorAssignment { id: string; placementId: string; name: string; email: string; phone?: string; type: SupervisorType; assignedAt: string; isPrimary: boolean; }
export interface AttendanceRecord { id: string; studentId?: string; placementId: string; date: string; checkInAt?: string; checkOutAt?: string; checkInLatitude?: number; checkInLongitude?: number; checkInAccuracyMeters?: number; checkInAccuracyStatus?: 'GOOD' | 'FAIR' | 'POOR'; checkOutLatitude?: number; checkOutLongitude?: number; checkOutAccuracyMeters?: number; checkOutAccuracyStatus?: 'GOOD' | 'FAIR' | 'POOR'; checkoutHistory?: Array<{ at: string; latitude?: number; longitude?: number; accuracyMeters?: number }>; status: AttendanceStatus; verificationStatus: VerificationStatus; hoursWorked?: number; syncState: SyncState; }
export interface LogbookEntry { id: string; placementId: string; entryType: 'DAILY' | 'WEEKLY'; periodStart: string; periodEnd: string; title?: string; description?: string; tasksPerformed: string; skillsAcquired: string; toolsUsed?: string; challenges?: string; solutions?: string; hoursWorked?: number; status: LogbookStatus; submittedAt?: string; reviewedBy?: string; reviewerComments?: string; revisionNotes?: string; reviewedAt?: string; syncState: SyncState; }
export interface SupervisionVisit { id: string; placementId: string; assignmentId: string; supervisorName: string; scheduledAt: string; status: VisitStatus; observations: string; followUpActions: string; }
export interface Assessment { id: string; placementId: string; type: 'INDUSTRY_SUPERVISOR' | 'ACADEMIC_SUPERVISOR' | 'FINAL'; assessor: string; status: AssessmentStatus; result?: string; feedback?: string; }
export interface FinalReport { id: string; placementId: string; version: number; title: string; summary: string; documentReference: string; status: ReportStatus; reviewerComments?: string; revisionNotes?: string; syncState: SyncState; }
export interface Completion { id: string; placementId: string; status: CompletionStatus; verifiedHours?: number; attendanceSummary: string; logbookSummary: string; supervisionSummary: string; assessmentSummary: string; finalReportId?: string; }
export interface Notification { id: string; type: string; title: string; message: string; relatedItem?: string; createdAt: string; isRead: boolean; }
export type PlacementDocumentType = 'PLACEMENT_LETTER' | 'IDENTIFICATION' | 'INSURANCE' | 'OTHER';
export type RemoteDocumentStatus = 'UPLOADED' | 'UNDER_REVIEW' | 'APPROVED' | 'REVISION_REQUIRED' | 'REJECTED';
export type DocumentSyncState = 'LOCAL_ONLY' | 'REMOTE' | 'REMOTE_CACHED';
export interface DemoDocument {
	id: string;
	type?: PlacementDocumentType;
	title: string;
	description?: string;
	filename?: string;
	uri?: string;
	mimeType?: string;
	size?: number;
	uploadedAt?: string;
	status?: 'NOT_UPLOADED' | 'UPLOADED' | RemoteDocumentStatus;
	reviewNotes?: string;
	reviewedAt?: string;
	available?: boolean;
	relatedItem?: string;
	syncState?: DocumentSyncState;
}
