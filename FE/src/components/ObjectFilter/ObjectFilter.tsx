import { useState } from 'react'
import { OBJECT_LABELS } from '../../constants/objectLabels'
import type { ObjectCondition } from '../../types/action'
import './ObjectFilter.css'

type ObjectFilterProps = {
    objects: ObjectCondition[]
    onChange: (objects: ObjectCondition[]) => void
}

function describeQuantity(item: ObjectCondition) {
    if (item.count !== undefined) return `đúng ${item.count}`
    if (item.max_instances === undefined) return `≥ ${item.min_instances}`
    return `${item.min_instances}–${item.max_instances}`
}

function ObjectFilter({ objects, onChange }: ObjectFilterProps) {
    const [label, setLabel] = useState('person')
    const [count, setCount] = useState('')
    const [min, setMin] = useState('1')
    const [max, setMax] = useState('')

    const hasCount = count !== ''
    const maxNumber = max === '' ? undefined : Number(max)
    const isAdded = objects.some((item) => item.label === label)
    const isInvalid = hasCount
        ? !Number.isInteger(Number(count)) || Number(count) < 1
        : Number(min) < 1 || (maxNumber !== undefined && maxNumber < Number(min))

    function addObject() {
        const newObject: ObjectCondition = hasCount
            ? { label, count: Number(count) }
            : { label, min_instances: Number(min), max_instances: maxNumber }
        onChange([...objects, newObject])
    }

    function removeObject(labelToRemove: string) {
        onChange(objects.filter((item) => item.label !== labelToRemove))
    }

    return (
        <div className="object-filter">
            <select value={label} onChange={(event) => setLabel(event.target.value)}>
                {OBJECT_LABELS.map((name) => (
                    <option key={name} value={name}>
                        {name}
                    </option>
                ))}
            </select>

            <div className="object-numbers">
                <label>
                    Số lượng
                    <input
                        type="number"
                        min="1"
                        placeholder="—"
                        value={count}
                        onChange={(event) => setCount(event.target.value)}
                    />
                </label>
                <label>
                    Tối thiểu
                    <input
                        type="number"
                        min="1"
                        value={min}
                        disabled={hasCount}
                        onChange={(event) => setMin(event.target.value)}
                    />
                </label>
                <label>
                    Tối đa
                    <input
                        type="number"
                        min="1"
                        placeholder="∞"
                        value={max}
                        disabled={hasCount}
                        onChange={(event) => setMax(event.target.value)}
                    />
                </label>
            </div>

            <button
                type="button"
                className="object-add"
                disabled={isAdded || isInvalid}
                onClick={addObject}
            >
                {isAdded ? 'Đã thêm đối tượng này' : '+ Thêm đối tượng'}
            </button>

            {objects.length > 0 && (
                <ul className="object-list">
                    {objects.map((item) => (
                        <li key={item.label}>
                            <span>
                                {item.label} · số lượng {describeQuantity(item)}
                            </span>
                            <button type="button" onClick={() => removeObject(item.label)}>
                                ✕
                            </button>
                        </li>
                    ))}
                </ul>
            )}
        </div>
    )
}

export default ObjectFilter