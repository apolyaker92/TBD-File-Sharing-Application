import type { ReactNode } from 'react'

interface PageHeaderProps {
    title: string
    description: string
    action?: ReactNode
}

export default function PageHeader({ title, description, action }: PageHeaderProps) {
    return (
        <div className="flex items-start justify-between gap-4 pb-6">
            <div className="flex flex-col gap-1">
                <h1 className="font-heading text-2xl font-semibold tracking-tight">{title}</h1>
                <p className="text-sm text-muted-foreground">{description}</p>
            </div>
            {action}
        </div>
    )
}
