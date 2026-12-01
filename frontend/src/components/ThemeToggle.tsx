import { useEffect, useState } from 'react'
import { MoonIcon, SunIcon } from 'lucide-react'
import { call } from '@/api'
import { Button } from '@/components/ui/button'
import { toast } from '@/components/ui/toast'
import { getTheme, saveTheme } from '@/lib/theme'
import { isWindows } from '@/lib/platform'

export default function ThemeToggle() {
    const [theme, setTheme] = useState(getTheme)
    const next = theme === 'dark' ? 'light' : 'dark'

    useEffect(() => {
        if (!isWindows) return

        void call('set_titlebar_theme', theme === 'dark').catch((error: unknown) => {
            toast.add({
                title: 'Unable to update the window title bar',
                description: error instanceof Error ? error.message : 'An unexpected error occurred.',
            })
        })
    }, [theme])

    function toggle() {
        saveTheme(next)
        setTheme(next)
    }

    return (
        <Button
            variant="ghost"
            size="icon-sm"
            className="hover:bg-sidebar-accent dark:hover:bg-sidebar-accent"
            onClick={toggle}
            aria-label={`Switch to ${next} mode`}
            title={`Switch to ${next} mode`}
        >
            {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
        </Button>
    )
}
