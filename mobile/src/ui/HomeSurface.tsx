import React from 'react';
import { StyleSheet, Text, View } from 'react-native';
import { RepositoryState } from '../services/iblRepository';
import { placementStatusFor } from '../services/demoMetrics';
import { BrandHeader } from './BrandHeader';
import { FunctionalHome } from './FunctionalHome';
import { colors, spacing } from './theme';

type Tab = 'Home' | 'Placement' | 'Attendance' | 'Logbook' | 'Profile';
type Detail = 'CheckIn' | 'Progress' | 'Documents' | 'Notifications' | 'Report';
export function HomeSurface({ state, go, open }: { state: RepositoryState; go: (tab: Tab) => void; open: (detail: Detail) => void }) { const status = placementStatusFor(state.placement.startDate, state.placement.expectedEndDate); return <View style={styles.surface}><BrandHeader title="Home" /><View style={styles.placement}><View style={styles.flex}><Text style={styles.label}>CURRENT PLACEMENT</Text><Text style={styles.organization}>{state.placement.organization || 'Placement not configured'}</Text><Text style={styles.period}>{state.placement.startDate} – {state.placement.expectedEndDate}</Text></View><Text style={[styles.status, { color: status === 'ACTIVE' ? colors.success : status === 'UPCOMING' ? colors.info : colors.muted }]}>{status}</Text></View><View style={styles.content}><FunctionalHome state={state} go={go} open={open} /></View></View>; }
const styles = StyleSheet.create({ surface: { flex: 1 }, content: { flex: 1 }, placement: { flexDirection: 'row', alignItems: 'center', backgroundColor: colors.tealPale, borderRadius: 14, marginHorizontal: spacing.lg, marginBottom: spacing.sm, padding: spacing.md }, flex: { flex: 1 }, label: { color: colors.teal, fontSize: 10, fontWeight: '900', letterSpacing: 1 }, organization: { color: colors.text, fontSize: 15, fontWeight: '800', marginTop: 3 }, period: { color: colors.muted, fontSize: 11, marginTop: 3 }, status: { fontSize: 11, fontWeight: '900', marginLeft: spacing.sm } });
