import { Application, Assessment, AttendanceRecord, Completion, DemoDocument, FinalReport, LogbookEntry, Notification, Placement, Student, SupervisionVisit, SupervisorAssignment } from '../domain/types';
import { ApiClient, LocalFile } from './apiClient';
import { ApplicationDto, ApplicationRequest, AssessmentDto, AttendanceDto, AttendanceEventDto, AttendanceEventRequest, CompletionDto, DocumentDto, DocumentUploadRequest, LogbookDto, LogbookRequest, NotificationDto, PlacementDto, ReportDto, StudentDto, SupervisionVisitDto, SupervisorAssignmentDto } from './apiContracts';
import { mapApplicationDto, mapAssessmentDto, mapAttendanceDto, mapCompletionDto, mapDocumentDto, mapLogbookDto, mapNotificationDto, mapPlacementDto, mapReportDto, mapStudentDto, mapSupervisionVisitDto, mapSupervisorAssignmentDto } from './apiMappers';

export class ApiRepository {
  constructor(private readonly client: ApiClient) {}
  async getCurrentStudent(): Promise<Student> { return mapStudentDto(await this.client.request<StudentDto>('/students/me/')); }
  async updateStudentProfile(payload: { phoneNumber?: string }): Promise<Student> { return mapStudentDto(await this.client.request<StudentDto>('/students/me/', { method: 'PATCH', body: payload })); }
  async getCurrentPlacement(): Promise<Placement | null> { const dto = await this.client.request<PlacementDto | null>('/placements/current/'); return dto ? mapPlacementDto(dto) : null; }
  async createPlacement(payload: Record<string, unknown>): Promise<Placement> { return mapPlacementDto(await this.client.request<PlacementDto>('/placements/', { method: 'POST', body: payload })); }
  async getPlacement(id: string): Promise<Placement> { return mapPlacementDto(await this.client.request<PlacementDto>(`/placements/${id}/`)); }
  async updatePlacement(id: string, payload: Record<string, unknown>): Promise<Placement> { return mapPlacementDto(await this.client.request<PlacementDto>(`/placements/${id}/`, { method: 'PATCH', body: payload })); }
  async getPlacementSupervisors(id: string): Promise<SupervisorAssignment[]> { return (await this.client.request<SupervisorAssignmentDto[]>(`/placements/${id}/supervisors/`)).map(mapSupervisorAssignmentDto); }
  async listDocuments(): Promise<DemoDocument[]> { return (await this.client.request<DocumentDto[]>('/documents/')).map(dto => mapDocumentDto(dto)); }
  async getDocument(id: string): Promise<DemoDocument> { return mapDocumentDto(await this.client.request<DocumentDto>(`/documents/${id}/`)); }
  async uploadDocument(request: DocumentUploadRequest): Promise<DemoDocument> { const fields: Record<string, string> = { documentType: request.documentType }; if (request.title) fields.title = request.title; return mapDocumentDto(await this.client.upload<DocumentDto>('/documents/', fields, request.file)); }
  async replaceDocument(id: string, file: LocalFile): Promise<DemoDocument> { return mapDocumentDto(await this.client.upload<DocumentDto>(`/documents/${id}/replace/`, {}, file)); }
  async deleteDocument(id: string): Promise<void> { await this.client.request<void>(`/documents/${id}/`, { method: 'DELETE' }); }
  async downloadDocument(id: string, destination: string): Promise<void> { await this.client.downloadToFile(`/documents/${id}/download/`, destination); }
  async listAttendance(): Promise<AttendanceRecord[]> { return (await this.client.request<AttendanceDto[]>('/attendance/')).map(mapAttendanceDto); }
  async createAttendanceEvent(payload: AttendanceEventRequest): Promise<AttendanceEventDto> { return this.client.request<AttendanceEventDto>('/attendance/events/', { method: 'POST', body: payload }); }
  async getAttendanceDetail(id: string): Promise<AttendanceRecord> { return mapAttendanceDto(await this.client.request<AttendanceDto>(`/attendance/${id}/`)); }
  async listLogbooks(): Promise<LogbookEntry[]> { return (await this.client.request<LogbookDto[]>('/logbooks/')).map(mapLogbookDto); }
  async createLogbook(payload: LogbookRequest): Promise<LogbookEntry> { return mapLogbookDto(await this.client.request<LogbookDto>('/logbooks/', { method: 'POST', body: payload })); }
  async getLogbook(id: string): Promise<LogbookEntry> { return mapLogbookDto(await this.client.request<LogbookDto>(`/logbooks/${id}/`)); }
  async updateLogbook(id: string, payload: Partial<LogbookRequest>): Promise<LogbookEntry> { return mapLogbookDto(await this.client.request<LogbookDto>(`/logbooks/${id}/`, { method: 'PATCH', body: payload })); }
  async submitLogbook(id: string): Promise<LogbookEntry> { return mapLogbookDto(await this.client.request<LogbookDto>(`/logbooks/${id}/submit/`, { method: 'POST' })); }
  async listApplications(): Promise<Application[]> { return (await this.client.request<ApplicationDto[]>('/applications/')).map(mapApplicationDto); }
  async createApplication(payload: ApplicationRequest): Promise<Application> { return mapApplicationDto(await this.client.request<ApplicationDto>('/applications/', { method: 'POST', body: payload })); }
  async getApplication(id: string): Promise<Application> { return mapApplicationDto(await this.client.request<ApplicationDto>(`/applications/${id}/`)); }
  async updateApplication(id: string, payload: Partial<ApplicationRequest>): Promise<Application> { return mapApplicationDto(await this.client.request<ApplicationDto>(`/applications/${id}/`, { method: 'PATCH', body: payload })); }
  async submitApplication(id: string): Promise<Application> { return mapApplicationDto(await this.client.request<ApplicationDto>(`/applications/${id}/submit/`, { method: 'POST' })); }
  async listNotifications(): Promise<Notification[]> { return (await this.client.request<NotificationDto[]>('/notifications/')).map(mapNotificationDto); }
  async markNotificationRead(id: string): Promise<Notification> { return mapNotificationDto(await this.client.request<NotificationDto>('/notifications/', { method: 'POST', body: { id } })); }
  async listReports(): Promise<FinalReport[]> { return (await this.client.request<ReportDto[]>('/reports/')).map(mapReportDto); }
  async createReport(payload: { title: string; summary: string; documentReference?: string }): Promise<FinalReport> { return mapReportDto(await this.client.request<ReportDto>('/reports/', { method: 'POST', body: payload })); }
  async updateReport(id: string, payload: Partial<{ title: string; summary: string; documentReference: string }>): Promise<FinalReport> { return mapReportDto(await this.client.request<ReportDto>(`/reports/${id}/`, { method: 'PATCH', body: payload })); }
  async submitReport(id: string): Promise<FinalReport> { return mapReportDto(await this.client.request<ReportDto>(`/reports/${id}/submit/`, { method: 'POST' })); }
  async getCompletion(): Promise<Completion | null> { const dto = await this.client.request<CompletionDto | null>('/completion/'); return dto ? mapCompletionDto(dto) : null; }
  async listSupervision(): Promise<SupervisionVisit[]> { return (await this.client.request<SupervisionVisitDto[]>('/supervision/')).map(mapSupervisionVisitDto); }
  async listAssessments(): Promise<Assessment[]> { return (await this.client.request<AssessmentDto[]>('/assessments/')).map(mapAssessmentDto); }
}
