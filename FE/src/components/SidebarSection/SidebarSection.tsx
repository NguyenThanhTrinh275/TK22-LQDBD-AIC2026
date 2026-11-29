import type { ReactNode } from 'react'
import './SidebarSection.css'

type SidebarSectionProps = {
    title: string
    children: ReactNode
}

function SidebarSection({ title, children }: SidebarSectionProps) {
    return (
        <section className="sidebar-section">
            <h2 className="sidebar-section-title">{title}</h2>
            {children}
        </section>
    )
}

export default SidebarSection