import { BanIcon, MonitorIcon } from 'lucide-react'
import { call, type BlockedDevice, type Connection, type ConnectionRequest } from '@/api'
import CopyText from '@/components/CopyText'
import PageHeader from '@/components/PageHeader'
import SectionLabel from '@/components/SectionLabel'
import StatusDot from '@/components/StatusDot'
import AddConnectionDialog from '@/components/AddConnectionDialog'
import RemoveConnectionDialog from '@/components/RemoveConnectionDialog'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemMedia, ItemTitle } from '@/components/ui/item'
import { Switch } from '@/components/ui/switch'
import { kindIcons } from '@/lib/devices'

interface ConnectionsProps {
    connections: Connection[]
    requests: ConnectionRequest[]
    blocked: BlockedDevice[]
    onConnectionsChange: (connections: Connection[]) => void
    // Reloads everything from the backend.
    onRefresh: () => void
}

export default function Connections({
    connections,
    requests,
    blocked,
    onConnectionsChange,
    onRefresh,
}: ConnectionsProps) {
    async function setAutoAccept(id: string, enabled: boolean) {
        onConnectionsChange(await call('set_auto_accept', id, enabled))
    }

    async function run(action: Promise<unknown>) {
        await action
        onRefresh()
    }

    return (
        <>
            <PageHeader
                title="Connections"
                // TODO: drag a file onto a device to send it (UI-01b, then the Send file dialog in UI-05).
                description="Trusted devices. Drag a file onto one to send it."
                action={<AddConnectionDialog onSaved={onConnectionsChange} />}
            />

            {requests.length > 0 && (
                <div className="mb-10">
                    <SectionLabel>
                        {requests.length} {requests.length === 1 ? 'request' : 'requests'}
                    </SectionLabel>
                    <ItemGroup className="gap-6">
                        {requests.map((request) => {
                            const Icon = kindIcons[request.kind]
                            return (
                                <Item key={request.id} variant="outline" className="rounded-xl p-6">
                                    <ItemMedia variant="icon">
                                        <Icon />
                                    </ItemMedia>
                                    <ItemContent className="min-w-0">
                                        <ItemTitle>Says it's “{request.name}”</ItemTitle>
                                        <ItemDescription>
                                            Wants to connect. Anyone can pick this name, so check the ID matches the
                                            device you expect:
                                        </ItemDescription>
                                        <ItemDescription className="font-mono break-all select-all">
                                            {request.id}
                                        </ItemDescription>
                                    </ItemContent>
                                    <ItemActions className="gap-3">
                                        <Button variant="outline" onClick={() => run(call('block_device', request.id))}>
                                            Block
                                        </Button>
                                        <Button onClick={() => run(call('accept_request', request.id))}>Accept</Button>
                                    </ItemActions>
                                </Item>
                            )
                        })}
                    </ItemGroup>
                </div>
            )}

            <SectionLabel>
                {connections.length} {connections.length === 1 ? 'device' : 'devices'}
            </SectionLabel>
            {connections.length === 0 ? (
                <Empty className="flex-none rounded-xl border">
                    <EmptyHeader>
                        <EmptyMedia variant="icon">
                            <MonitorIcon />
                        </EmptyMedia>
                        <EmptyTitle>No trusted devices yet</EmptyTitle>
                        <EmptyDescription>Add a connection to start sharing files.</EmptyDescription>
                    </EmptyHeader>
                </Empty>
            ) : (
                <ItemGroup className="gap-6">
                    {connections.map((connection) => {
                        const Icon = kindIcons[connection.kind]
                        return (
                            <Item key={connection.id} variant="outline" className="rounded-xl p-6">
                                <ItemMedia variant="icon">
                                    <Icon />
                                </ItemMedia>
                                <ItemContent>
                                    <ItemTitle>
                                        {connection.name}
                                        <CopyText value={connection.id} className="font-mono text-muted-foreground">
                                            {connection.short_id}
                                        </CopyText>
                                    </ItemTitle>
                                    <ItemDescription className="flex items-center gap-2">
                                        {connection.pending ? (
                                            connection.status
                                        ) : (
                                            <>
                                                <StatusDot online={connection.online} />
                                                {connection.online ? 'Online' : 'Offline'} · {connection.status}
                                            </>
                                        )}
                                    </ItemDescription>
                                </ItemContent>
                                <ItemActions className="gap-6">
                                    {connection.pending ? (
                                        <Button
                                            variant="outline"
                                            size="sm"
                                            onClick={() => run(call('remove_connection', connection.id))}
                                        >
                                            Cancel request
                                        </Button>
                                    ) : (
                                        <>
                                            <label className="flex items-center gap-2.5 text-sm text-muted-foreground">
                                                Auto-accept
                                                <Switch
                                                    checked={connection.auto_accept}
                                                    onCheckedChange={(checked) => setAutoAccept(connection.id, checked)}
                                                    aria-label={`Automatically accept files from ${connection.name}`}
                                                />
                                            </label>
                                            {/* TODO: rename from a Manage screen (UI-04). */}
                                            <RemoveConnectionDialog
                                                connection={connection}
                                                onRemoved={onConnectionsChange}
                                            />
                                        </>
                                    )}
                                </ItemActions>
                            </Item>
                        )
                    })}
                </ItemGroup>
            )}

            {blocked.length > 0 && (
                <div className="mt-10">
                    <SectionLabel>{blocked.length} blocked</SectionLabel>
                    <ItemGroup className="gap-6">
                        {blocked.map((device) => (
                            <Item key={device.id} variant="outline" className="rounded-xl p-6">
                                <ItemMedia variant="icon">
                                    <BanIcon />
                                </ItemMedia>
                                <ItemContent className="min-w-0">
                                    <ItemTitle>{device.name ?? 'Unknown device'}</ItemTitle>
                                    <ItemDescription className="font-mono break-all select-all">
                                        {device.id}
                                    </ItemDescription>
                                </ItemContent>
                                <ItemActions className="gap-3">
                                    <CopyText value={device.id} variant="ghost" size="sm">
                                        Copy ID
                                    </CopyText>
                                    <Button
                                        variant="outline"
                                        size="sm"
                                        onClick={() => run(call('unblock_device', device.id))}
                                    >
                                        Unblock
                                    </Button>
                                </ItemActions>
                            </Item>
                        ))}
                    </ItemGroup>
                </div>
            )}
        </>
    )
}
