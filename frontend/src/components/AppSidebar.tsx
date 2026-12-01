import { LockIcon } from 'lucide-react'
import type { Device, NodeStatus } from '@/api'
import logoDark from '@/assets/punchdrop-horizontal-dark.svg'
import logoLight from '@/assets/punchdrop-horizontal-light.svg'
import CopyText from '@/components/CopyText'
import StatusDot from '@/components/StatusDot'
import ThemeToggle from '@/components/ThemeToggle'
import { isMac } from '@/lib/platform'
import { cn } from '@/lib/utils'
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
            <SidebarHeader className={cn('px-4 pb-0', isMac ? 'pt-12' : 'pt-7')}>
                <div className="flex items-center gap-2 pl-3">
                    <img src={logoLight} alt="PunchDrop" className="h-6.5 w-auto dark:hidden" />
                    <img src={logoDark} alt="PunchDrop" className="hidden h-6.5 w-auto dark:block" />
                    <div className="ml-auto">
                        <ThemeToggle />
                    </div>
                </div>
            </SidebarHeader>
            <SidebarContent>
                <SidebarGroup className="px-4 pt-9">
                    <SidebarGroupContent>
                        <SidebarMenu className="gap-1.5">
                            {pages.map(({ id, label, icon: Icon }) => (
                                <SidebarMenuItem key={id}>
                                    <SidebarMenuButton
                                        isActive={page === id}
                                        onClick={() => onNavigate(id)}
                                        className="h-9.5 gap-3 px-3.5 data-active:bg-brand/10 data-active:text-brand data-active:hover:bg-brand/15 data-active:hover:text-brand [&_svg]:size-4.5"
                                    >
                                        <Icon />
                                        <span>{label}</span>
                                    </SidebarMenuButton>
                                </SidebarMenuItem>
                            ))}
                        </SidebarMenu>
                    </SidebarGroupContent>
                </SidebarGroup>
            </SidebarContent>
            <SidebarFooter className="border-t p-4">
                <div className="flex flex-col items-start gap-1 px-3.5">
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
                    {/* TODO: a Share dialog with a QR code of the ticket, for pairing in person. */}
                    <CopyText
                        value={device?.id ?? ''}
                        disabled={!device}
                        variant="link"
                        size="default"
                        className="h-auto px-0"
                    >
                        Copy my ID
                    </CopyText>
                </div>
            </SidebarFooter>
        </Sidebar>
    )
}
