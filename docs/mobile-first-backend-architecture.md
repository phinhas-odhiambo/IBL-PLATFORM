# IBL Platform Mobile-First Backend Architecture

Status: architecture audit and implementation blueprint only. No application code, migrations, APIs, authentication, UI, or database files were changed.

This report covers the independent IBL Platform for the Department of Surveying and Spatial Sciences at Technical University of Kenya.

## 1. Executive Summary

The active Student Mobile App is the functional source of truth for the student experience. Its screens, forms, local state, and workflow transitions define what the backend must support.

The current Django codebase already contains a useful institutional foundation:

- custom users and roles;
- student profiles;
- organizations and organization supervisors;
- applications and placements;
- supervisor assignments and visits;
- attendance summaries with GIS points;
- logbooks;
- final reports and completion records;
- assessments and criteria;
- notifications.

The backend is not connected to the app. The API URL configuration includes an empty /api/ route list, and all app views are placeholders. The mobile app currently persists its complete RepositoryState to one AsyncStorage key through LocalDemoRepository.

Recommended direction:

1. Preserve the working mobile screens and workflows.
2. Keep most existing Django models.
3. Add only entities required by actual mobile behavior.
4. Add serializers and workflow services before API endpoints.
5. Return stable camelCase DTOs rather than exposing Django relationships directly.
6. Preserve local authentication and the frozen mobile UI; use backend access only for institutional data persistence and synchronization.
7. Build the faculty dashboard and future supervisor portal as clients of the same APIs and tables.

Minimum material model changes:

- add title and description to LogbookEntry;
- add a server-side PlacementDocument model;
- add immutable AttendanceEvent history;
- calculate GPS classification, duration, and completeness server-side;
- implement the 40/35/25 assessment calculation service;
- add audit support before production review/approval workflows.

## 2. Current Mobile Architecture

### Active entry point

mobile/App.tsx is active. It loads LocalDemoRepository, holds one RepositoryState, and passes a save callback into active screens.

~~~text
App
├── load LocalDemoRepository
├── if unauthenticated: DemoAuth
└── authenticated:
    ├── Home: HomeSurface
    ├── Placement: PlacementDetails
    ├── Attendance: AttendanceScreen
    ├── Logbook: FunctionalLogbook
    ├── Profile: UserProfile
    └── detail: FunctionalDetailRouter
~~~

App.tsx also contains older inline screens such as LoginScreen, Home, Attendance, and Logbook. They are not active because the component-based screens above are imported and rendered.

### Active detail routing

| Detail | Active implementation |
|---|---|
| CheckIn | App.tsx directly returns AttendanceCapture |
| Organization | OrganizationDetails |
| Supervisor | SupervisorDetails |
| Location | ProfessionalLocation |
| Progress | ProgressDetails |
| Documents | DocumentsManager |
| Notifications | ProfessionalNotifications |
| Report | ProfessionalReport |
| Supervision | Currently resolves to ProgressDetails |
| Assessments | Currently resolves to ProgressDetails |

Supervision and assessment data exist in the domain and demo state, but there is no dedicated active screen for either workflow.

## 3. Complete Mobile Screen and Workflow Inventory

| Screen | Displayed data | Input/change | Current persistence | Server requirement |
|---|---|---|---|---|
| Login | Email, errors | Email/password | Local account/session | Required |
| Registration | Form/errors | Name, registration, email, phone, department, programme, year, password | Local account/student | Required |
| Home | Student, placement, attendance, logbook, report progress, alerts | None | Reads aggregate | Required |
| Placement | Organization, address, department, dates, status | Organization, address, department, dates | Local placement | Required |
| Organization | Host type/address/placement/supervisor | None | Reads placement | Required |
| Supervisor | Name/role/phone/email | None | Reads assignments | Required |
| Location | Address/latest check-in coordinate | None | Reads placement/attendance | Required |
| Attendance | Daily status, percentage, check-in/out, duration, GPS, history | Location confirmation | Local record/queue/notification | Required |
| Check-in/out | Current coordinate, accuracy, classification | Location permission/confirmation | Local attendance/queue | Required |
| Logbook | Counts, title, description, tasks, hours, status | Title, description, tasks, skills, tools, challenges, solutions, hours | Local entry/queue/notification | Required |
| Progress | Placement, attendance, logbook, supervision, assessment, report | None | Local derived values | Required |
| Documents | Three slots, filename/date/status | Placement letter, ID, insurance | Device filesystem/local metadata | Required |
| Final report | Title, summary, status | Title, summary, save/submit | Local report/notification | Required |
| Profile | Identity and academic information | None | Local student | Required |
| Notifications | Title/message/date/read state | Mark read | Local state | Required |
| Supervision | Domain data only; no dedicated active screen | None | Demo state | Future/current read API |
| Assessments | Domain data only; no dedicated active screen | None | Demo state | Future/current read API |
| Completion | Stored summaries | None in active UI | Demo state | Required institutionally |

