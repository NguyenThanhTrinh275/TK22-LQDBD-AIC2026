import { useState } from 'react'
import type { SubmitEvent } from 'react'
import ActionList from '../../components/ActionList/ActionList'
import type { ActionQuery } from '../../types/action'
import { createActionQuery } from '../../utils/createActionQuery'
import './SearchView.css'

import ResultGrid from '../../components/ResultGrid/ResultGrid'
import { MOCK_RESULTS } from '../../mocks/results'
import type { SearchResult } from '../../types/result'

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
    const [error, setError] = useState('')
    const [results, setResults] = useState<SearchResult[]>(MOCK_RESULTS)

    function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault()

        const filledActions = actions.filter(hasContent)

        if (filledActions.length === 0) {
            setError('Hãy nhập ít nhất một điều kiện tìm kiếm.')
            setResults([])
            return
        }

        setError('')
        setResults(MOCK_RESULTS) // Replace with actual search results
    }

    return (
        <div className="search-view">
            <aside className="search-sidebar">
                <form className="search-form" onSubmit={handleSubmit}>
                    <ActionList actions={actions} onChange={setActions} />

                    <button type="submit" className="search-button">
                        🔍 Tìm kiếm
                    </button>
                </form>
            </aside>

            <section className="search-results">
                {error && <p className="search-error">{error}</p>}

                {results.length === 0 ? (
                    <p>Kết quả tìm kiếm sẽ hiển thị ở đây</p>
                ) : (
                    <ResultGrid results={results} />
                )}
            </section>
        </div>
    )
}

export default SearchView