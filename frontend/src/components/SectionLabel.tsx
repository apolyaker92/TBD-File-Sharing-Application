import type { ReactNode } from 'react'

export default function SectionLabel({ children }: { children: ReactNode }) {
    return <p className="pb-2 text-xs font-medium tracking-wide text-muted-foreground uppercase">{children}</p>
}
