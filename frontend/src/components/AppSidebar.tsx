import { LockIcon } from 'lucide-react'
import type { Device, NodeStatus } from '@/api'
import CopyText from '@/components/CopyText'
import StatusDot from '@/components/StatusDot'
import ThemeToggle from '@/components/ThemeToggle'
import ShareDialog from '@/components/ShareDialog'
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
import { pages, type Page } from '@/pages'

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
}

export default function AppSidebar({ page, onNavigate, device }: AppSidebarProps) {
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
                        <SidebarMenu className="gap-2">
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
                        <CopyText
                            value={device.id}
                            className="-ml-2 font-mono text-muted-foreground hover:bg-sidebar-accent dark:hover:bg-sidebar-accent"
                        >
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
                    <ShareDialog device={device} />
                </div>
            </SidebarFooter>
        </Sidebar>
    )
}
