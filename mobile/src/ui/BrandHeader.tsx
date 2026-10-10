import React from 'react';
import { Image, Pressable, StyleSheet, Text, View } from 'react-native';
import { colors, spacing } from './theme';

export function BrandHeader({ title, back, action }: { title: string; back?: () => void; action?: React.ReactNode }) {
  return <View style={styles.header}><View style={styles.left}>{back ? <Pressable accessibilityRole="button" accessibilityLabel="Go back" hitSlop={8} onPress={back} style={styles.back}><Text style={styles.backText}>‹</Text></Pressable> : null}<Image source={require('../../assets/logo-1.png')} style={styles.logo} resizeMode="contain" /><Text numberOfLines={1} style={styles.title}>{title}</Text></View>{action ? <View style={styles.action}>{action}</View> : null}</View>;
}

const styles = StyleSheet.create({
  header: { width: '100%', minHeight: 56, paddingHorizontal: spacing.xs, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', marginBottom: spacing.md },
  left: { flex: 1, minWidth: 0, flexDirection: 'row', alignItems: 'center' },
  back: { minWidth: 40, minHeight: 40, justifyContent: 'center', alignItems: 'center', marginRight: spacing.xs },
  backText: { color: colors.deepestTeal, fontSize: 34, lineHeight: 38 },
  logo: { width: 38, height: 38, marginRight: spacing.sm },
  title: { color: colors.deepestTeal, fontSize: 20, fontWeight: '800', flexShrink: 1 },
  action: { marginLeft: spacing.sm, flexShrink: 0 },
});
