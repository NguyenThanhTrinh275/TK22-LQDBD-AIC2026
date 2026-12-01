import { useEffect, useState } from 'react'
import type { SubmitEvent } from 'react'
import { errorText } from '../../api/client'
import { getModelsApi, searchApi } from '../../api/search'
import type { SearchResponse } from '../../api/search'
import ActionList from '../../components/ActionList/ActionList'
import ResultGrid from '../../components/ResultGrid/ResultGrid'
import SequenceList from '../../components/ResultGrid/SequenceList'
import SearchOptions from '../../components/SearchOptions/SearchOptions'
import type { ActionQuery } from '../../types/action'
import { DEFAULT_SEARCH_OPTIONS } from '../../types/search'
import type { SearchOptions as Options } from '../../types/search'
import { createActionQuery } from '../../utils/createActionQuery'
import './SearchView.css'

function hasContent(action: ActionQuery) {
    return (
        action.description.trim() !== '' ||
        action.ocr.trim() !== '' ||
        action.speech.trim() !== '' ||
        action.objects.length > 0
    )
}

function SearchView() {
    const [actions, setActions] = useState<ActionQuery[]>(() => [createActionQuery()])
    const [options, setOptions] = useState<Options>(DEFAULT_SEARCH_OPTIONS)
    const [models, setModels] = useState<string[]>([])
    const [error, setError] = useState('')
    const [isSearching, setIsSearching] = useState(false)
    const [response, setResponse] = useState<SearchResponse | null>(null)
    const [elapsed, setElapsed] = useState<number | null>(null)

    // Danh sách model ảnh BE đã nạp xong (BE nạp nền nên hỏi lại tới khi có)
    useEffect(() => {
        let cancelled = false
        let timer: number | undefined

        async function load() {
            try {
                const available = await getModelsApi()
                if (cancelled) return
                setModels(available)
                if (available.length === 0) timer = window.setTimeout(load, 5000)
            } catch {
                if (!cancelled) timer = window.setTimeout(load, 5000)
            }
        }

        load()
        return () => {
            cancelled = true
            window.clearTimeout(timer)
        }
    }, [])

    async function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault()

        const filledActions = actions.filter(hasContent)
        if (filledActions.length === 0 && options.textFilters.trim() === '') {
            setError('Hãy nhập ít nhất một điều kiện tìm kiếm.')
            setResponse(null)
            return
        }

        setError('')
        setIsSearching(true)
        const started = performance.now()
        try {
            setResponse(await searchApi(filledActions.length > 0 ? filledActions : actions, options))
            setElapsed(performance.now() - started)
        } catch (reason) {
            setError(errorText(reason))
            setResponse(null)
        } finally {
            setIsSearching(false)
        }
    }

    function renderResults() {
        if (isSearching) return <p>Đang tìm kiếm...</p>
        if (!response) return <p>Kết quả tìm kiếm sẽ hiển thị ở đây</p>
        if (response.results.length === 0) return <p>Không tìm thấy kết quả nào.</p>
        if (response.kind === 'sequences') return <SequenceList sequences={response.results} />
        return <ResultGrid results={response.results} />
    }

    const translated = response?.kind === 'frames' ? response.results[0]?.translated_query : undefined

    return (
        <div className="search-view">
            <aside className="search-sidebar">
                <form className="search-form" onSubmit={handleSubmit}>
                    <ActionList actions={actions} onChange={setActions} />

                    <SearchOptions options={options} models={models} onChange={setOptions} />

                    <button type="submit" className="search-button" disabled={isSearching}>
                        {isSearching ? 'Đang tìm...' : '🔍 Tìm kiếm'}
                    </button>
                </form>
            </aside>

            <section className="search-results">
                {error && <p className="search-error">{error}</p>}
                {elapsed !== null && response && !isSearching && (
                    <p className="search-meta">
                        Thời gian: {(elapsed / 1000).toFixed(2)} giây
                        {translated && ` · Đã dịch câu hỏi: "${translated}"`}
                    </p>
                )}

                {renderResults()}
            </section>
        </div>
    )
}

export default SearchView
