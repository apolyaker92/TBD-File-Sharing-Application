import { useCallback, useEffect, useState } from 'react'
import { UnplugIcon } from 'lucide-react'
import { call, onBackendEvent, type Connection, type Device, type Settings as SettingsData } from '@/api'
import AppSidebar, { type Page } from '@/components/Sidebar'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { SidebarInset, SidebarProvider } from '@/components/ui/sidebar'
import { Toaster, toast } from '@/components/ui/toast'
import AddConnectionDialog from '@/screens/AddConnectionDialog'
import Connections from '@/screens/Connections'
import Settings from '@/screens/Settings'
import ShareDialog from '@/screens/ShareDialog'
import Transfers from '@/screens/Transfers'

export default function App() {
    const [page, setPage] = useState<Page>('connections')
    const [device, setDevice] = useState<Device | null>(null)
    const [connections, setConnections] = useState<Connection[]>([])
    const [settings, setSettings] = useState<SettingsData>({ auto_accept: false, save_dir: 'Downloads' })
    const [dialog, setDialog] = useState<'add' | 'share' | null>(null)
    const [noBackend, setNoBackend] = useState(false)

    const refresh = useCallback(() => {
        call('get_device').then(setDevice, () => setNoBackend(true))
        call('list_connections').then(setConnections, () => setNoBackend(true))
    }, [])

    useEffect(() => {
        refresh()
        call('get_settings').then(setSettings, () => setNoBackend(true))
    }, [refresh])

    useEffect(
        () =>
            onBackendEvent((event) => {
                refresh()
                if (event.name === 'peer_connected' && event.incoming) {
                    toast.add(
                        event.contact_name
                            ? { title: `${event.contact_name} connected` }
                            : { title: 'Unknown device connected', description: event.short_id },
                    )
                }
                if (event.name === 'peer_disconnected' && event.contact_name) {
                    toast.add({ title: `${event.contact_name} went offline` })
                }
            }),
        [refresh],
    )

    async function toggleAutoAccept() {
        setSettings(await call('set_auto_accept', !settings.auto_accept))
    }

    if (noBackend) {
        return (
            <Empty className="h-svh">
                <EmptyHeader>
                    <EmptyMedia variant="icon">
                        <UnplugIcon />
                    </EmptyMedia>
                    <EmptyTitle>PunchDrop</EmptyTitle>
                    <EmptyDescription>Open this inside the PunchDrop app.</EmptyDescription>
                </EmptyHeader>
            </Empty>
        )
    }

    return (
        <Toaster>
            <SidebarProvider className="h-svh">
                <AppSidebar page={page} onNavigate={setPage} device={device} onShare={() => setDialog('share')} />
                <SidebarInset className="overflow-y-auto px-9 py-7">
                    {page === 'connections' && (
                        <Connections connections={connections} onAddConnection={() => setDialog('add')} />
                    )}
                    {page === 'transfers' && <Transfers />}
                    {page === 'settings' && <Settings settings={settings} onToggleAutoAccept={toggleAutoAccept} />}
                </SidebarInset>
            </SidebarProvider>
            {dialog === 'add' && (
                <AddConnectionDialog
                    onCancel={() => setDialog(null)}
                    onSaved={(updated) => {
                        setConnections(updated)
                        setDialog(null)
                    }}
                />
            )}
            {dialog === 'share' && device && <ShareDialog device={device} onClose={() => setDialog(null)} />}
            {/* TODO: incoming transfer request dialog (UI-07) and transfer progress notifications (UI-08). */}
        </Toaster>
    )
}
