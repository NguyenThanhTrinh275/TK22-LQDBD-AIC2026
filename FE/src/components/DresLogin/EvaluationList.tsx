import { useState } from 'react'
import { ApiError, errorText } from '../../api/client'
import { useDres } from '../../context/dresContext'

type EvaluationListProps = {
    onSelected: () => void
}

function EvaluationList({ onSelected }: EvaluationListProps) {
    const { evaluations, evaluationId, selectEvaluation, refreshEvaluations, handleSessionExpired } = useDres()
    const [error, setError] = useState('')
    const [isBusy, setIsBusy] = useState(false)

    async function run(action: () => Promise<void>, closeAfter: boolean) {
        setIsBusy(true)
        setError('')
        try {
            await action()
            if (closeAfter) onSelected()
        } catch (reason) {
            if (reason instanceof ApiError && reason.status === 401) handleSessionExpired()
            setError(errorText(reason))
        } finally {
            setIsBusy(false)
        }
    }

    return (
        <div className="evaluation-list">
            <p>Chọn evaluation:</p>

            {evaluations.length === 0 && <p>Không có evaluation nào đang ACTIVE.</p>}

            {evaluations.map((evaluation) => (
                <button
                    key={evaluation.id}
                    type="button"
                    disabled={isBusy}
                    className={evaluation.id === evaluationId ? 'evaluation active' : 'evaluation'}
                    onClick={() => run(() => selectEvaluation(evaluation.id), true)}
                >
                    {evaluation.name} ({evaluation.status})
                </button>
            ))}

            <button type="button" disabled={isBusy} onClick={() => run(refreshEvaluations, false)}>
                ↻ Tải lại danh sách
            </button>

            {error && <p className="dres-error">{error}</p>}
        </div>
    )
}

export default EvaluationList
