import './Header.css'
import TaskModeSelect from '../TaskModeSelect/TaskModeSelect'
import DresButton from '../DresLogin/DresLoginButton'

type HeaderProps = {
    title: string
}

function Header({ title }: HeaderProps) {
    return (
        <header className="header">
            <span className="header-logo">🎬</span>
            <h1 className="header-title">{title}</h1>
            <TaskModeSelect />
            <DresButton />
        </header>
    )
}

export default Header