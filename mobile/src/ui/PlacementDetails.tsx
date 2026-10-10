import React, { useEffect, useState } from 'react';
import DateTimePicker from '@react-native-community/datetimepicker';
import { ActivityIndicator, Alert, KeyboardAvoidingView, Platform, Pressable, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { Placement } from '../domain/types';
import { RepositoryState } from '../services/iblRepository';
import { placementStatusFor } from '../services/demoMetrics';
import { BrandHeader } from './BrandHeader';
import { colors, common, spacing } from './theme';
import { ApiRepository } from '../services/apiRepository';
import { DataMode } from '../services/repositorySelector';

type Detail = 'Organization' | 'Supervisor' | 'Location';
type Save = (state: RepositoryState) => Promise<void>;

export function PlacementDetails({ state, save, open, dataMode = 'LOCAL', apiRepository }: { state: RepositoryState; save: Save; open: (detail: Detail) => void; dataMode?: DataMode; apiRepository?: ApiRepository }) {
  const [editing, setEditing] = useState(false);
  const [placement, setPlacement] = useState<Placement | null>(dataMode === 'API' ? null : state.placement);
  const [supervisors, setSupervisors] = useState(dataMode === 'API' ? [] : state.supervisors);
  const [loading, setLoading] = useState(dataMode === 'API');
  const [error, setError] = useState('');
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    if (dataMode !== 'API' || !apiRepository) return;
    let active = true;
    setLoading(true);
    setError('');
    apiRepository.getCurrentPlacement().then(async current => {
      if (!active) return;
      if (!current) { setPlacement(null); setSupervisors([]); return; }
      const assignments = await apiRepository.getPlacementSupervisors(current.id);
      if (active) { setPlacement(current); setSupervisors(assignments); }
    }).catch(value => {
      if (active) setError(value instanceof Error ? value.message : 'Unable to load placement.');
    }).finally(() => { if (active) setLoading(false); });
    return () => { active = false; };
  }, [apiRepository, dataMode, retry]);

  if (loading) return <View style={styles.center}><ActivityIndicator color={colors.teal} /><Text style={common.muted}>Loading placement…</Text></View>;
  if (error) return <ScrollView contentContainerStyle={common.content}><BrandHeader title="Placement" /><View style={styles.error}><Text style={styles.errorText}>{error}</Text><Primary label="Retry" onPress={() => setRetry(value => value + 1)} /></View></ScrollView>;
  if (!placement) {
    if (editing) return <PlacementForm state={state} save={save} close={() => setEditing(false)} dataMode={dataMode} apiRepository={apiRepository} creating />;
    return <ScrollView contentContainerStyle={common.content}><BrandHeader title="Placement" /><View style={styles.empty}><Text style={styles.emptyTitle}>No placement found</Text><Text style={common.muted}>Enter your placement details to connect your IBL record.</Text><Primary label="Add placement" onPress={() => setEditing(true)} /><Primary label="Retry" onPress={() => setRetry(value => value + 1)} /></View></ScrollView>;
  }

  return <ScrollView contentContainerStyle={common.content}><BrandHeader title="Placement" />{editing ? <PlacementForm state={{ ...state, placement }} save={save} close={() => setEditing(false)} dataMode={dataMode} apiRepository={apiRepository} /> : <><View style={[common.card, common.shadow]}><Text style={common.label}>PLACEMENT STATUS</Text><Text style={[styles.status, { color: placement.status === 'ACTIVE' ? colors.success : placement.status === 'UPCOMING' ? colors.info : colors.muted }]}>{placement.status}</Text><Row label="Organization" value={placement.organization || 'Not provided'} /><Row label="Location" value={placement.address || 'Not provided'} /><Row label="Department" value={placement.department || 'Not provided'} /><Row label="Attachment period" value={`${placement.startDate} – ${placement.expectedEndDate}`} /></View><Primary label="Edit placement" onPress={() => setEditing(true)} /><Text style={common.section}>Placement actions</Text><Action title="View organization" sub={placement.organization || 'Not provided'} onPress={() => open('Organization')} /><Action title="Contact supervisor" sub={supervisors.find(item => item.type === 'INDUSTRY')?.name || 'Not assigned'} onPress={() => open('Supervisor')} /><Action title="Organization location" sub={placement.address || 'Location not configured'} onPress={() => open('Location')} /></>}</ScrollView>;
}