### Registration/login

Registration currently validates locally, creates DemoAccount, stores the plaintext password in AsyncStorage, and leaves the user logged out. Login compares against that local password. Logout clears currentUserId but retains local data.

The existing local registration/login experience remains unchanged and is outside this backend redesign. Backend synchronization will need a server-side student identity and protected sync authorization, but that infrastructure must be transparent to the existing mobile authentication experience. It must not replace the current local login/register screens or require a mobile authentication rewrite.

### Placement

The active form edits organization name, address, department, start date, and end date. Status is calculated locally from dates. These exact mobile editing capabilities are part of the frozen functional specification. The backend must accept, validate for basic data integrity, and persist those submitted changes for the authenticated/synchronized student. The redesign must not introduce a new student-facing approval or change-request workflow, remove editable fields, or alter the mobile experience.

### Attendance

The active AttendanceCapture:

1. finds today’s local record;
2. requests foreground location permission;
3. requests a high-accuracy current position;
4. records latitude, longitude, accuracy, and classification;
5. creates a check-in or updates a check-out;
6. permits another checkout when the prior checkout produced less than eight hours;
7. appends the old checkout to local checkoutHistory;
8. adds the record ID to syncQueue;
9. creates a local notification.

IBL thresholds are:

~~~text
GOOD: <= 20m
FAIR: >20m and <=60m
POOR: >60m
~~~

No geofence is implemented. Poor accuracy is not rejected; it is classified and saved locally. Location permission failure produces an error and no attendance event.

### Logbook

The active form collects title, description, tasks, skills, tools, challenges, solutions, and hours. It creates a daily entry with today as both period dates. It supports draft and submit. The prototype exposes simulated status buttons, but not a dedicated revision/resubmission form.

### Documents

The active screen supports PLACEMENT_LETTER, IDENTIFICATION, and INSURANCE. Files are copied into the device document directory. Stored metadata includes local URI, original filename, MIME type, size, timestamp, and local status. No server upload occurs.

### Final report

The active form collects title and summary, saves a local draft, or changes the local status to SUBMITTED and creates a local notification. There is no active report-file picker.

## 4. Mobile Domain Model and Persistence

### RepositoryState

~~~text
student, accounts, currentUserId, applications, placement, supervisors,
attendance, logbooks, visits, assessments, report, completion,
notifications, documents, syncQueue
~~~

This is a client aggregate, not a server table. Production APIs should return bounded resources or a current-student aggregate.

| Type | Main fields | Must persist server-side | Client-only |
|---|---|---|---|
| DemoAccount | Identity, academic fields, password | Replace with User + StudentProfile | Demo password/local account |
| Student | Identity, registration, programme, department, contact, year | Yes | Name composition |
| Application | Student, organization, title, dates, descriptions, status | Yes | syncState |
| Placement | Organization, title, department, dates, status, address/type | Yes | Derived UPCOMING/local state |
| SupervisorAssignment | Placement, person, type, assigned date, primary | Yes | Flattened name/email |
| AttendanceRecord | Daily summary, times, points, accuracy, status | Yes | syncState, derived values |
| checkoutHistory | Previous checkout attempts | Yes through events | None after sync |
| LogbookEntry | Period, title, description, content, hours, status | Yes | syncState |
| SupervisionVisit | Placement, assignment, time, status, notes | Yes | Flattened supervisor name |
| Assessment | Placement, type, assessor, status, result, feedback | Yes as a projection | Display result string |
| FinalReport | Version, title, summary, status, review fields | Yes | syncState |
| Completion | Status, verified hours, summaries, report | Yes | None |
| Notification | Type, title, message, related item, date, read | Yes | None |
| DemoDocument | Type, title, file metadata, status | Yes as metadata/file record | Local URI/availability |
| SyncState/syncQueue | Local sync lifecycle and IDs | No in current form | Client-only |

