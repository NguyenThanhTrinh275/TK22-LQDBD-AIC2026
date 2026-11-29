import type { ActionQuery } from '../../types/action'
import { createActionQuery } from '../../utils/createActionQuery'
import ActionCard from './ActionCard'
import './ActionList.css'

type ActionListProps = {
    actions: ActionQuery[]
    onChange: (actions: ActionQuery[]) => void
}

function ActionList({ actions, onChange }: ActionListProps) {
    function addAction() {
        onChange([...actions, createActionQuery()])
    }

    function updateAction(updated: ActionQuery) {
        onChange(actions.map((action) => (action.id === updated.id ? updated : action)))
    }

    function removeAction(id: number) {
        onChange(actions.filter((action) => action.id !== id))
    }

    return (
        <>
            {actions.map((action, index) => (
                <ActionCard
                    key={action.id}
                    order={index + 1}
                    action={action}
                    canRemove={actions.length > 1}
                    onChange={updateAction}
                    onRemove={() => removeAction(action.id)}
                />
            ))}

            <button type="button" className="action-add" onClick={addAction}>
                + Thêm hành động tiếp theo
            </button>
        </>
    )
}

export default ActionList