import type { ActionQuery } from '../../types/action'
import QueryInput from '../QueryInput/QueryInput'
import SidebarSection from '../SidebarSection/SidebarSection'
import ObjectFilter from '../ObjectFilter/ObjectFilter'


type ActionCardProps = {
    order: number
    action: ActionQuery
    canRemove: boolean
    onChange: (action: ActionQuery) => void
    onRemove: () => void
}

function ActionCard({ order, action, canRemove, onChange, onRemove }: ActionCardProps) {
    return (
        <div className="action-card">
            <div className="action-header">
                <span>Hành động {order}</span>

                {canRemove && (
                    <button type="button" className="action-remove" onClick={onRemove}>
                        ✕ Xóa
                    </button>
                )}
            </div>

            <SidebarSection title="Mô tả ngôn ngữ tự nhiên">
                <QueryInput
                    value={action.description}
                    placeholder="Ví dụ: cô gái đang gội đầu"
                    onChange={(description) => onChange({ ...action, description })}
                />
            </SidebarSection>

            <SidebarSection title="Lọc theo chữ trong frame">
                <QueryInput
                    value={action.ocr}
                    placeholder="Chữ xuất hiện trên màn hình"
                    onChange={(ocr) => onChange({ ...action, ocr })}
                />
            </SidebarSection>

            <SidebarSection title="Lọc theo lời nói trong video">
                <QueryInput
                    value={action.speech}
                    placeholder="Lời nói trong video"
                    onChange={(speech) => onChange({ ...action, speech })}
                />
            </SidebarSection>

            <SidebarSection title="Object Filter">
                <ObjectFilter
                    objects={action.objects}
                    onChange={(objects) => onChange({ ...action, objects })}
                />
            </SidebarSection>
        </div>
    )
}

export default ActionCard