storage.ts writes the complete aggregate under the key ibl-mobile-demo-state-v1. Actual selected document bytes are stored through Expo’s device filesystem.

The current queue stores only entity IDs. It cannot safely retry a mutation without operation, payload, client mutation ID, and failure state.

## 5. Current Backend and Gap Analysis

### Existing apps/models

| App | Models |
|---|---|
| accounts | User |
| students | StudentProfile |
| organizations | Organization, OrganizationContact, OrganizationSupervisor |
| placements | Application, Placement, FinalReport, Completion |
| attendance | AttendanceRecord |
| logbooks | LogbookEntry |
| supervision | SupervisorAssignment, SupervisionVisit |
| assessments | AssessmentDefinition, AssessmentCriterion, Assessment, AssessmentScore |
| notifications | Notification |

### Backend findings

- Django and GeoDjango are configured.
- PostgreSQL/PostGIS is the configured database engine.
- DRF is in requirements and baseline settings.
- /api/ includes an empty URL list.
- All app views are placeholders.
- There are no serializers, viewsets, services, API authentication, API permissions, dashboard query services, or document model.
- Only User is registered in admin.
- Migrations exist for current apps.
- Targeted tests could not create a PostgreSQL test database because local credentials are incomplete.
- DEBUG=True, ALLOWED_HOSTS=[], and GIS library paths are local-machine-specific.

### Gap summary

| Gap | Severity | Required decision |
|---|---:|---|
| Local-only institutional persistence | Critical | Add synchronization APIs and a server identity mapping without replacing local mobile authentication |
| Plaintext demo password | Important | Keep confined to the frozen demo implementation; do not copy it into server domain/DTOs |
| No API routes/sync authorization | Critical | Versioned REST API, sync authorization, and permissions |
| Flattened organization | High | Organization FK plus DTO projection |
| Unrestricted active placement edit | High | Server workflow/field permissions |
| Daily attendance only | High | AttendanceEvent history |
| Local duration/classification | High | Backend-derived values |
| No geofence | Medium | Future feature only |
| Logbook title/description absent | High | Add fields |
| Logbook status mismatch | High | Revision/resubmission states |
| Documents local-only | Critical | PlacementDocument and protected storage |
| Assessment formula unenforced | High | Server calculation service |
| ID-only queue | High | Structured mutation queue later |

## 6. Canonical Domain Model

~~~text
User
├── StudentProfile
├── OrganizationSupervisor membership
├── SupervisorAssignment
├── Assessment assessor
├── Notification recipient
└── Review/approval actor

StudentProfile
├── Application
└── Placement

Placement
├── Organization
├── SupervisorAssignment
├── AttendanceRecord
│   └── AttendanceEvent
├── LogbookEntry
├── PlacementDocument
├── FinalReport
├── SupervisionVisit
├── Assessment
└── Completion
~~~

Placement is the central attachment context. Child records reference the placement rather than duplicating student/organization relationships.

## 7. Proposed PostgreSQL/PostGIS Schema

### Existing tables to retain

Retain User, StudentProfile, Organization, OrganizationContact, OrganizationSupervisor, Application, Placement, SupervisorAssignment, SupervisionVisit, FinalReport, Completion, all assessment tables, and Notification.

### User

Retain email, hashed password, names, role, account status, active/staff/superuser flags, and timestamps. Enforce normalized unique email. Never serialize the password. Keep the existing primary key type initially and serialize IDs as strings in JSON.

### StudentProfile

Retain UUID ID, one-to-one user, unique registration number, phone, department, programme, positive year, admission year, academic status, and timestamps. Compose name/email/role through the API.

### Organization

Retain name, controlled organization type, optional registration/email/phone/website, address/county/town, active state, timestamps, and PointField(location, SRID 4326) with a spatial index.

### Application

Retain student, organization, title, department, description, objectives, dates, status, submission/review/rejection/withdrawal/conversion metadata, and timestamps. Transitions occur through services, not arbitrary serializer PATCH.

### Placement

Retain student, application, organization, title, department, description, objectives, dates, lifecycle/approval fields, approval actor/time, placement PointField(SRID 4326), activation/suspension/cancellation metadata, and timestamps. Retain direct supervisor fields only for compatibility; new supervisor writes use SupervisorAssignment. The API must continue accepting the mobile-editable organization, address/location, department, start date, and expected end date fields and persist them without adding a new student-facing approval barrier.

