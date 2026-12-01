import { MonitorIcon } from 'lucide-react'
import { call, type Connection } from '@/api'
import CopyText from '@/components/CopyText'
import PageHeader from '@/components/PageHeader'
import SectionLabel from '@/components/SectionLabel'
import StatusDot from '@/components/StatusDot'
import AddConnectionDialog from '@/components/AddConnectionDialog'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import { Item, ItemActions, ItemContent, ItemDescription, ItemGroup, ItemMedia, ItemTitle } from '@/components/ui/item'
import { Switch } from '@/components/ui/switch'
import { kindIcons } from '@/lib/devices'

interface ConnectionsProps {
    connections: Connection[]
    onConnectionsChange: (connections: Connection[]) => void
}

export default function Connections({ connections, onConnectionsChange }: ConnectionsProps) {
    async function setAutoAccept(id: string, enabled: boolean) {
        onConnectionsChange(await call('set_auto_accept', id, enabled))
    }

    return (
        <>
            <PageHeader
                title="Connections"
                // TODO: drag a file onto a device to send it (UI-01b, then the Send file dialog in UI-05).
                description="Trusted devices. Drag a file onto one to send it."
                action={<AddConnectionDialog onSaved={onConnectionsChange} />}
            />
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
                                        <StatusDot online={connection.online} />
                                        {connection.online ? 'Online' : 'Offline'} · {connection.status}
                                    </ItemDescription>
                                </ItemContent>
                                <ItemActions className="gap-6">
                                    <label className="flex items-center gap-2.5 text-sm text-muted-foreground">
                                        Auto-accept
                                        <Switch
                                            checked={connection.auto_accept}
                                            onCheckedChange={(checked) => setAutoAccept(connection.id, checked)}
                                            aria-label={`Automatically accept files from ${connection.name}`}
                                        />
                                    </label>
                                    {/* TODO: open Manage connection: rename and delete (UI-04, UI-04b). */}
                                    <Button variant="outline" size="sm">
                                        Manage
                                    </Button>
                                </ItemActions>
                            </Item>
                        )
                    })}
                </ItemGroup>
            )}
        </>
    )
}
