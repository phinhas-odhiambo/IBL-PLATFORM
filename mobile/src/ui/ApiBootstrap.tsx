import React, { useState } from 'react';
import { ActivityIndicator, KeyboardAvoidingView, Platform, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { ApiClient, ApiError } from '../services/apiClient';
import { enrollMobileStudent, loginMobileStudent } from '../services/mobileBootstrap';
import { colors, common, spacing } from './theme';

type Props = { client: ApiClient; onComplete: () => void };
type Values = { email: string; registrationNumber: string; firstName: string; lastName: string; phoneNumber: string; department: string; programme: string; yearOfStudy: string };

export function ApiBootstrap({ client, onComplete }: Props) {
  const [mode, setMode] = useState<'login' | 'enroll'>('login');
  const [values, setValues] = useState<Values>({ email: '', registrationNumber: '', firstName: '', lastName: '', phoneNumber: '', department: '', programme: '', yearOfStudy: '' });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const update = (key: keyof Values, value: string) => setValues(current => ({ ...current, [key]: value }));
  const submit = async () => {
    setError('');
    if (!values.email.trim() || !values.registrationNumber.trim()) { setError('Email and registration number are required.'); return; }
    if (mode === 'enroll' && (!values.department.trim() || !values.programme.trim() || !values.yearOfStudy.trim())) { setError('Department, programme, and year of study are required for first-time connection.'); return; }
    const yearOfStudy = Number(values.yearOfStudy);
    if (mode === 'enroll' && (!Number.isInteger(yearOfStudy) || yearOfStudy < 1)) { setError('Year of study must be a whole number greater than zero.'); return; }
    setBusy(true);
    try {
      if (mode === 'login') await loginMobileStudent(client, { email: values.email.trim(), registrationNumber: values.registrationNumber.trim() });
      else await enrollMobileStudent(client, { ...values, email: values.email.trim(), registrationNumber: values.registrationNumber.trim(), yearOfStudy });
      onComplete();
    } catch (value) { setError(value instanceof ApiError ? value.message : value instanceof Error ? value.message : 'Unable to connect to the IBL API.'); }
    finally { setBusy(false); }
  };
  const fields: Array<[keyof Values, string, 'default' | 'email-address' | 'phone-pad']> = mode === 'login'
    ? [['email', 'Student email', 'email-address'], ['registrationNumber', 'Registration number', 'default']]
    : [['email', 'Student email', 'email-address'], ['registrationNumber', 'Registration number', 'default'], ['firstName', 'First name', 'default'], ['lastName', 'Last name', 'default'], ['phoneNumber', 'Phone number', 'phone-pad'], ['department', 'Department', 'default'], ['programme', 'Programme', 'default'], ['yearOfStudy', 'Year of study', 'default']];
  return <SafeAreaView style={styles.screen}><KeyboardAvoidingView style={styles.keyboard} behavior={Platform.OS === 'ios' ? 'padding' : 'height'}><ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled"><Text style={common.title}>{mode === 'login' ? 'Student sign in' : 'Connect this device'}</Text><Text style={common.muted}>{mode === 'login' ? 'Sign in with your existing student account to open the IBL mobile app.' : 'Enter the student details for a first-time device connection. Django will link this device to the existing student identity.'}</Text>{error && <Text style={styles.error}>{error}</Text>}{fields.map(([key, label, keyboardType]) => <View key={key} style={styles.field}><Text style={styles.label}>{label}</Text><TextInput value={values[key]} onChangeText={value => update(key, value)} style={styles.input} placeholder={label} placeholderTextColor="#9CA3AF" keyboardType={keyboardType} autoCapitalize={keyboardType === 'email-address' ? 'none' : 'sentences'} /></View>)}<Pressable onPress={submit} disabled={busy} style={[styles.button, busy && styles.disabled]}>{busy ? <ActivityIndicator color={colors.white} /> : <Text style={styles.buttonText}>{mode === 'login' ? 'Sign in to IBL Platform' : 'Connect to IBL Platform'}</Text>}</Pressable><Pressable onPress={() => { setError(''); setMode(mode === 'login' ? 'enroll' : 'login'); }} disabled={busy} style={styles.secondary}><Text style={styles.secondaryText}>{mode === 'login' ? 'First time on this device? Connect it' : 'Already have a student account? Sign in'}</Text></Pressable></ScrollView></KeyboardAvoidingView></SafeAreaView>;
}

const styles = StyleSheet.create({ screen: { flex: 1, backgroundColor: colors.bg }, keyboard: { flex: 1 }, content: { padding: spacing.lg, paddingTop: spacing.xl, paddingBottom: spacing.xl }, field: { marginTop: spacing.md }, label: { color: colors.text, fontWeight: '700', marginBottom: 6 }, input: { minHeight: 50, backgroundColor: colors.white, borderColor: colors.border, borderWidth: 1, borderRadius: 10, paddingHorizontal: 14, color: colors.text }, button: { minHeight: 52, backgroundColor: colors.teal, borderRadius: 10, alignItems: 'center', justifyContent: 'center', marginTop: spacing.lg }, buttonText: { color: colors.white, fontWeight: '800' }, secondary: { alignItems: 'center', padding: spacing.md }, secondaryText: { color: colors.teal, fontWeight: '700', textAlign: 'center' }, disabled: { opacity: 0.6 }, error: { color: colors.error, backgroundColor: '#FEF2F2', padding: spacing.sm, borderRadius: 9, marginTop: spacing.md } });
