import { useDres } from '../../context/dresContext'
import { MOCK_EVALUATIONS } from '../../mocks/evaluations'

type EvaluationListProps = {
    onSelected: () => void
}

function EvaluationList({ onSelected }: EvaluationListProps) {
    const { evaluationId, selectEvaluation } = useDres()

    function handleSelect(id: string) {
        selectEvaluation(id)
        onSelected()
    }

    return (
        <div className="evaluation-list">
            <p>Chọn evaluation:</p>

            {MOCK_EVALUATIONS.map((evaluation) => (
                <button
                    key={evaluation.id}
                    type="button"
                    className={evaluation.id === evaluationId ? 'evaluation active' : 'evaluation'}
                    onClick={() => handleSelect(evaluation.id)}
                >
                    {evaluation.name} ({evaluation.status})
                </button>
            ))}
        </div>
    )
}

export default EvaluationList
