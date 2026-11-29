import  {useState} from 'react'
import Header from './components/Header/Header'
import TabBar from './components/TabBar/TabBar'
import type { AppTab } from './types/tab'

import SearchView from './views/SearchView/SearchView'


function App() {
  const [activeTab, setActiveTab] = useState<AppTab>('search')

  return (
    <>
      <Header title="AIC 2026 Video Retrieval - TK22" />
      <TabBar activeTab={activeTab} onTabChange={setActiveTab} />

      <main hidden={activeTab !== 'search'}>
        <SearchView />
      </main>

      <main hidden={activeTab !== 'catalog'}>
        <p>Đây là màn Kho video</p>
      </main>
    </>
  )
}

export default App