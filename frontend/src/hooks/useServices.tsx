import { createContext, useContext, type ReactNode } from 'react';
import type { FinFlowApi } from '../services/client';
import type { Clock } from '../services/clock';
import type { ApiMode } from '../services/config';
import type { MockControls } from '../mocks/mockClient';
import { api, clock, mockControls } from '../services/api';
import { config } from '../services/config';

export interface Services {
  api: FinFlowApi;
  clock: Clock;
  apiMode: ApiMode;
  mockControls: MockControls | null;
}

const defaultServices: Services = { api, clock, apiMode: config.apiMode, mockControls };
const ServicesContext = createContext<Services>(defaultServices);

/** Lets tests inject a fake api/clock; the app uses the module defaults. */
export function ServicesProvider({ value, children }: { value?: Partial<Services>; children: ReactNode }) {
  return <ServicesContext.Provider value={{ ...defaultServices, ...value }}>{children}</ServicesContext.Provider>;
}

export function useServices(): Services {
  return useContext(ServicesContext);
}