### SupervisorAssignment

Retain placement, supervisor user, type, assignment/end dates, primary flag, and timestamps. Validate role/type, organization membership, date range, and one primary active assignment per placement/type.

### AttendanceRecord

Retain one daily summary per placement/date with check-in/out timestamps, raw points, raw accuracies, status, verification status, notes, verifier, and timestamps. Do not overload status with complete/incomplete.

### AttendanceEvent — NEW

~~~text
id                  UUID primary key
attendance_record   FK, CASCADE
event_type          CHECK_IN / CHECK_OUT
occurred_at         timezone-aware datetime
location            Point SRID 4326
accuracy_meters     non-negative decimal
accuracy_class      server-derived GOOD / FAIR / POOR
client_mutation_id  unique idempotency key
captured_by         FK User
created_at          server timestamp
~~~

Use a spatial index, record/time index, and unique client mutation key. The daily record is a summary of immutable events.

### LogbookEntry

Retain placement, entry type, period, tasks, skills, tools, challenges, solutions, hours, status, submission/review/revision metadata, and timestamps. Add title and description because the active mobile form captures them.

Canonical states:

~~~text
DRAFT -> SUBMITTED -> UNDER_REVIEW -> APPROVED
                         └-> REVISION_REQUIRED -> RESUBMITTED -> UNDER_REVIEW
~~~

### PlacementDocument — NEW

~~~text
id
placement
document_type: PLACEMENT_LETTER / IDENTIFICATION / INSURANCE / OTHER
title
original_filename
storage_key or protected file
mime_type
file_size
status: UPLOADED / UNDER_REVIEW / APPROVED / REVISION_REQUIRED / REJECTED
uploaded_by
reviewed_by
review_notes
uploaded_at
reviewed_at
created_at
updated_at
~~~

Keep local mobile URI separate from the server storage reference. Files are protected by authorization.

### Reports, visits, assessments, notifications, completion

Existing FinalReport, SupervisionVisit, assessment tables, Notification, and Completion are usable foundations. Expose their actors, timestamps, locations, criteria, scores, and summaries through serializers.

The assessment calculation service must apply:

~~~text
Industrial Supervisor Evaluation: 0.40
Faculty Logbook + Technical Report: 0.35
Oral Defense: 0.25
~~~

If the existing FINAL type cannot distinguish report/logbook from oral defense, add controlled component semantics rather than inferring from free text.

### AuditEvent — NEW, justified

Add actor, event type, entity type/id, safe change summary, timestamp, and request ID before production approvals. Never capture passwords or tokens.

## 8. Existing Model Decision Matrix

| Model | Decision | Reason | Required change |
|---|---|---|---|
| User | MODIFY | Correct identity foundation | Auth, permissions, safe serializers |
| StudentProfile | KEEP/MODIFY | Matches registration/student data | DTO composition/policy |
| Organization | KEEP | Matches host/GIS needs | Projection and scope |
| OrganizationContact | KEEP | Structured host contacts | API/admin exposure later |
| OrganizationSupervisor | KEEP/MODIFY | Organization membership | Staff contact policy |
| Application | KEEP/MODIFY | Existing lifecycle | Transition services and DTO |
| Placement | KEEP/MODIFY | Central attachment and existing mobile editing contract | Persist mobile-editable fields; do not impose a new student-facing approval workflow |
| Direct placement supervisor fields | RETAIN TEMPORARILY | Data compatibility | Read-only; assignments canonical |
| SupervisorAssignment | KEEP | Correct assignment history | Projection/permissions |
| AttendanceRecord | MODIFY | Correct summary/raw GPS | Event relationship/derived metrics |
| AttendanceEvent | NEW | Repeated checkout/audit | Immutable spatial events |
| LogbookEntry | MODIFY | Core workflow exists | Title/description/transitions |
| PlacementDocument | NEW | No server file entity | Secure metadata/storage/review |
| FinalReport | KEEP/MODIFY | Matches active report | Managed file link later |
| SupervisionVisit | KEEP/MODIFY | Supports future/student view | Permissions/API |
| Assessment tables | KEEP/MODIFY | Suitable criteria model | Component policy/calculation |
| Notification | KEEP/MODIFY | Maps to client | Workflow event generation |
| Completion | KEEP/MODIFY | Matches institutional completion | Server readiness |
| Dashboard duplicate tables | DO NOT CREATE | Dashboard is an API client | Query services/read projections |

