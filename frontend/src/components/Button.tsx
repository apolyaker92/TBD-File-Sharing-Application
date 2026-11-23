import type { ButtonHTMLAttributes } from 'react'
import plusIcon from '../assets/icons/plus.svg'

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
    variant?: 'primary' | 'secondary' | 'link'
    size?: 'regular' | 'small'
    icon?: boolean
}

export default function Button({ variant = 'primary', size = 'regular', icon = false, children, ...props }: ButtonProps) {
    const sizeClass = variant === 'link' ? '' : size
    return (
        <button type="button" className={`btn ${variant} ${sizeClass}`} {...props}>
            {icon && <img className="icon" src={plusIcon} width="16" height="16" alt="" />}
            {children}
        </button>
    )
}
