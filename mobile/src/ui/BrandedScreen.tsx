import React from 'react';
import { View } from 'react-native';
import { BrandHeader } from './BrandHeader';

export function BrandedScreen({ title, children }: { title: string; children: React.ReactNode }) { return <View style={{ flex: 1 }}><BrandHeader title={title} /><View style={{ flex: 1 }}>{children}</View></View>; }