## 9. Authentication and Authorization

The mobile authentication experience remains local and is frozen. Backend authorization is still required for institutional synchronization, but it is a separate infrastructure boundary and must not replace the current mobile login/register screens.

The synchronization layer should establish a protected server identity mapping for the locally authenticated student. The precise credential/bootstrap mechanism is an implementation decision, but it must be transparent to the student workflow and must never trust an arbitrary registration number alone. Once linked, backend authorization must scope every synchronization request to the mapped student.

Use a production-safe backend access mechanism compatible with the dependency policy:

- Django password hashing;
- secure storage for any backend sync credential;
- expiry/revocation for backend sync credentials;
- account status checks;
- HTTPS;
- rate limiting;
- generic login errors;
- no password/token logging.

Student synchronization access is restricted to the locally authenticated student’s mapped profile, applications, placement, assignments as read-only, attendance, logbooks, documents, reports, assessments/results, visits as read-only, completion, and notifications.

Industry supervisors access only actively assigned placements/students, permitted logbooks/progress, visits, and industry assessment. Academic supervisors access assigned placements/students, supervision, logbooks, reports, and academic assessment. Faculty/admin access is limited by institutional/department scope.

Every queryset and detail endpoint must enforce these relationships. Changing an ID in a URL must not reveal another student.

## 10. API Contract

All APIs use /api/v1/, camelCase JSON, ISO dates, UTC datetimes, pagination, and:

~~~json
{
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "The request could not be processed.",
    "fields": {},
    "requestId": "request-id"
  }
}
~~~

### Backend synchronization identity

The following endpoints are for central institutional-data enrollment and synchronization, not a replacement mobile login flow:

| Method | URL | Role | Request | Response/rules |
|---|---|---|---|---|
| POST | /sync/enroll/ | Local registration bridge plus approved bootstrap proof | Name, registration, email, phone, department, programme, year; no local password | Atomically create/link User + StudentProfile and issue a revocable sync credential |
| POST | /sync/refresh/ | Existing sync credential | Refresh material | Renew synchronization authorization; no mobile login UI |
| POST | /sync/revoke/ | Existing sync credential | Installation/session identifier | Revoke synchronization authorization |
| GET | /sync/me/ | Sync credential | None | Mapped student and synchronization scope |

Faculty and future supervisor web clients may use separate backend authentication later. Those web flows must not be used to replace the current mobile login/register experience.

### Student/application/placement

| Method | URL | Role | Request | Rules |
|---|---|---|---|---|
| GET | /students/me/ | Student | None | Own profile |
| PATCH | /students/me/ | Student | Allowed contact fields | Academic identity changes restricted |
| GET | /applications/ | Student/faculty | Filters | Scoped list |
| POST | /applications/ | Student | Title, organizationId, department, descriptions, dates | Draft/date validation |
| PATCH | /applications/{id}/ | Student/faculty | Draft fields | State-limited |
| POST | /applications/{id}/submit/ | Student | Mutation ID optional | Draft/revision only |
| POST | /applications/{id}/review/ | Faculty | Decision/reason | Server transition/audit |
| GET | /placements/current/ | Student | None | Current placement |
| GET | /placements/{id}/ | Authorized | None | Object scope |
| PATCH | /placements/{id}/ | Synchronized student/faculty | Mobile placement fields | Persist the existing mobile edits; validate basic integrity and ownership without adding a new student-facing approval workflow |
| GET | /placements/{id}/supervisors/ | Authorized | None | Assignment projection |
| GET | /organizations/{id}/ | Authorized | None | Structured organization |

### Attendance

| Method | URL | Role | Request | Rules |
|---|---|---|---|---|
| GET | /attendance/ | Student/faculty/supervisor | Placement/date filters | Scoped summaries |
| POST | /attendance/events/ | Student | Placement, date, event, time, lat/lon, accuracy, mutation ID | Ownership, active placement, classification, idempotency |
| GET | /attendance/today/ | Student | Placement | Summary plus events |
| GET | /attendance/summary/ | Student/faculty | Date/student/placement | Server hours/completeness/percentage/anomalies |
| POST | /attendance/{id}/verify/ | Faculty/admin | Decision/notes | Verification, raw events immutable |

