import { useState } from 'react'
import type { SubmitEvent } from 'react'
import ActionList from '../../components/ActionList/ActionList'
import type { ActionQuery } from '../../types/action'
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
    const [searchedActions, setSearchedActions] = useState<ActionQuery[]>([])
    const [error, setError] = useState('')

    function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
        event.preventDefault()

        const filledActions = actions.filter(hasContent)

        if (filledActions.length === 0) {
            setError('Hãy nhập ít nhất một điều kiện tìm kiếm.')
            setSearchedActions([])
            return
        }

        setError('')
        setSearchedActions(filledActions)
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

                {searchedActions.length === 0 ? (
                    <p>Kết quả tìm kiếm sẽ hiển thị ở đây</p>
                ) : (
                    <pre>{JSON.stringify(searchedActions, null, 2)}</pre>
                )}
            </section>
        </div>
    )
}

export default SearchView