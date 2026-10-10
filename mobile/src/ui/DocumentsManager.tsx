import React, { useEffect, useMemo, useState } from 'react';
import * as DocumentPicker from 'expo-document-picker';
import * as FileSystem from 'expo-file-system/legacy';
import * as Sharing from 'expo-sharing';
import { ActivityIndicator, Alert, Image, Linking, Modal, Pressable, ScrollView, StyleSheet, Text, View } from 'react-native';
import { DemoDocument, PlacementDocumentType } from '../domain/types';
import { RepositoryState } from '../services/iblRepository';
import { formatDateTime } from '../services/demoMetrics';
import { BrandHeader } from './BrandHeader';
import { colors, common, spacing } from './theme';
import { ApiRepository } from '../services/apiRepository';
import { DataMode } from '../services/repositorySelector';

type Save = (state: RepositoryState) => Promise<void>;
const definitions: Array<{ type: PlacementDocumentType; title: string; description: string }> = [
  { type: 'PLACEMENT_LETTER', title: 'Placement Letter', description: 'Your official attachment or placement letter.' },
  { type: 'IDENTIFICATION', title: 'Identification Document', description: 'National ID or student identification document.' },
  { type: 'INSURANCE', title: 'Insurance Document', description: 'Insurance or medical cover documentation.' },
  { type: 'OTHER', title: 'Other Supporting Document', description: 'A supporting letter or document not listed above.' },
];
const documentDirectory = () => {
  if (!FileSystem.documentDirectory) throw new Error('Secure local document storage is unavailable.');
  return `${FileSystem.documentDirectory}ibl-documents/`;
};
const safeFilename = (name: string, type: PlacementDocumentType) => {
  const cleaned = name.replace(/[^a-zA-Z0-9._-]/g, '_');
  return `${type.toLowerCase()}-${Date.now()}-${cleaned || 'document'}`;
};
const isImage = (document: DemoDocument) => Boolean(document.mimeType?.startsWith('image/') || /\.(jpe?g|png|gif|webp|bmp)$/i.test(document.filename || ''));

