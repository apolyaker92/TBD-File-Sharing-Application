import { useState } from 'react'
import { MoonIcon, SunIcon } from 'lucide-react'
import { Button } from '@/components/ui/button'
import { getTheme, saveTheme } from '@/lib/theme'

export default function ThemeToggle() {
    const [theme, setTheme] = useState(getTheme)
    const next = theme === 'dark' ? 'light' : 'dark'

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
