import React, { useState } from 'react';
import { ActivityIndicator, Alert, Image, KeyboardAvoidingView, Platform, Pressable, SafeAreaView, ScrollView, StyleSheet, Text, TextInput, View } from 'react-native';
import { ApiClient, ApiError } from '../services/apiClient';
import { loginStudentWithPassword, registerStudent } from '../services/mobileBootstrap';
import { colors, spacing } from './theme';

const loginLogo = require('../../assets/logo-1.png');

type Props = { client: ApiClient; onComplete: () => void | Promise<void> };
type Values = { fullName: string; registrationNumber: string; email: string; phoneNumber: string; department: string; programme: string; yearOfStudy: string; password: string; passwordConfirmation: string };

const initialValues: Values = { fullName: '', registrationNumber: '', email: '', phoneNumber: '', department: '', programme: '', yearOfStudy: '', password: '', passwordConfirmation: '' };

export function StudentAuth({ client, onComplete }: Props) {
  const [register, setRegister] = useState(false);
  const [values, setValues] = useState(initialValues);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const update = (key: keyof Values, value: string) => setValues(current => ({ ...current, [key]: value }));
  const submit = async () => {
    setError('');
    if (!values.email.trim() || !values.password) { setError('Email and password are required.'); return; }
    if (register && (!values.fullName.trim() || !values.registrationNumber.trim() || !values.phoneNumber.trim() || !values.department.trim() || !values.programme.trim() || !values.yearOfStudy.trim())) { setError('Complete all account fields.'); return; }
    if (register && values.password !== values.passwordConfirmation) { setError('Passwords do not match.'); return; }
    const yearOfStudy = Number(values.yearOfStudy);
    if (register && (!Number.isInteger(yearOfStudy) || yearOfStudy < 1)) { setError('Year of study must be a whole number greater than zero.'); return; }
    setBusy(true);
    try {
      if (register) {
        await registerStudent(client, { ...values, fullName: values.fullName.trim(), registrationNumber: values.registrationNumber.trim(), email: values.email.trim(), phoneNumber: values.phoneNumber.trim(), department: values.department.trim(), programme: values.programme.trim(), yearOfStudy, password: values.password, passwordConfirmation: values.passwordConfirmation });
        setValues(current => ({ ...initialValues, email: current.email.trim() }));
        setRegister(false);
        Alert.alert('Registration successful', 'Account created successfully. Please log in with your email and password.');
      } else {
        await loginStudentWithPassword(client, { email: values.email.trim(), password: values.password });
        await onComplete();
        Alert.alert('Login successful', 'Welcome to IBL Platform.');
      }
    } catch (value) {
      if (value instanceof ApiError && value.status === 401) setError('Invalid email or password.');
      else setError(value instanceof ApiError ? value.message : value instanceof Error ? value.message : 'Unable to connect to the IBL API.');
    }
    finally { setBusy(false); }
  };
  const fields: Array<[keyof Values, string, 'default' | 'email-address' | 'phone-pad']> = register
    ? [['fullName', 'Full name', 'default'], ['registrationNumber', 'Registration number', 'default'], ['email', 'Email', 'email-address'], ['phoneNumber', 'Phone number', 'phone-pad'], ['department', 'Department', 'default'], ['programme', 'Programme / course', 'default'], ['yearOfStudy', 'Year of study', 'default'], ['password', 'Password', 'default'], ['passwordConfirmation', 'Confirm password', 'default']]
    : [['email', 'Email', 'email-address'], ['password', 'Password', 'default']];
  return <SafeAreaView style={styles.screen}><KeyboardAvoidingView style={styles.keyboard} behavior={Platform.OS === 'ios' ? 'padding' : 'height'}><ScrollView contentContainerStyle={styles.content} keyboardShouldPersistTaps="handled"><View style={styles.brand}><View style={styles.logo}><Text style={styles.logoText}>IBL</Text></View><View><Text style={styles.brandName}>IBL Platform</Text><Text style={styles.brandCaption}>Industrial Based Learning</Text></View></View><Image source={loginLogo} style={styles.loginLogo} resizeMode="contain" accessibilityLabel="IBL Platform logo" /><Text style={styles.title}>{register ? 'Create your account' : 'Welcome to IBL Platform'}</Text><Text style={styles.subtitle}>{register ? 'Set up your student account to get started.' : 'Sign in to manage your industrial learning experience.'}</Text>{error && <Text style={styles.error}>{error}</Text>}{fields.map(([key, label, keyboardType]) => <View key={key} style={styles.field}><Text style={styles.label}>{label}</Text><TextInput value={values[key]} onChangeText={value => update(key, value)} style={styles.input} placeholder={label} placeholderTextColor="#9CA3AF" keyboardType={keyboardType} secureTextEntry={key === 'password' || key === 'passwordConfirmation'} autoCapitalize={key === 'email' ? 'none' : 'sentences'} /></View>)}<Pressable onPress={submit} disabled={busy} style={[styles.button, busy && styles.disabled]}>{busy ? <ActivityIndicator color={colors.white} /> : <Text style={styles.buttonText}>{register ? 'Create account' : 'Login'}</Text>}</Pressable><Pressable onPress={() => { setError(''); setRegister(value => !value); }} disabled={busy} style={styles.secondary}><Text style={styles.secondaryText}>{register ? 'Already have an account? Login' : 'Create Account'}</Text></Pressable></ScrollView></KeyboardAvoidingView></SafeAreaView>;
}

const styles = StyleSheet.create({ screen: { flex: 1, backgroundColor: colors.white }, keyboard: { flex: 1 }, content: { flexGrow: 1, padding: spacing.xl, paddingTop: 54, justifyContent: 'center' }, brand: { flexDirection: 'row', alignItems: 'center', gap: spacing.sm }, logo: { width: 44, height: 44, borderRadius: 14, backgroundColor: colors.teal, alignItems: 'center', justifyContent: 'center' }, logoText: { color: colors.white, fontWeight: '900', fontSize: 14 }, brandName: { color: colors.text, fontSize: 20, fontWeight: '800' }, brandCaption: { color: colors.muted, fontSize: 11 }, loginLogo: { width: 180, height: 90, alignSelf: 'center', marginTop: spacing.xl, marginBottom: spacing.sm }, title: { color: colors.text, fontSize: 28, fontWeight: '800', marginTop: spacing.md }, subtitle: { color: colors.muted, fontSize: 15, lineHeight: 22, marginTop: 8 }, field: { marginTop: 15 }, label: { color: colors.text, fontSize: 13, fontWeight: '700', marginBottom: 7 }, input: { minHeight: 48, borderWidth: 1, borderColor: colors.border, borderRadius: 11, paddingHorizontal: 14, color: colors.text, fontSize: 15, backgroundColor: colors.white }, button: { minHeight: 52, borderRadius: 11, backgroundColor: colors.teal, alignItems: 'center', justifyContent: 'center', marginTop: 22 }, buttonText: { color: colors.white, fontWeight: '800', fontSize: 15 }, secondary: { alignItems: 'center', padding: spacing.md }, secondaryText: { color: colors.teal, fontWeight: '800', fontSize: 14 }, disabled: { opacity: 0.5 }, error: { color: colors.error, backgroundColor: '#FEF2F2', padding: spacing.sm, borderRadius: 9, marginTop: spacing.md } });
