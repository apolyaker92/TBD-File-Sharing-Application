import { LaptopIcon, MonitorIcon, SmartphoneIcon, CircleHelpIcon, type LucideIcon } from 'lucide-react'
import type { DeviceKind } from '@/api'

export const kindIcons: Record<DeviceKind, LucideIcon> = {
    phone: SmartphoneIcon,
    laptop: LaptopIcon,
    desktop: MonitorIcon,
    unknown: CircleHelpIcon,
}
