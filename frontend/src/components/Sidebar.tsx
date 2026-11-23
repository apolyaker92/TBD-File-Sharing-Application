import { ArrowLeftRightIcon, LockIcon, MonitorIcon, SlidersHorizontalIcon, type LucideIcon } from 'lucide-react'
import type { Device, NodeStatus } from '@/api'
import CopyText from '@/components/CopyText'
import StatusDot from '@/components/StatusDot'
import ThemeToggle from '@/components/ThemeToggle'
import { Button } from '@/components/ui/button'
import {
    Sidebar,
    SidebarContent,
    SidebarFooter,
    SidebarGroup,
    SidebarGroupContent,
    SidebarHeader,
    SidebarMenu,
    SidebarMenuButton,
    SidebarMenuItem,
} from '@/components/ui/sidebar'

export type Page = 'connections' | 'transfers' | 'settings'

const pages: { id: Page; label: string; icon: LucideIcon }[] = [
    { id: 'connections', label: 'Connections', icon: MonitorIcon },
    { id: 'transfers', label: 'Transfers', icon: ArrowLeftRightIcon },
    { id: 'settings', label: 'Settings', icon: SlidersHorizontalIcon },
]

const statusText: Record<NodeStatus, string> = {
    starting: 'Starting network…',
    online: 'Online',
    error: 'Offline',
    stopped: 'Offline',
}

interface AppSidebarProps {
    page: Page
    onNavigate: (page: Page) => void
    device: Device | null
    onShare: () => void
}

export default function AppSidebar({ page, onNavigate, device, onShare }: AppSidebarProps) {
    return (
        <Sidebar collapsible="none" className="h-svh border-r">
            <SidebarHeader>
                <div className="flex items-center gap-2 p-2">
                    {/* TODO: replace with the PunchDrop logo. */}
                    <div className="flex size-8 items-center justify-center rounded-md bg-primary text-sm font-semibold text-primary-foreground">
                        P
                    </div>
                    <span className="font-heading text-base font-semibold">PunchDrop</span>
                    <div className="ml-auto">
                        <ThemeToggle />
                    </div>
                </div>
            </SidebarHeader>
            <SidebarContent>
                <SidebarGroup>
                    <SidebarGroupContent>
                        <SidebarMenu>
                            {pages.map(({ id, label, icon: Icon }) => (
                                <SidebarMenuItem key={id}>
                                    <SidebarMenuButton isActive={page === id} onClick={() => onNavigate(id)}>
                                        <Icon />
                                        <span>{label}</span>
                                    </SidebarMenuButton>
                                </SidebarMenuItem>
                            ))}
                        </SidebarMenu>
                    </SidebarGroupContent>
                </SidebarGroup>
            </SidebarContent>
            <SidebarFooter className="border-t">
                <div className="flex flex-col items-start gap-1 p-2">
                    <span className="text-sm font-medium">{device?.name ?? '…'}</span>
                    {device && (
                        <CopyText value={device.id} className="-ml-2 font-mono text-muted-foreground">
                            {device.short_id}
                        </CopyText>
                    )}
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                        <StatusDot online={device?.status === 'online'} />
                        {device ? statusText[device.status] : '…'}
                    </div>
                    <div className="flex items-center gap-2 text-xs text-muted-foreground">
                        <LockIcon className="size-3" />
                        Key in system keychain
                    </div>
                    <Button variant="link" className="h-auto px-0" onClick={onShare} disabled={!device}>
                        Share my ID
                    </Button>
                </div>
            </SidebarFooter>
        </Sidebar>
    )
}