### Logbooks

| Method | URL | Role | Request | Rules |
|---|---|---|---|---|
| GET | /logbooks/ | Student/faculty/supervisor | Placement/status/date | Scoped pagination |
| POST | /logbooks/ | Student | Full mobile form plus mutation ID | Own placement/period validation |
| PATCH | /logbooks/{id}/ | Student | Draft/revision content | Locked after submission |
| POST | /logbooks/{id}/submit/ | Student | Mutation ID optional | Valid transition |
| POST | /logbooks/{id}/review/ | Supervisor/faculty | Decision/comments/revision notes | Actor/status/audit |

### Documents/reports

| Method | URL | Role | Request | Rules |
|---|---|---|---|---|
| GET | /placements/{id}/documents/ | Student/faculty | None | Placement scope |
| POST | /placements/{id}/documents/ | Student/faculty | Multipart file/type/title | File validation |
| POST | /documents/{id}/replace/ | Student/faculty | Multipart file | Preserve history |
| GET | /documents/{id}/download/ | Authorized | None | Protected access |
| POST | /documents/{id}/review/ | Faculty/admin | Status/notes | Review transition |
| GET | /placements/{id}/report/ | Student/faculty | None | Current report |
| POST | /placements/{id}/reports/ | Student | Title/summary | Draft/version |
| PATCH | /reports/{id}/ | Student | Draft/revision fields | State-limited |
| POST | /reports/{id}/submit/ | Student | Mutation ID optional | Submission |
| POST | /reports/{id}/review/ | Faculty | Decision/comments | Review transition |

### Supervision/assessment/completion/notifications

| Method | URL | Role | Request | Rules |
|---|---|---|---|---|
| GET | /placements/{id}/visits/ | Student/assigned supervisor/faculty | Filters | Scope |
| POST | /placements/{id}/visits/ | Faculty/assigned supervisor | Schedule/visit fields | Assignment validation |
| PATCH | /visits/{id}/ | Assigned supervisor/faculty | Visit fields | Status/time/location validation |
| GET | /placements/{id}/assessments/ | Student/assessor/faculty | None | Projection |
| POST | /assessments/{id}/scores/ | Assessor | Criterion scores/comments | Role/range |
| POST | /assessments/{id}/submit/ | Assessor | None | Required criteria |
| GET | /placements/{id}/completion/ | Student/faculty | None | Readiness calculation |
| POST | /placements/{id}/completion/review/ | Faculty | Decision/notes | Child records checked |
| GET | /notifications/ | Authenticated | Filters | Recipient only |
| POST | /notifications/{id}/read/ | Recipient | None | Recipient only |

## 11. Faculty Dashboard API and Student 360

Dashboard endpoints:

~~~text
GET /api/v1/faculty/dashboard/overview/
GET /api/v1/faculty/students/
GET /api/v1/faculty/students/{id}/360/
GET /api/v1/faculty/placements/
GET /api/v1/faculty/organizations/
GET /api/v1/faculty/gis/attachments/
GET /api/v1/faculty/attendance/
GET /api/v1/faculty/logbooks/
GET /api/v1/faculty/supervisors/
GET /api/v1/faculty/alerts/
GET /api/v1/faculty/reports/
GET /api/v1/faculty/assessments/
GET /api/v1/faculty/analytics/
~~~

All registries need pagination and filters for department, programme, cohort, organization, supervisor, status, dates, and search.

GET /api/v1/faculty/students/{id}/360/ should return a bounded summary containing:

~~~text
student
placement
organization
supervisors
attendanceSummary
progress
attentionFlags
documentSummary
reportSummary
assessmentSummary
supervisionSummary
completion
~~~

Large collections remain separate paginated links for attendance, logbooks, documents, reports, visits, and assessments. The dashboard must not maintain a duplicate database.

## 12. Attendance, GPS, Documents, Reports, Supervision, Completion

### GPS/PostGIS

| Entity | Geometry | SRID | Index | Purpose |
|---|---|---:|---|---|
| Organization | Point | 4326 | GiST | Host map |
| Placement | Point | 4326 | GiST | Attachment location |
| AttendanceEvent | Point | 4326 | GiST | GPS evidence |
| SupervisionVisit | Point | 4326 | GiST | Visit location |
| Future Geofence | Polygon | 4326 | GiST | Boundary queries |

