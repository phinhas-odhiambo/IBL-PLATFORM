import { Application, AttendanceRecord, Completion, FinalReport, LogbookEntry, Notification, Placement, SupervisionVisit, SupervisorAssignment, Assessment, Student } from '../domain/types';
import { PlacementDocumentType, RemoteDocumentStatus } from '../domain/types';

// These contracts deliberately mirror the frozen Django domain. The demo
// repository can be replaced by HTTP implementations without changing screens.
export interface ApplicationsService { list(): Promise<Application[]>; saveDraft(application: Application): Promise<Application>; submit(id: string): Promise<Application>; }
export interface PlacementsService { current(): Promise<Placement>; supervisors(placementId: string): Promise<SupervisorAssignment[]>; }
export interface AttendanceService { list(placementId: string): Promise<AttendanceRecord[]>; upsert(record: AttendanceRecord): Promise<AttendanceRecord>; }
export interface LogbooksService { list(placementId: string): Promise<LogbookEntry[]>; save(entry: LogbookEntry): Promise<LogbookEntry>; submit(id: string): Promise<LogbookEntry>; }
export interface SupervisionService { list(placementId: string): Promise<SupervisionVisit[]>; }
export interface AssessmentsService { list(placementId: string): Promise<Assessment[]>; }
export interface ReportsService { get(placementId: string): Promise<FinalReport>; save(report: FinalReport): Promise<FinalReport>; submit(id: string): Promise<FinalReport>; }
export interface CompletionService { get(placementId: string): Promise<Completion>; }
export interface NotificationsService { list(): Promise<Notification[]>; markRead(id: string): Promise<Notification>; }
export interface StudentService { me(): Promise<Student>; }

export interface SyncCredentialsDto { syncToken: string; expiresAt?: string; installationId: string; }
export interface EnrollmentRequest { installationId: string; email: string; registrationNumber: string; firstName?: string; lastName?: string; phoneNumber?: string; department: string; programme: string; yearOfStudy: number; }
export interface EnrollmentResponse { student: StudentDto; syncToken: string; expiresAt?: string; }
export interface OrganizationDto { id: string; name: string; organizationType?: string; physical_address?: string; physicalAddress?: string; }
export interface StudentDto { id: string; fullName?: string; name?: string; email?: string; registrationNumber: string; phoneNumber?: string; department: string; programme: string; yearOfStudy?: number | string; }
export interface PlacementDto { id: string; applicationId?: string; organization?: OrganizationDto; organizationName?: string; organizationAddress?: string; title: string; organizationDepartment?: string; description?: string; objectives?: string; startDate: string; expectedEndDate: string; status: Placement['status']; activatedAt?: string; }
export interface SupervisorAssignmentDto { id: string; placementId: string; supervisorId: string; supervisorType: 'ACADEMIC' | 'INDUSTRY'; assignedAt: string; endedAt?: string; isPrimary: boolean; supervisorName: string; supervisorEmail?: string; }
export interface AttendanceEventDto { id: string; eventType: 'CHECK_IN' | 'CHECK_OUT'; occurredAt: string; accuracyMeters?: string | number; accuracyClass?: 'GOOD' | 'FAIR' | 'POOR'; clientMutationId: string; location?: { latitude: number; longitude: number } | null; }
export interface AttendanceDto { id: string; placementId: string; attendanceDate: string; checkInAt?: string | null; checkOutAt?: string | null; checkInLatitude?: number | null; checkInLongitude?: number | null; checkOutLatitude?: number | null; checkOutLongitude?: number | null; checkInAccuracyMeters?: string | number | null; checkOutAccuracyMeters?: string | number | null; checkInAccuracyStatus?: 'GOOD' | 'FAIR' | 'POOR' | null; checkOutAccuracyStatus?: 'GOOD' | 'FAIR' | 'POOR' | null; status: AttendanceRecord['status']; verificationStatus: AttendanceRecord['verificationStatus']; hoursWorked?: number | null; events?: AttendanceEventDto[]; }
export interface LogbookDto { id: string; placementId: string; entryType: LogbookEntry['entryType']; periodStart: string; periodEnd: string; title?: string; description?: string; tasksPerformed: string; skillsAcquired?: string; toolsSoftwareUsed?: string; challenges?: string; solutions?: string; hoursWorked?: string | number | null; status: LogbookEntry['status']; submittedAt?: string | null; reviewedBy?: string | null; reviewerComments?: string; revisionNotes?: string; reviewedAt?: string | null; }
export interface DocumentDto { id: string; placementId: string; documentType: PlacementDocumentType; title: string; originalFilename: string; mimeType: string; fileSize?: number; uploadedAt?: string; status: RemoteDocumentStatus; reviewNotes?: string; reviewedAt?: string; }
export interface ApplicationDto { id: string; studentId?: string; studentName?: string; studentRegistrationNumber?: string; studentDepartment?: string; studentProgramme?: string; organizationId?: string; organizationName?: string; title: string; organizationDepartment?: string; description?: string; objectives?: string; startDate: string; expectedEndDate: string; status: Application['status']; submittedAt?: string; revisionReason?: string; rejectionReason?: string; created_at?: string; updated_at?: string; }
export interface DocumentUploadRequest { placementId?: string; documentType: PlacementDocumentType; title?: string; file: { uri: string; name: string; type: string }; }
export interface AttendanceEventRequest { placementId: string; attendanceDate: string; eventType: 'CHECK_IN' | 'CHECK_OUT'; occurredAt?: string; latitude?: number; longitude?: number; accuracyMeters?: number; clientMutationId: string; }
export interface LogbookRequest { entryType: LogbookEntry['entryType']; periodStart: string; periodEnd: string; title?: string; description?: string; tasksPerformed: string; skillsAcquired?: string; toolsSoftwareUsed?: string; challenges?: string; solutions?: string; hoursWorked?: number; }
export interface ApplicationRequest { organizationId?: string; title: string; organizationDepartment?: string; description?: string; objectives?: string; startDate: string; expectedEndDate: string; }
export interface NotificationDto { id: string; notification_type: string; title: string; message: string; is_read: boolean; created_at: string; }
export interface ReportDto { id: string; version: number; title: string; summary: string; document_reference?: string; status: FinalReport['status']; submitted_at?: string; reviewer_comments?: string; revision_notes?: string; }
export interface CompletionDto { id: string; status: Completion['status']; verified_hours?: string | number; attendance_summary: string; logbook_summary: string; supervision_summary: string; assessment_summary: string; final_report_id?: string; }
export interface SupervisionVisitDto { id: string; placementId: string; assignmentId: string; supervisorName: string; scheduledAt?: string; visitedAt?: string; status: SupervisionVisit['status']; observations: string; followUpActions: string; }
export interface AssessmentDto { id: string; placementId: string; assessmentType: Assessment['type']; assessmentName?: string; assessorName: string; assessment_date?: string; status: Assessment['status']; overall_score?: string | number; overall_grade?: string; feedback?: string; }
