import { ApiClient } from './apiClient';
import { ApiRepository } from './apiRepository';

export type DataMode = 'LOCAL' | 'API';

export function getDataMode(value = process.env.EXPO_PUBLIC_DATA_MODE): DataMode {
  return value?.trim().toLowerCase() === 'api' ? 'API' : 'LOCAL';
}

export interface RepositorySelection {
  mode: DataMode;
  apiRepository?: ApiRepository;
}

export function createRepositorySelection(): RepositorySelection {
  const mode = getDataMode();
  if (mode !== 'API' || !process.env.EXPO_PUBLIC_API_URL) return { mode: 'LOCAL' };
  return { mode, apiRepository: new ApiRepository(new ApiClient()) };
}