import './Header.css'

type HeaderProps = {
    title: string
}

function Header({ title }: HeaderProps) {
    return (
        <header className="header">
            <span className="header-logo">🎬</span>
            <h1 className="header-title">{title}</h1>
        </header>
    )
}

export default Header