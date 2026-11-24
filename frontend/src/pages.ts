import { ArrowLeftRightIcon, MonitorIcon, SlidersHorizontalIcon, type LucideIcon } from 'lucide-react'

export type Page = 'connections' | 'transfers' | 'settings'

export const pages: { id: Page; label: string; icon: LucideIcon }[] = [
    { id: 'connections', label: 'Connections', icon: MonitorIcon },
    { id: 'transfers', label: 'Transfers', icon: ArrowLeftRightIcon },
    { id: 'settings', label: 'Settings', icon: SlidersHorizontalIcon },
]