function PlacementForm({ state, save, close, dataMode = 'LOCAL', apiRepository, creating = false }: { state: RepositoryState; save: Save; close: () => void; dataMode?: DataMode; apiRepository?: ApiRepository; creating?: boolean }) {
  const [values, setValues] = useState({ organization: creating ? '' : state.placement.organization, title: creating ? '' : state.placement.title, address: creating ? '' : state.placement.address || '', department: creating ? '' : state.placement.department, startDate: creating ? '' : state.placement.startDate, endDate: creating ? '' : state.placement.expectedEndDate });
  const [picker, setPicker] = useState<'start' | 'end' | null>(null);
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof values, value: string) => setValues(old => ({ ...old, [key]: value }));
  const parseDate = (value: string) => { const parts = value.split('-').map(Number); return parts.length === 3 && parts.every(Number.isFinite) ? new Date(parts[0], parts[1] - 1, parts[2]) : new Date(); };
  const choose = (date?: Date) => { if (date) { const value = `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}-${String(date.getDate()).padStart(2, '0')}`; set(picker === 'start' ? 'startDate' : 'endDate', value); } setPicker(null); };
  const submit = async () => {
    if (!values.organization.trim() || !values.title.trim() || !values.address.trim() || !values.department.trim()) return Alert.alert('Complete placement details', 'Organization, placement title, location, and department are required.');
    if (!/^\d{4}-\d{2}-\d{2}$/.test(values.startDate) || !/^\d{4}-\d{2}-\d{2}$/.test(values.endDate)) return Alert.alert('Check dates', 'Use the date picker to select valid dates.');
    if (values.endDate < values.startDate) return Alert.alert('Check dates', 'End date cannot be before start date.');
    setBusy(true);
    try {
      if (dataMode === 'API' && apiRepository) {
        const remote = creating
          ? await apiRepository.createPlacement({ organizationName: values.organization.trim(), title: values.title.trim(), organizationAddress: values.address.trim(), organizationDepartment: values.department.trim(), startDate: values.startDate, expectedEndDate: values.endDate })
          : await apiRepository.updatePlacement(state.placement.id, { organizationName: values.organization.trim(), organizationAddress: values.address.trim(), organizationDepartment: values.department.trim(), title: values.title.trim(), startDate: values.startDate, expectedEndDate: values.endDate, description: state.placement.description });
        await save({ ...state, placement: remote });
      } else {
        const updated: Placement = { ...state.placement, organization: values.organization.trim(), title: values.title.trim(), address: values.address.trim(), department: values.department.trim(), startDate: values.startDate, expectedEndDate: values.endDate, status: placementStatusFor(values.startDate, values.endDate) };
        await save({ ...state, placement: updated });
      }
      close();
    } catch (value) { Alert.alert('Unable to save placement', value instanceof Error ? value.message : 'The placement could not be saved.'); } finally { setBusy(false); }
  };
  return <KeyboardAvoidingView behavior={Platform.OS === 'ios' ? 'padding' : 'height'}><BrandHeader title={creating ? 'Add placement' : 'Edit placement'} back={close} /><Field label="Company / organization name" value={values.organization} onChangeText={value => set('organization', value)} placeholder="Organization name" /><Field label="Placement title" value={values.title} onChangeText={value => set('title', value)} placeholder="Placement title" /><Field label="Organization location" value={values.address} onChangeText={value => set('address', value)} placeholder="Address or location description" /><Field label="Department" value={values.department} onChangeText={value => set('department', value)} placeholder="Department" /><DateField label="Start date" value={values.startDate || 'Select start date'} onPress={() => setPicker('start')} /><DateField label="End date" value={values.endDate || 'Select end date'} onPress={() => setPicker('end')} />{picker && <DateTimePicker value={parseDate(picker === 'start' ? values.startDate : values.endDate)} mode="date" display="default" onChange={(_, date) => choose(date)} />}<Primary label={busy ? 'Saving…' : 'Save placement'} onPress={submit} disabled={busy} /></KeyboardAvoidingView>;
}

function Field({ label, value, onChangeText, placeholder }: { label: string; value: string; onChangeText: (value: string) => void; placeholder: string }) { return <View style={styles.field}><Text style={styles.label}>{label}</Text><TextInput style={styles.input} value={value} onChangeText={onChangeText} placeholder={placeholder} placeholderTextColor="#9CA3AF" /></View>; }
function DateField({ label, value, onPress }: { label: string; value: string; onPress: () => void }) { return <View style={styles.field}><Text style={styles.label}>{label}</Text><Pressable style={styles.input} onPress={onPress}><Text style={styles.date}>{value}</Text></Pressable></View>; }
function Row({ label, value }: { label: string; value: string }) { return <View style={styles.row}><Text style={common.muted}>{label}</Text><Text style={styles.value}>{value}</Text></View>; }
function Action({ title, sub, onPress }: { title: string; sub: string; onPress: () => void }) { return <Pressable style={styles.action} onPress={onPress}><View style={styles.flex}><Text style={styles.actionTitle}>{title}</Text><Text style={common.muted}>{sub}</Text></View><Text style={styles.chevron}>›</Text></Pressable>; }
function Primary({ label, onPress, disabled }: { label: string; onPress: () => void; disabled?: boolean }) { return <Pressable style={[styles.primary, disabled && styles.disabled]} disabled={disabled} onPress={onPress}><Text style={styles.primaryText}>{label}</Text></Pressable>; }
const styles = StyleSheet.create({ center: { flex: 1, alignItems: 'center', justifyContent: 'center', padding: spacing.xl }, error: { marginTop: spacing.xl, backgroundColor: '#FEF2F2', borderRadius: 12, padding: spacing.md }, errorText: { color: colors.error }, empty: { marginTop: spacing.xl, alignItems: 'center', backgroundColor: colors.white, borderRadius: 12, padding: spacing.xl }, emptyTitle: { color: colors.text, fontSize: 18, fontWeight: '800', marginBottom: spacing.sm }, status: { fontSize: 28, fontWeight: '900', marginTop: 7, marginBottom: spacing.md }, row: { paddingVertical: 10, borderBottomWidth: 1, borderBottomColor: colors.border }, value: { color: colors.text, fontSize: 14, fontWeight: '700', marginTop: 3 }, primary: { minHeight: 50, backgroundColor: colors.teal, borderRadius: 11, alignItems: 'center', justifyContent: 'center', marginTop: spacing.md }, primaryText: { color: colors.white, fontWeight: '800' }, disabled: { opacity: 0.5 }, action: { flexDirection: 'row', alignItems: 'center', padding: spacing.md, backgroundColor: colors.white, borderBottomWidth: 1, borderBottomColor: colors.border }, flex: { flex: 1 }, actionTitle: { color: colors.text, fontWeight: '800' }, chevron: { color: colors.teal, fontSize: 26 }, field: { marginTop: spacing.md }, label: { color: colors.text, fontWeight: '700', fontSize: 13, marginBottom: 7 }, input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 11, backgroundColor: colors.white, paddingHorizontal: 14, justifyContent: 'center', color: colors.text }, date: { color: colors.text, fontSize: 15 } });
