import { useCallback, useEffect, useState } from 'react'
import {
    call,
    onBackendEvent,
    type BackendEvent,
    type BlockedDevice,
    type Connection,
    type ConnectionRequest,
    type Device,
    type Settings,
    type TransferItem,
    type TransferRequest,
} from '@/api'
import { toast } from '@/components/ui/toast'

// Loads the device, connections, settings and transfers from Python, and keeps them in sync with backend events.
export function useBackend() {
    const [available, setAvailable] = useState(true)
    const [device, setDevice] = useState<Device | null>(null)
    const [connections, setConnections] = useState<Connection[]>([])
    const [requests, setRequests] = useState<ConnectionRequest[]>([])
    const [blocked, setBlocked] = useState<BlockedDevice[]>([])
    const [settings, setSettings] = useState<Settings | null>(null)
    const [transfers, setTransfers] = useState<TransferItem[]>([])
    const [transferRequests, setTransferRequests] = useState<TransferRequest[]>([])

    const refresh = useCallback(() => {
        const unavailable = () => setAvailable(false)
        call('get_device').then(setDevice, unavailable)
        call('list_connections').then(setConnections, unavailable)
        call('list_requests').then(setRequests, unavailable)
        call('list_blocked').then(setBlocked, unavailable)
        call('list_transfer_requests').then(setTransferRequests, unavailable)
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

    return {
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
    }
}

// Newest first, replacing the old copy of a transfer when it updates.
function upsert(transfers: TransferItem[], updated: TransferItem) {
    const index = transfers.findIndex((t) => t.transfer_id === updated.transfer_id)
    if (index === -1) return [updated, ...transfers]
    return transfers.map((t, i) => (i === index ? updated : t))
}

function notify(event: BackendEvent) {
    if (event.name === 'connection_request') {
        toast.add({
            title: `${event.request.name} wants to connect`,
            description: 'Accept or block it on the Connections page.',
        })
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
