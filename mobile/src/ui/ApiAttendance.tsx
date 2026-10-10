import React, { useEffect, useState } from 'react';
import * as Location from 'expo-location';
import { ActivityIndicator, Alert, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { AttendanceRecord } from '../domain/types';
import { ApiError } from '../services/apiClient';
import { AttendanceEventRequest } from '../services/apiContracts';
import { ApiRepository } from '../services/apiRepository';
import { RepositoryState } from '../services/iblRepository';
import { accuracyStatus, attendanceMetrics, formatDateTime, formatTime, workingHours } from '../services/demoMetrics';
import { BrandHeader } from './BrandHeader';
import { AttendanceScreen } from './AttendanceScreen';
import { colors, common, spacing } from './theme';

const today = () => new Date().toISOString().slice(0, 10);

export function ApiAttendance({ state, repository, open }: { state: RepositoryState; repository: ApiRepository; open: () => void }) {
  const [records, setRecords] = useState<AttendanceRecord[]>(state.attendance);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const refresh = async () => {
    setLoading(true);
    setError('');
    try { setRecords(await repository.listAttendance()); }
    catch (value) { setError(value instanceof Error ? value.message : 'Unable to load attendance.'); }
    finally { setLoading(false); }
  };
  useEffect(() => { refresh(); }, []);
  useEffect(() => { setRecords(state.attendance); }, [state.attendance]);
  if (!state.placement.id) return <View style={styles.loading}><Text style={styles.error}>No active placement is available for attendance.</Text></View>;
  if (loading && !records.length) return <View style={styles.loading}><ActivityIndicator color={colors.teal} /><Text style={common.muted}>Loading attendance...</Text></View>;
  if (error && !records.length) return <View style={styles.loading}><Text style={styles.error}>{error}</Text><Pressable style={styles.retry} onPress={refresh}><Text style={styles.retryText}>Retry</Text></Pressable></View>;
  const nextState = { ...state, attendance: records };
  return <View style={styles.screen}><AttendanceScreen state={nextState} open={() => { if (records.find(item => item.date === today())?.checkOutAt) { Alert.alert('Already checked out', 'This attendance session is already complete.'); return; } open(); }} /><View style={styles.refresh}><Pressable onPress={refresh} disabled={loading}><Text style={styles.retryText}>{loading ? 'Refreshing...' : 'Refresh attendance'}</Text></Pressable>{error && <Text style={styles.error}>{error}</Text>}</View></View>;
}

export function ApiAttendanceCapture({ state, repository, back, onSaved }: { state: RepositoryState; repository: ApiRepository; back: () => void; onSaved?: (records: AttendanceRecord[]) => void }) {
  const [records, setRecords] = useState<AttendanceRecord[]>(state.attendance);
  const [loading, setLoading] = useState(true);
  const [loadError, setLoadError] = useState('');
  const [capture, setCapture] = useState<{ latitude: number; longitude: number; accuracy: number; capturedAt: string }>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    let active = true;
    repository.listAttendance().then(value => { if (active) { setRecords(value); setLoadError(''); } }).catch(value => { if (active) { const message = value instanceof Error ? value.message : 'Unable to refresh attendance from the server.'; setLoadError(message); setError(message); } }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [repository]);
  const existing = records.find(item => item.date === today());
  const checkout = !!existing?.checkInAt && !existing.checkOutAt;
  if (!state.placement.id) return <View style={styles.loading}><BrandHeader title="Attendance" back={back} /><Text style={styles.error}>No active placement is available for attendance.</Text></View>;
  const captureLocation = async () => {
    if (loading || loadError) { setError(loadError || 'Attendance is still being refreshed. Please try again.'); return; }
    setBusy(true); setError('');
    try {
      const permission = await Location.requestForegroundPermissionsAsync();
      if (permission.status !== 'granted') throw new Error('Location permission is required to record attendance.');
      const position = await Location.getCurrentPositionAsync({ accuracy: Location.Accuracy.High });
      setCapture({ latitude: position.coords.latitude, longitude: position.coords.longitude, accuracy: position.coords.accuracy ?? 999, capturedAt: new Date().toISOString() });
    } catch (value) { setError(value instanceof Error ? value.message : 'Unable to determine your location. Please try again.'); }
    finally { setBusy(false); }
  };
  const confirm = async () => {
    if (loading || loadError) { setError(loadError || 'Attendance is still being refreshed. Please try again.'); return; }
    if (!capture) { setError('Capture your current location before confirming.'); return; }
    setBusy(true); setError('');
    const payload: AttendanceEventRequest = { placementId: state.placement.id, attendanceDate: today(), eventType: checkout ? 'CHECK_OUT' : 'CHECK_IN', occurredAt: capture.capturedAt, latitude: capture.latitude, longitude: capture.longitude, accuracyMeters: capture.accuracy, clientMutationId: `mobile-${Date.now()}` };
    try {
      await repository.createAttendanceEvent(payload);
      const refreshed = await repository.listAttendance();
      setRecords(refreshed);
      onSaved?.(refreshed);
      Alert.alert(checkout ? 'Check-out successful' : 'Check-in successful', `Saved at ${formatTime(payload.occurredAt)}.`, [{ text: 'Go to attendance', onPress: back }]);
    } catch (value) {
      const message = value instanceof ApiError && value.fields ? `${value.message}` : value instanceof Error ? value.message : 'Unable to save attendance. Please try again.';
      setError(message);
    } finally { setBusy(false); }
  };
  return <ScrollView contentContainerStyle={common.content}><BrandHeader title={checkout ? 'Check Out' : 'Check In'} back={back} /><Text style={common.muted}>Capture your placement attendance using the device location.</Text>{loading && <Text style={common.muted}>Refreshing today’s attendance status…</Text>}<View style={[common.card, common.shadow, { marginTop: spacing.lg }]}><Text style={common.section}>Current location</Text>{capture ? <><Text style={styles.value}>Latitude: {capture.latitude.toFixed(6)}</Text><Text style={styles.value}>Longitude: {capture.longitude.toFixed(6)}</Text><Text style={styles.value}>GPS accuracy: {Math.round(capture.accuracy)} metres ({accuracyStatus(capture.accuracy)})</Text><Text style={styles.value}>Captured: {formatDateTime(capture.capturedAt)}</Text></> : <Text style={common.muted}>Location has not been captured yet.</Text>}<Pressable style={[styles.secondary, busy && styles.disabled]} onPress={captureLocation} disabled={busy}><Text style={styles.retryText}>{busy ? 'Working...' : capture ? 'Recapture location' : 'Capture current location'}</Text></Pressable>{error && <Text style={styles.error}>{error}</Text>}</View>{capture && <Pressable style={[styles.primary, busy && styles.disabled]} onPress={confirm} disabled={busy}><Text style={styles.primaryText}>{busy ? 'Saving...' : `Confirm check-${checkout ? 'out' : 'in'}`}</Text></Pressable>}</ScrollView>;
}

const styles = StyleSheet.create({ screen: { flex: 1 }, loading: { flex: 1, alignItems: 'center', justifyContent: 'center', gap: spacing.sm }, refresh: { padding: spacing.sm, alignItems: 'center' }, retry: { marginTop: spacing.md, padding: spacing.sm, borderWidth: 1, borderColor: colors.teal, borderRadius: 9 }, retryText: { color: colors.teal, fontWeight: '800' }, error: { color: colors.error, backgroundColor: '#FEF2F2', padding: spacing.sm, borderRadius: 9, marginTop: spacing.sm }, value: { color: colors.text, fontWeight: '700', paddingVertical: 5 }, secondary: { minHeight: 48, borderWidth: 1, borderColor: colors.teal, borderRadius: 11, alignItems: 'center', justifyContent: 'center', marginTop: spacing.md }, primary: { minHeight: 50, backgroundColor: colors.teal, borderRadius: 11, alignItems: 'center', justifyContent: 'center', marginTop: spacing.md }, primaryText: { color: colors.white, fontWeight: '800' }, disabled: { opacity: 0.5 } });
