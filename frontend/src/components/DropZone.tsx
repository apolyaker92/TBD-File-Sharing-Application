import { useState } from 'react'
import markDark from '@/assets/punchdrop-mark-for-dark-bg.svg'
import markLight from '@/assets/punchdrop-mark-for-light-bg.svg'
import { cn } from '@/lib/utils'

interface DropZoneProps {
    onBrowse: () => void
}

// Only shows the drop highlight. Python picks up the dropped files (see watch_drops in __main__.py).
export default function DropZone({ onBrowse }: DropZoneProps) {
    const [over, setOver] = useState(false)

    return (
        <button
            type="button"
            onClick={onBrowse}
            onDragOver={(e) => {
                e.preventDefault()
                e.dataTransfer.dropEffect = 'copy'
                setOver(true)
            }}
            onDragLeave={() => setOver(false)}
            onDrop={(e) => {
                e.preventDefault()
                setOver(false)
            }}
            className={cn(
                'flex h-75 w-full flex-col items-center justify-center gap-2 rounded-xl border-[1.5px] border-dashed bg-card text-center transition-colors outline-none hover:border-muted-foreground/40 focus-visible:border-ring focus-visible:ring-3 focus-visible:ring-ring/50',
                over && 'border-brand bg-brand/5 hover:border-brand',
            )}
        >
            <img src={markLight} alt="" className="pointer-events-none mb-6 size-20 dark:hidden" />
            <img src={markDark} alt="" className="pointer-events-none mb-6 hidden size-20 dark:block" />
            <span className="pointer-events-none font-heading text-lg font-semibold">Drop files to send</span>
            <span className="pointer-events-none text-sm text-muted-foreground">
                or browse your device. They go straight to the other side.
            </span>
        </button>
    )
}
