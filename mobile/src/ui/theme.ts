import { StyleSheet } from 'react-native';

export const colors = {
  teal: '#009B9B', darkTeal: '#007F82', deepestTeal: '#006F73',
  tealSoft: '#EAF8F7', tealPale: '#F2FBFA', white: '#FFFFFF',
  text: '#1F2937', muted: '#6B7280', border: '#E5E7EB', bg: '#F7FAFA',
  success: '#16A34A', warning: '#F59E0B', error: '#EF4444', info: '#2563EB',
  purple: '#7C3AED', green: '#15803D', inkSoft: '#374151',
};

export const spacing = { xs: 6, sm: 10, md: 14, lg: 18, xl: 24, xxl: 32 };

export const common = StyleSheet.create({
  screen: { flex: 1, backgroundColor: colors.bg },
  content: { padding: spacing.lg, paddingBottom: 112 },
  card: { backgroundColor: colors.white, borderRadius: 16, borderWidth: 1, borderColor: colors.border, padding: spacing.lg },
  shadow: { shadowColor: '#0F766E', shadowOpacity: 0.06, shadowRadius: 12, shadowOffset: { width: 0, height: 4 }, elevation: 2 },
  title: { color: colors.text, fontSize: 26, fontWeight: '800', letterSpacing: -0.4 },
  section: { color: colors.text, fontSize: 19, fontWeight: '800', letterSpacing: -0.2 },
  body: { color: colors.text, fontSize: 15, lineHeight: 22 },
  muted: { color: colors.muted, fontSize: 13, lineHeight: 19 },
  label: { color: colors.muted, fontSize: 11, fontWeight: '800', letterSpacing: 1 },
});
