import { useState } from 'react'
import Header from './components/Header/Header'
import TabBar from './components/TabBar/TabBar'
import TrakePanel from './components/TrakePanel/TrakePanel'
import DresProvider from './context/dresProvider'
import TaskModeProvider from './context/taskModeProvider'
import TrakeProvider from './context/trakeProvider'
import type { AppTab } from './types/tab'
import SearchView from './views/SearchView/SearchView'
import CatalogView from './views/CatalogView/CatalogView'

function App() {
  const [activeTab, setActiveTab] = useState<AppTab>('search')

  return (
    <DresProvider>
      <TaskModeProvider>
        <TrakeProvider>
          <Header title="AIC 2026 Video Retrieval - TK22" />
          <TabBar activeTab={activeTab} onTabChange={setActiveTab} />

          <main hidden={activeTab !== 'search'}>
            <SearchView />
          </main>

          <main hidden={activeTab !== 'catalog'}>
            <CatalogView />
          </main>

          <TrakePanel />
        </TrakeProvider>
      </TaskModeProvider>
    </DresProvider>
  )
}

export default App