Validate coordinate ranges, store consistent point order, and use PostGIS distance queries for maps and future geofences. No geofence exists today.

### Attendance ownership

Mobile captures permission result, time, coordinates, raw accuracy, event intent, and client mutation ID. Backend validates placement ownership/active state, classifies accuracy, validates ordering, derives hours/completeness, handles idempotency, and flags anomalies. Database stores immutable raw events plus daily summaries. Dashboard visualizes and aggregates.

### Documents

The local URI and server reference are separate. The backend stores metadata, protected storage key, review status, uploader/reviewer, and timestamps. Files are not public by default.

### Reports

The existing FinalReport supports title, summary, version, status, submission, review comments, revision notes, and approval. Keep it, add APIs, and connect file references to managed documents later.

### Supervision

Keep SupervisorAssignment as canonical. SupervisionVisit supports SCHEDULED, COMPLETED, MISSED, and CANCELLED with scheduled/visited times, location, observations, issues, recommendations, follow-up actions, and notes. Students read; assigned supervisors/faculty write within scope.

### Completion

Completion readiness depends on placement, verified hours, attendance, logbooks, supervision, assessment components, approved report, and required documents. Completion status remains a workflow status; readiness and missing requirements are server-derived.

## 13. Server-versus-Client Responsibility

| Responsibility | Mobile | Backend | Database | Dashboard |
|---|---|---|---|---|
| UI/form | Owns | No | No | Owns dashboard UI |
| Password | Transient capture | Hash/validate | Hash only | No |
| GPS capture | Owns | Validates | Stores event | Visualizes |
| GPS classification | Preview | Authoritative | Raw/optional derived | Displays |
| Attendance hours | Preview | Calculates | Summary/history | Aggregates |
| Placement draft | Captures/cache | Validates | Persists | Reads/edits by role |
| Placement approval | No | Owns transition | Actor/time | Initiates by role |
| Logbook draft | Captures/cache | Validates on sync | Persists | Reads |
| Logbook review | No | Owns transition | Actor/comments | Initiates |
| Local file URI | Owns | Never trusts | Never stores as server path | No |
| Server document | Displays | Authorizes | Metadata/storage key | Reviews |
| Final score | Displays | Calculates | Stores/audits | Displays |
| Notifications | Reads/marks read | Generates | Persists | Reads |
| Audit history | No | Creates | Persists | Reads authorized data |

## 14. Offline/Cache Strategy

Do not build a general synchronization engine initially.

~~~text
Mobile UI
├── API-backed repository
├── local cache
└── pending mutation queue
        ↓
    Django API
        ↓
 PostgreSQL/PostGIS
~~~

Future queue fields:

~~~text
operation, entityType, entityId or temporaryClientId, payload,
clientMutationId, createdAt, retryCount, lastError,
state, serverVersion or updatedAt
~~~

First policy: offline logbook drafts, queued attendance events, queued document retry, refresh after success, no silent conflict resolution, and visible conflict handling. An explicit authorized placement edit from the existing mobile workflow must still be accepted and persisted, including for an already active placement.

## 15. Security and Data Integrity

Required security:

- hashed passwords for backend-managed accounts and secure storage for any sync credential;
- HTTPS and strict hosts/origins;
- object/queryset permissions;
- protected document downloads;
- upload size/type validation;
- role-limited GPS access;
- audit review/approval actions;
- no sensitive logging;
- DEBUG=False in production;
- secret manager/environment configuration;
- least-privilege database account;
- backups and retention.

Required integrity:

- unique email/registration;
- one profile per user;
- valid date ranges;
- one active placement per student;
- existing placement lifecycle fields may retain institutional approval/activation state, but those lifecycle rules must not block the existing mobile-editable field contract or create a new student-facing approval/change-request workflow;
- application/placement consistency;
- valid supervisor role/type and organization;
- one primary active supervisor per placement/type;
- one daily attendance summary per placement/date;
- immutable/idempotent attendance events;
- non-negative accuracy/hours;
- valid/unique logbook periods;
- review states require actor/time;
- score range and component completeness;
- immutable published assessments, approved reports, and approved completion decisions; placement edits remain governed by the existing mobile editing contract;
- placement-scoped document access.

## 16. Migration Strategy

### Safe additions