export function DocumentsManager({ state, save, back, dataMode = 'LOCAL', apiRepository }: { state: RepositoryState; save: Save; back: () => void; dataMode?: DataMode; apiRepository?: ApiRepository }) {
  const [busy, setBusy] = useState<PlacementDocumentType | null>(null);
  const [preview, setPreview] = useState<DemoDocument | null>(null);
  const [remoteDocuments, setRemoteDocuments] = useState<DemoDocument[]>(state.documents);
  const [loading, setLoading] = useState(dataMode === 'API');
  const [error, setError] = useState('');
  const [refreshKey, setRefreshKey] = useState(0);
  useEffect(() => {
    if (dataMode !== 'API' || !apiRepository) return;
    setLoading(true); setError('');
    apiRepository.listDocuments().then(setRemoteDocuments).catch(errorValue => setError(errorValue instanceof Error ? errorValue.message : 'Unable to load documents.')).finally(() => setLoading(false));
  }, [apiRepository, dataMode, refreshKey]);
  const docs = useMemo(() => definitions.map(definition => state.documents.find(item => item.type === definition.type) || { id: `document-${definition.type}`, ...definition, status: 'NOT_UPLOADED' as const }), [state.documents]);
  const visibleDocs = dataMode === 'API'
    ? definitions.map(definition => remoteDocuments.find(item => item.type === definition.type) || { id: `remote-document-${definition.type}`, ...definition, status: 'NOT_UPLOADED' as const })
    : docs;
  const uploaded = visibleDocs.filter(item => item.status && item.status !== 'NOT_UPLOADED').length;

  const upload = async (type: PlacementDocumentType) => {
    setBusy(type);
    try {
      const result = await DocumentPicker.getDocumentAsync({ type: ['application/pdf', 'image/jpeg', 'image/png'], copyToCacheDirectory: true, multiple: false });
      if (result.canceled) return;
      const asset = result.assets[0];
      if (!asset?.uri) throw new Error('The selected file could not be read.');
      if (dataMode === 'API' && apiRepository) {
        await apiRepository.uploadDocument({ documentType: type, title: definitions.find(item => item.type === type)?.title, file: { uri: asset.uri, name: asset.name || 'document', type: asset.mimeType || 'application/octet-stream' } });
        setRemoteDocuments(await apiRepository.listDocuments());
        Alert.alert('Upload complete', 'The document was uploaded for review.');
        return;
      }
      const directory = documentDirectory();
      const directoryInfo = await FileSystem.getInfoAsync(directory);
      if (!directoryInfo.exists) await FileSystem.makeDirectoryAsync(directory, { intermediates: true });
      const localUri = `${directory}${safeFilename(asset.name || 'document', type)}`;
      await FileSystem.copyAsync({ from: asset.uri, to: localUri });
      const localInfo = await FileSystem.getInfoAsync(localUri);
      if (!localInfo.exists) throw new Error('The selected file could not be saved for later viewing.');
      const definition = definitions.find(item => item.type === type)!;
      const document: DemoDocument = { id: `document-${type}`, type, title: definition.title, description: definition.description, filename: asset.name, uri: localUri, mimeType: asset.mimeType, size: asset.size, uploadedAt: new Date().toISOString(), status: 'UPLOADED', available: true, relatedItem: state.placement.id };
      await save({ ...state, documents: state.documents.filter(item => item.type !== type).concat(document) });
    } catch (error) {
      Alert.alert('Upload failed', error instanceof Error ? error.message : 'The document could not be selected.');
    } finally {
      setBusy(null);
    }
  };

  const remoteAction = async (document: DemoDocument, action: 'replace' | 'delete') => {
    if (!apiRepository || !document.id) return;
    setBusy(document.type || 'OTHER'); setError('');
    try {
      if (action === 'delete') {
        const confirmed = await new Promise<boolean>(resolve => Alert.alert('Delete document?', 'This removes the uploaded document from your server records.', [{ text: 'Cancel', style: 'cancel', onPress: () => resolve(false) }, { text: 'Delete', style: 'destructive', onPress: () => resolve(true) }]));
        if (!confirmed) return;
        await apiRepository.deleteDocument(document.id);
        setRemoteDocuments(previous => previous.filter(item => item.id !== document.id));
        Alert.alert('Document deleted', 'The document was removed from your server records.');
      } else {
        const result = await DocumentPicker.getDocumentAsync({ type: ['application/pdf', 'image/jpeg', 'image/png'], copyToCacheDirectory: true, multiple: false });
        if (result.canceled || !result.assets[0]?.uri) return;
        const asset = result.assets[0];
        const replacement = await apiRepository.replaceDocument(document.id, { uri: asset.uri, name: asset.name || 'document', type: asset.mimeType || 'application/octet-stream' });
        const refreshed = await apiRepository.listDocuments();
        setRemoteDocuments(refreshed.length ? refreshed : [replacement]);
        Alert.alert('Replacement uploaded', 'The replacement document was uploaded for review.');
      }
    } catch (errorValue) {
      setError(errorValue instanceof Error ? errorValue.message : `Unable to ${action} document.`);
    } finally { setBusy(null); }
  };

  const view = async (document: DemoDocument) => {
    if (dataMode === 'API' && apiRepository && !document.uri) {
      try {
        const directory = documentDirectory();
        const directoryInfo = await FileSystem.getInfoAsync(directory);
        if (!directoryInfo.exists) await FileSystem.makeDirectoryAsync(directory, { intermediates: true });
        const destination = `${directory}${safeFilename(document.filename || document.title, document.type || 'OTHER')}`;
        await apiRepository.downloadDocument(document.id, destination);
        const cached = { ...document, uri: destination, syncState: 'REMOTE_CACHED' as const };
        setRemoteDocuments(previous => previous.map(item => item.id === document.id ? cached : item));
        return view(cached);
      } catch (errorValue) { setError(errorValue instanceof Error ? errorValue.message : 'Unable to download document.'); return; }
    }
    if (!document.uri) return Alert.alert('Document unavailable', 'This document does not have a saved local file. Please replace it.');
    try {
      const info = await FileSystem.getInfoAsync(document.uri);
      if (!info.exists) return Alert.alert('Document unavailable', 'The saved local file is no longer available. Please replace the document.');
      if (isImage(document)) return setPreview(document);
      if (await Sharing.isAvailableAsync()) {
        await Sharing.shareAsync(document.uri, { dialogTitle: `Open ${document.filename || document.title}`, mimeType: document.mimeType || 'application/pdf' });
        return;
      }
      if (await Linking.canOpenURL(document.uri)) {
        await Linking.openURL(document.uri);
        return;
      }
      Alert.alert('Document viewer unavailable', 'This file is saved on the device, but no compatible document application is available to open it.');
    } catch {
      Alert.alert('Document viewer unavailable', isImage(document) ? 'This image could not be previewed. Please replace the document.' : 'This document is saved locally, but no compatible document application could open its format.');
    }
  };

  return <>
    <ScrollView contentContainerStyle={common.content}>
      <BrandHeader title="My documents" back={back} />
      <Text style={common.muted}>{dataMode === 'API' ? 'Placement documents are securely connected to the institutional service.' : 'Placement documents are stored locally on this device.'}</Text>
      {loading && <ActivityIndicator color={colors.teal} />}
      {error && <View style={styles.error}><Text style={styles.errorText}>{error}</Text><Pressable onPress={() => setRefreshKey(value => value + 1)}><Text style={styles.retry}>Retry</Text></Pressable></View>}
      <View style={styles.progress}><Text style={styles.progressText}>{uploaded} of {definitions.length} documents uploaded</Text><View style={styles.track}><View style={[styles.fill, { width: `${uploaded / definitions.length * 100}%` }]} /></View></View>
      {visibleDocs.map(document => <DocumentCard key={document.id} document={document} busy={busy === document.type} apiMode={dataMode === 'API'} onUpload={() => upload(document.type!)} onView={() => view(document)} onReplace={() => remoteAction(document, 'replace')} onDelete={() => remoteAction(document, 'delete')} />)}
    </ScrollView>
    <Modal visible={Boolean(preview)} animationType="slide" onRequestClose={() => setPreview(null)}>
      <View style={styles.previewPage}><Text style={styles.previewTitle}>{preview?.filename || preview?.title}</Text>{preview?.uri ? <Image source={{ uri: preview.uri }} style={styles.previewImage} resizeMode="contain" /> : null}<Pressable style={styles.closeButton} onPress={() => setPreview(null)}><Text style={styles.closeText}>Close</Text></Pressable></View>
    </Modal>
  </>;
}

