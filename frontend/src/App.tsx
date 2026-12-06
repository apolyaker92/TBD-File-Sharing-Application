import { useState, type CSSProperties } from 'react'
import { UnplugIcon } from 'lucide-react'
import AppSidebar from '@/components/AppSidebar'
import TransferRequestDialog from '@/components/TransferRequestDialog'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { SidebarInset, SidebarProvider } from '@/components/ui/sidebar'
import { Toaster } from '@/components/ui/toast'
import { useBackend } from '@/hooks/use-backend'
import { isMac } from '@/lib/platform'
import type { Page } from '@/pages'
import Connections from '@/screens/Connections'
import Send from '@/screens/Send'
import Settings from '@/screens/Settings'
import Transfers from '@/screens/Transfers'

export default function App() {
    const [page, setPage] = useState<Page>('send')
    const {
        available,
        device,
        connections,
        setConnections,
        requests,
        blocked,
        refresh,
        settings,
        setSettings,
        transfers,
        transferRequests,
    } = useBackend()

    if (!available) {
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
            {/* With no title bar on macOS, this strip is what moves the window. */}
            {isMac && <div className="pywebview-drag-region fixed inset-x-0 top-0 z-50 h-7" />}
            <SidebarProvider className="h-svh" style={{ '--sidebar-width': '16.25rem' } as CSSProperties}>
                <AppSidebar page={page} onNavigate={setPage} device={device} />
                <SidebarInset className="overflow-y-auto px-13 pt-16 pb-12">
                    {page === 'send' && (
                        <Send
                            connections={connections.filter((c) => !c.pending)}
                            onAddConnection={() => setPage('connections')}
                            onSent={() => setPage('transfers')}
                        />
                    )}
                    {page === 'connections' && (
                        <Connections
                            connections={connections}
                            requests={requests}
                            blocked={blocked}
                            onConnectionsChange={setConnections}
                            onRefresh={refresh}
                        />
                    )}
                    {page === 'transfers' && <Transfers transfers={transfers} />}
                    {page === 'settings' && settings && <Settings settings={settings} onSettingsChange={setSettings} />}
                </SidebarInset>
            </SidebarProvider>
            <TransferRequestDialog requests={transferRequests} />
        </Toaster>
    )
}