1. Add LogbookEntry title/description with compatible defaults.
2. Add PlacementDocument.
3. Add AttendanceEvent.
4. Add API-derived hours/completeness/GPS classification.
5. Add assessment calculation service.
6. Add serializers/services/permissions.
7. Add audit events before production approvals.

### Required modifications

- authentication/token configuration;
- placement and logbook transition services;
- event-based attendance ingestion;
- document storage/review workflow;
- dashboard query services;
- environment-driven database/GIS settings.

### Destructive changes to defer

- deleting direct supervisor fields;
- changing primary key types;
- renaming tables/status values;
- deleting historical attendance;
- replacing document_reference before file migration;
- collapsing assessment definitions/criteria.

Use additive migrations, data migrations, compatibility serializers, and deprecation periods.

## 17. Testing Strategy

### Backend/service tests

Central enrollment atomicity/uniqueness, no-local-password-copy policy, placement constraints, supervisor role validation, attendance event ordering/idempotency, GPS thresholds, hours/completeness, logbook transitions, document access/status, report immutability, assessment score ranges and weighted calculation, completion readiness, and notification scoping.

### API tests

Cross-student access denial, authorized mobile placement-edit persistence, supervisor assignment scope, faculty scope, protected file access, token lifecycle, validation/error contract, and idempotent submissions.

### End-to-end acceptance path

~~~text
local registration/login remains active
→ backend sync enrollment/linking
→ User + StudentProfile in PostgreSQL
→ revocable synchronization authorization
→ current placement
→ GPS check-in event
→ GPS check-out event
→ attendance summary/history
→ logbook submission
→ faculty reads actual logbook
→ document upload/review
→ report submission/review
→ supervisor/faculty/oral assessments
→ server final score
→ dashboard reads the same records
~~~

## 18. Implementation Roadmap

1. Freeze canonical architecture, status transitions, DTOs, errors, assessment semantics, document policy, and permissions.
2. Add logbook fields, documents, attendance events, assessment service, audit support, and additive migrations.
3. Implement backend sync authorization, role permissions, and object scoping without replacing local mobile authentication.
4. Implement student profile, application, placement, organization, supervisor, attendance, logbook, document, report, notification, and completion APIs.
5. Add ApiRepository behind existing mobile interfaces while retaining LocalDemoRepository/demo mode and local cache.
6. Test mobile → API → PostgreSQL/PostGIS data flow and offline retries.
7. Implement faculty dashboard APIs.
8. Build the dashboard as an API client.
9. Implement faculty review/approval and audit workflows.
10. Implement the supervisor portal using the same API/database.
11. Harden and deploy production infrastructure.

## 19. Risks and Open Decisions

Risks:

- demo accounts contain plaintext passwords;
- the API surface is empty;
- PostgreSQL credentials/environment are incomplete;
- the backend must preserve the existing mobile placement editing contract while still validating ownership, dates, and coordinate/data integrity;
- daily attendance alone loses repeat checkout history;
- local files cannot become institutional records without PlacementDocument;
- logbook title/description would be lost without backend changes;
- supervision/assessment routes do not render dedicated screens;
- local GIS paths are not portable;
- dashboard aggregates may need dedicated query services/indexes.

Open decisions:

1. Transparent backend sync-credential/bootstrap mechanism that does not replace local mobile authentication.
2. Canonical location for staff phone numbers.
3. Initial file storage provider.
4. Whether title is mandatory for historical logbooks.
5. Controlled assessment component names for report/logbook and oral defense.
6. Whether the eight-hour rule is globally fixed or configurable.
7. Whether geofencing is required in the first attendance release.
8. Faculty department scope.
9. Retention/visibility policy for raw GPS data.

## 20. Recommended Next Step

Approve these decisions before implementation:

1. AttendanceEvent is authoritative GPS history.
2. PlacementDocument is the server file entity.
3. Logbook title and description are persisted.
4. Hours, completeness, and GPS classification are server-derived.
5. SupervisorAssignment is the canonical placement-supervisor relationship.
6. Assessment components and 40/35/25 calculation are server-defined.
7. Backend sync authorization and object permissions are mandatory before API use, while mobile authentication remains local.
8. The mobile application is frozen for this redesign.
9. The existing mobile placement editing fields are accepted and persisted exactly.

After approval, implement backend foundation/migrations first, then synchronization authorization and student data APIs. Keep the current mobile screens and local authentication intact while progressively adding backend persistence/synchronization behind the existing repository boundary.
