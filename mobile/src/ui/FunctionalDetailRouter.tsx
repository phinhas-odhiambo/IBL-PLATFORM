import React from 'react';
import { RepositoryState } from '../services/iblRepository';
import { CheckInScreen } from './FunctionalAttendance';
import { LocationDetails, NotificationsDetails, OrganizationDetails, ProgressDetails, ReportDetails, SupervisorDetails } from './FunctionalSecondary';
import { DocumentsManager } from './DocumentsManager';
import { ProfessionalAssessments, ProfessionalLocation, ProfessionalNotifications, ProfessionalProgress, ProfessionalReport, ProfessionalSupervision } from './ProfessionalSecondary';
import { ApiRepository } from '../services/apiRepository';
import { DataMode } from '../services/repositorySelector';
import { ApiAttendanceCapture } from './ApiAttendance';

export type FunctionalDetail = 'CheckIn' | 'Organization' | 'Supervisor' | 'Location' | 'Progress' | 'Supervision' | 'Assessments' | 'Documents' | 'Notifications' | 'Report';
export function FunctionalDetailRouter({ screen, state, save, back, open, dataMode = 'LOCAL', apiRepository }: { screen: FunctionalDetail; state: RepositoryState; save: (state: RepositoryState) => Promise<void>; back: () => void; open: (screen: FunctionalDetail) => void; dataMode?: DataMode; apiRepository?: ApiRepository }) {
  if (screen === 'CheckIn' && dataMode === 'API' && apiRepository) return <ApiAttendanceCapture state={state} repository={apiRepository} back={back} />;
  if (screen === 'CheckIn') return <CheckInScreen state={state} save={save} back={back} />;
  if (screen === 'Organization') return <OrganizationDetails state={state} back={back} />;
  if (screen === 'Supervisor') return <SupervisorDetails state={state} back={back} />;
  if (screen === 'Location') return <ProfessionalLocation state={state} back={back} />;
  if (screen === 'Progress') return dataMode === 'API' ? <ProfessionalProgress state={state} back={back} /> : <ProgressDetails state={state} back={back} />;
  if (screen === 'Supervision') return <ProfessionalSupervision state={state} back={back} dataMode={dataMode} apiRepository={apiRepository} />;
  if (screen === 'Assessments') return <ProfessionalAssessments state={state} back={back} dataMode={dataMode} apiRepository={apiRepository} />;
  if (screen === 'Documents') return <DocumentsManager state={state} save={save} back={back} dataMode={dataMode} apiRepository={apiRepository} />;
  if (screen === 'Notifications') return <ProfessionalNotifications state={state} save={save} back={back} dataMode={dataMode} apiRepository={apiRepository} />;
  return <ProfessionalReport state={state} save={save} back={back} dataMode={dataMode} apiRepository={apiRepository} />;
}