function DocumentCard({ document, busy, apiMode, onUpload, onView, onReplace, onDelete }: { document: DemoDocument; busy: boolean; apiMode: boolean; onUpload: () => void; onView: () => void; onReplace: () => void; onDelete: () => void }) {
  const uploaded = document.status !== 'NOT_UPLOADED';
  return <View style={styles.card}><View style={styles.row}><View style={styles.flex}><Text style={styles.title}>{document.title}</Text><Text style={common.muted}>{document.description || document.filename || 'Placement document'}</Text></View><Text style={[styles.status, { color: uploaded ? colors.success : colors.muted }]}>{document.status || 'NOT_UPLOADED'}</Text></View>{uploaded && <><Text style={styles.file}>{document.filename || 'Selected document'}</Text><Text style={common.muted}>Uploaded {formatDateTime(document.uploadedAt)}</Text>{document.reviewNotes && <Text style={styles.review}>Review: {document.reviewNotes}</Text>}<Pressable style={styles.viewButton} onPress={onView}><Text style={styles.viewText}>{document.uri ? 'View' : 'Download / view'}</Text></Pressable>{apiMode && <><Pressable style={styles.viewButton} onPress={onReplace}><Text style={styles.viewText}>Replace document</Text></Pressable><Pressable style={styles.viewButton} onPress={onDelete}><Text style={styles.deleteText}>Delete document</Text></Pressable></>}</>}<Pressable style={[styles.button, uploaded && styles.replace]} onPress={onUpload} disabled={busy}>{busy ? <ActivityIndicator color={uploaded ? colors.teal : colors.white} /> : <Text style={[styles.buttonText, uploaded && styles.replaceText]}>{uploaded ? 'Replace document' : 'Upload document'}</Text>}</Pressable></View>;
}

const styles = StyleSheet.create({
  progress: { backgroundColor: colors.tealPale, borderRadius: 12, padding: spacing.md, marginTop: spacing.lg, marginBottom: spacing.sm },
  progressText: { color: colors.deepestTeal, fontWeight: '800' }, track: { height: 7, borderRadius: 5, backgroundColor: colors.white, overflow: 'hidden', marginTop: 9 }, fill: { height: 7, backgroundColor: colors.teal },
  card: { backgroundColor: colors.white, borderWidth: 1, borderColor: colors.border, borderRadius: 16, padding: spacing.md, marginTop: spacing.md }, row: { flexDirection: 'row', alignItems: 'flex-start', justifyContent: 'space-between' }, flex: { flex: 1 }, title: { color: colors.text, fontSize: 16, fontWeight: '800' }, status: { fontSize: 10, fontWeight: '900', marginLeft: spacing.sm }, file: { color: colors.text, fontSize: 13, fontWeight: '700', marginTop: spacing.md }, viewButton: { alignSelf: 'flex-start', paddingVertical: 8, paddingHorizontal: 3, marginTop: 5 }, viewText: { color: colors.teal, fontWeight: '900' }, button: { minHeight: 44, borderRadius: 10, backgroundColor: colors.teal, alignItems: 'center', justifyContent: 'center', marginTop: spacing.md }, buttonText: { color: colors.white, fontWeight: '800' }, replace: { backgroundColor: colors.white, borderWidth: 1, borderColor: colors.teal }, replaceText: { color: colors.teal }, previewPage: { flex: 1, backgroundColor: colors.bg, padding: spacing.lg, paddingTop: 64 }, previewTitle: { color: colors.deepestTeal, fontSize: 18, fontWeight: '800', marginBottom: spacing.md }, previewImage: { flex: 1, width: '100%' }, closeButton: { minHeight: 48, borderRadius: 10, backgroundColor: colors.teal, alignItems: 'center', justifyContent: 'center', marginTop: spacing.md }, closeText: { color: colors.white, fontWeight: '800' },
  error: { backgroundColor: '#FEF2F2', borderRadius: 10, padding: spacing.md, marginTop: spacing.md }, errorText: { color: colors.error }, retry: { color: colors.teal, fontWeight: '800', marginTop: spacing.sm }, review: { color: colors.text, backgroundColor: colors.tealPale, padding: spacing.sm, marginTop: spacing.sm }, deleteText: { color: colors.error },
});
