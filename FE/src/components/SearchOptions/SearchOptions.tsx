import type { FilterLevel, SearchMode, SearchOptions as Options } from '../../types/search'
import SidebarSection from '../SidebarSection/SidebarSection'
import './SearchOptions.css'

const MODES: { value: SearchMode; label: string }[] = [
    { value: 'keyframe', label: 'Keyframe' },
    { value: 'caption', label: 'Caption' },
    { value: 'both', label: 'Kết hợp' },
]

type SearchOptionsProps = {
    options: Options
    models: string[]
    onChange: (options: Options) => void
}

function SearchOptions({ options, models, onChange }: SearchOptionsProps) {
    function toggleModel(model: string) {
        const selected = options.models.includes(model)
            ? options.models.filter((item) => item !== model)
            : [...options.models, model]
        onChange({ ...options, models: selected })
    }

    return (
        <SidebarSection title="Tùy chọn tìm kiếm">
            <div className="option-row">
                <span>Chế độ</span>
                <div className="option-buttons">
                    {MODES.map((mode) => (
                        <button
                            key={mode.value}
                            type="button"
                            className={options.searchMode === mode.value ? 'option-button active' : 'option-button'}
                            onClick={() => onChange({ ...options, searchMode: mode.value })}
                        >
                            {mode.label}
                        </button>
                    ))}
                </div>
            </div>

            {options.searchMode === 'both' && (
                <label className="option-row">
                    <span>Trọng số caption: {options.captionWeight.toFixed(2)}</span>
                    <input
                        type="range"
                        min="0"
                        max="1"
                        step="0.05"
                        value={options.captionWeight}
                        onChange={(event) => onChange({ ...options, captionWeight: Number(event.target.value) })}
                    />
                </label>
            )}

            <div className="option-row">
                <span>Model ảnh {options.models.length === 0 && '(mặc định)'}</span>
                <div className="option-buttons">
                    {models.length === 0 && <small>Model đang được nạp...</small>}
                    {models.map((model) => (
                        <button
                            key={model}
                            type="button"
                            className={options.models.includes(model) ? 'option-button active' : 'option-button'}
                            onClick={() => toggleModel(model)}
                        >
                            {model}
                        </button>
                    ))}
                </div>
            </div>

            <div className="option-grid">
                <label>
                    Số kết quả
                    <input
                        type="number"
                        min="1"
                        max="1000"
                        value={options.limit}
                        onChange={(event) => onChange({ ...options, limit: Number(event.target.value) || 100 })}
                    />
                </label>
                <label>
                    Điểm tối thiểu
                    <input
                        type="number"
                        min="0"
                        max="1"
                        step="0.05"
                        value={options.scoreThreshold}
                        onChange={(event) => onChange({ ...options, scoreThreshold: Number(event.target.value) || 0 })}
                    />
                </label>
            </div>

            <label className="option-row">
                <span>Lọc hình ảnh (không theo thứ tự, mỗi dòng 1 câu)</span>
                <textarea
                    rows={2}
                    value={options.textFilters}
                    placeholder="Ví dụ: có logo VTV ở góc màn hình"
                    onChange={(event) => onChange({ ...options, textFilters: event.target.value })}
                />
            </label>

            <label className="option-check">
                <input
                    type="checkbox"
                    checked={options.textFilterLevel === 'video'}
                    onChange={(event) =>
                        onChange({
                            ...options,
                            textFilterLevel: (event.target.checked ? 'video' : 'frame') as FilterLevel,
                        })
                    }
                />
                Bộ lọc hình ảnh chỉ cần khớp ở đâu đó trong video
            </label>

            <label className="option-check">
                <input
                    type="checkbox"
                    checked={options.groupByVideo}
                    onChange={(event) => onChange({ ...options, groupByVideo: event.target.checked })}
                />
                Nhiều hành động: mỗi video 1 chuỗi tốt nhất
            </label>
        </SidebarSection>
    )
}

export default SearchOptions
