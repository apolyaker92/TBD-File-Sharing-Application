import { useCallback, useEffect, useState } from 'react'
import {
    call,
    onBackendEvent,
    type BackendEvent,
    type Connection,
    type Device,
    type Settings,
    type TransferItem,
} from '@/api'
import { toast } from '@/components/ui/toast'

// Loads the device, connections, settings and transfers from Python, and keeps them in sync with backend events.
export function useBackend() {
    const [available, setAvailable] = useState(true)
    const [device, setDevice] = useState<Device | null>(null)
    const [connections, setConnections] = useState<Connection[]>([])
    const [settings, setSettings] = useState<Settings | null>(null)
    const [transfers, setTransfers] = useState<TransferItem[]>([])

    const refresh = useCallback(() => {
        const unavailable = () => setAvailable(false)
        call('get_device').then(setDevice, unavailable)
        call('list_connections').then(setConnections, unavailable)
    }, [])

    useEffect(() => {
        refresh()
        call('get_settings').then(setSettings, () => setAvailable(false))
        call('list_transfers').then(setTransfers, () => setAvailable(false))
    }, [refresh])

    useEffect(
        () =>
            onBackendEvent((event) => {
                notify(event)
                if (event.name === 'transfer_updated') {
                    setTransfers((current) => upsert(current, event.transfer))
                } else if (event.name !== 'files_dropped') {
                    refresh()
                }
            }),
        [refresh],
    )

    return { available, device, connections, setConnections, settings, transfers }
}

// Newest first, replacing the old copy of a transfer when it updates.
function upsert(transfers: TransferItem[], updated: TransferItem) {
    const index = transfers.findIndex((t) => t.transfer_id === updated.transfer_id)
    if (index === -1) return [updated, ...transfers]
    return transfers.map((t, i) => (i === index ? updated : t))
}

function notify(event: BackendEvent) {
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

    if (event.name === 'transfer_updated') {
        const { status, direction, file_name, peer_name, error } = event.transfer
        if (status === 'complete' && direction === 'receive') {
            toast.add({ title: `Received ${file_name}`, description: `From ${peer_name}` })
        }
        if (status === 'failed') {
            toast.add({ title: `Could not ${direction} ${file_name}`, description: error ?? undefined })
        }
    }
}
