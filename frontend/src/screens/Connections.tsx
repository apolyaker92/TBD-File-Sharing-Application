import { LaptopIcon, MonitorIcon, PlusIcon, SmartphoneIcon, type LucideIcon } from 'lucide-react'
import type { Connection, DeviceKind } from '@/api'
import CopyText from '@/components/CopyText'
import PageHeader from '@/components/PageHeader'
import StatusDot from '@/components/StatusDot'
import { Button } from '@/components/ui/button'
import { Empty, EmptyDescription, EmptyHeader, EmptyMedia, EmptyTitle } from '@/components/ui/empty'
import {
    Item,
    ItemActions,
    ItemContent,
    ItemDescription,
    ItemGroup,
    ItemMedia,
    ItemTitle,
} from '@/components/ui/item'

const kindIcons: Record<DeviceKind, LucideIcon> = {
    phone: SmartphoneIcon,
    laptop: LaptopIcon,
    desktop: MonitorIcon,
}

interface ConnectionsProps {
    connections: Connection[]
    onAddConnection: () => void
}

export default function Connections({ connections, onAddConnection }: ConnectionsProps) {
    return (
        <>
            <PageHeader
                title="Connections"
                // TODO: drag a file onto a device to send it (UI-01b, then the Send file dialog in UI-05).
                description="Trusted devices. Drag a file onto one to send it."
                action={
                    <Button onClick={onAddConnection}>
                        <PlusIcon data-icon="inline-start" />
                        Add connection
                    </Button>
                }
            />
            <p className="pb-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">
                {connections.length} {connections.length === 1 ? 'device' : 'devices'}
            </p>
            {connections.length === 0 ? (
                <Empty className="flex-none border">
                    <EmptyHeader>
                        <EmptyMedia variant="icon">
                            <MonitorIcon />
                        </EmptyMedia>
                        <EmptyTitle>No trusted devices yet</EmptyTitle>
                        <EmptyDescription>Add a connection to start sharing files.</EmptyDescription>
                    </EmptyHeader>
                </Empty>
            ) : (
                <ItemGroup>
                    {connections.map((connection) => {
                        const Icon = kindIcons[connection.kind]
                        return (
                            <Item key={connection.id} variant="outline">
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
                                <ItemActions>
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
