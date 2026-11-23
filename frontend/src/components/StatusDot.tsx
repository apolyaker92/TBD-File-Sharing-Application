import { cn } from '@/lib/utils'

export default function StatusDot({ online }: { online: boolean }) {
    return (
        <span
            aria-hidden="true"
            className={cn('size-2 shrink-0 rounded-full', online ? 'bg-emerald-500' : 'bg-muted-foreground/40')}
        />
    )
}
