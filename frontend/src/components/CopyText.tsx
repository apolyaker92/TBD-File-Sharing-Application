import { useState, type ComponentProps, type ReactNode } from 'react'
import { call } from '@/api'
import { Button } from '@/components/ui/button'

type CopyTextProps = Omit<ComponentProps<typeof Button>, 'onClick' | 'children'> & {
    value: string
    children: ReactNode
}

export default function CopyText({ value, children, variant = 'ghost', size = 'xs', ...props }: CopyTextProps) {
    const [copied, setCopied] = useState(false)

    async function copy() {
        if (await call('copy_text', value)) {
            setCopied(true)
            setTimeout(() => setCopied(false), 1200)
        }
    }

    return (
        <Button variant={variant} size={size} title={`${value}\nClick to copy`} {...props} onClick={copy}>
            {copied ? 'Copied' : children}
        </Button>
    )
}
