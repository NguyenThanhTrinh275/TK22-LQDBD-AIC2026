import type { AppTab } from '../../types/tab'
import './TabBar.css'

type TabBarProps = {
    activeTab: AppTab
    onTabChange: (tab: AppTab) => void
}

function TabBar({ activeTab, onTabChange }: TabBarProps) {
    return (
        <nav className="tab-bar">
            <button
                type="button"
                className={activeTab === 'search' ? 'tab-button active' : 'tab-button'}
                onClick={() => onTabChange('search')}
            >
                🔍 Tìm kiếm
            </button>

            <button
                type="button"
                className={activeTab === 'catalog' ? 'tab-button active' : 'tab-button'}
                onClick={() => onTabChange('catalog')}
            >
                📹 Kho video
            </button>
        </nav>
    )
}

export default TabBar