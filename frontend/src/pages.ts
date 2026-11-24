import { ArrowLeftRightIcon, ArrowUpRightIcon, MonitorIcon, SlidersHorizontalIcon, type LucideIcon } from 'lucide-react'

export type Page = 'send' | 'connections' | 'transfers' | 'settings'

export const pages: { id: Page; label: string; icon: LucideIcon }[] = [
    { id: 'send', label: 'Send', icon: ArrowUpRightIcon },
    { id: 'connections', label: 'Connections', icon: MonitorIcon },
    { id: 'transfers', label: 'Transfers', icon: ArrowLeftRightIcon },
    { id: 'settings', label: 'Settings', icon: SlidersHorizontalIcon },
]
